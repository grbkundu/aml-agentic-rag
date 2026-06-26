"""
LangGraph workflow orchestration for AML Agentic RAG.
Defines the investigation workflow with parallel agent execution and HITL gates.
"""

import logging
import asyncio
import uuid
from datetime import datetime
from typing import Dict, Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Send, interrupt, Command

from src.workflow.state import WorkflowState, make_initial_state
from src.agents.retrieval_agent import RetrievalAgent
from src.agents.risk_analysis_agent import RiskAnalysisAgent
from src.agents.policy_validation_agent import PolicyValidationAgent
from src.agents.case_summary_agent import CaseSummaryAgent
from src.retrieval.hybrid_search import HybridSearcher
from src.ingestion.embedding_service import EmbeddingService
from src.core.models import AMLCase, Transaction, AuditTrail, Recommendation, CaseEvidenceLink
from src.core.config import Settings

logger = logging.getLogger(__name__)

RETRIEVAL_ATTEMPT_LIMIT = 5  # max times retrieve_documents can run per case before auto-escalating


class AMLWorkflow:
    """
    Main AML investigation workflow orchestrator using LangGraph.
    
    Architecture:
    1. Retrieve documents (parallel with policies)
    2. Risk analysis (parallel with policy validation)
    3. HITL Gate 1: Initial review
    4. Case summary and recommendations
    5. HITL Gate 2: Final approval
    6. Finalize and store results
    """

    def __init__(
        self,
        llm: Any,
        embedding_service: EmbeddingService,
        hybrid_searcher: HybridSearcher,
        db_session: Optional[Session] = None,
        settings: Optional[Settings] = None,
    ):
        """
        Initialize AMLWorkflow.

        Args:
            llm: Language model instance
            embedding_service: Embedding service
            hybrid_searcher: Hybrid search service
            db_session: SQLAlchemy session
            settings: Configuration settings
        """
        self.llm = llm
        self.embedding_service = embedding_service
        self.hybrid_searcher = hybrid_searcher
        self.db_session = db_session
        self.settings = settings or Settings()

        # Initialize agents
        self.retrieval_agent = RetrievalAgent(
            llm=llm,
            embedding_service=embedding_service,
            hybrid_searcher=hybrid_searcher,
            db_session=db_session,
        )

        self.risk_agent = RiskAnalysisAgent(llm=llm, db_session=db_session)
        self.policy_agent = PolicyValidationAgent(llm=llm, db_session=db_session)
        self.summary_agent = CaseSummaryAgent(llm=llm, db_session=db_session)

        # Build graph
        self.graph = self._build_graph()
        self.checkpointer = MemorySaver()
        self.compiled_graph = self.graph.compile(checkpointer=self.checkpointer)

    def _create_audit_if_missing(
        self,
        case_id: uuid.UUID,
        action: str,
        details: str,
        trace_id: Optional[str],
    ) -> None:
        """
        Create an audit record only if the latest matching action for the same
        case + trace_id does not already exist.

        This is needed because LangGraph interrupt() re-enters the node when the
        graph is resumed, so side effects that happen before interrupt() would
        otherwise be duplicated.
        """
        if not self.db_session:
            return

        latest = self.db_session.execute(
            select(AuditTrail)
            .where(
                AuditTrail.case_id == case_id,
                AuditTrail.action == action,
                AuditTrail.trace_id == trace_id,
            )
            .order_by(AuditTrail.timestamp.desc())
        ).scalars().first()

        if latest is not None:
            return

        self.db_session.add(
            AuditTrail(
                case_id=case_id,
                action=action,
                actor_id="system",
                actor_role="system",
                details=details,
                trace_id=trace_id,
                timestamp=datetime.utcnow(),
            )
        )

    def _build_graph(self) -> StateGraph:
        """Build LangGraph workflow."""
        workflow = StateGraph(WorkflowState)

        # Add nodes
        workflow.add_node("initialize", self._node_initialize)
        workflow.add_node("retrieve_documents", self._node_retrieve_documents)
        workflow.add_node("risk_analysis", self._node_risk_analysis)
        workflow.add_node("policy_validation", self._node_policy_validation)
        workflow.add_node("aggregate_risk", self._node_aggregate_risk)
        workflow.add_node("gate_1_review", self._node_gate_1_review)
        workflow.add_node("case_summary", self._node_case_summary)
        workflow.add_node("gate_2_review", self._node_gate_2_review)
        workflow.add_node("finalize", self._node_finalize)
        workflow.add_node("error_handler", self._node_error_handler)

        # Add edges
        workflow.add_edge("initialize", "retrieve_documents")
        workflow.add_edge("retrieve_documents", "risk_analysis")
        workflow.add_edge("risk_analysis", "policy_validation")
        workflow.add_edge("policy_validation", "aggregate_risk")
        workflow.add_edge("aggregate_risk", "gate_1_review")
        workflow.add_conditional_edges(
            "gate_1_review",
            self._check_gate_1_decision,
            {
                "approve": "case_summary",
                "needs_changes": "retrieve_documents",  # re-retrieve with analyst query
                "reject": "error_handler",
                "escalate": "error_handler",
            },
        )
        workflow.add_edge("case_summary", "gate_2_review")
        workflow.add_conditional_edges(
            "gate_2_review",
            self._check_gate_2_decision,
            {
                "approve": "finalize",
                "needs_changes": "case_summary",  # regenerate summary with reviewer feedback
                "reject": "error_handler",
            },
        )
        workflow.add_edge("error_handler", END)
        workflow.add_edge("finalize", END)

        workflow.set_entry_point("initialize")

        return workflow

    def _run_agent_sync(self, agent: Any, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Run an async agent in sync graph nodes."""
        try:
            return asyncio.run(agent.run(input_data))
        except RuntimeError:
            # Fallback for environments with an active event loop.
            loop = asyncio.new_event_loop()
            try:
                return loop.run_until_complete(agent.run(input_data))
            finally:
                loop.close()

    def start(
        self,
        case_id: str,
        case_data: Dict[str, Any],
        thread_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Start an AML investigation workflow for a case.

        The graph will run until it hits a HITL gate, at which point it pauses
        and returns the interrupt context. Call resume() with the reviewer's
        decision to continue.

        Args:
            case_id: Case identifier
            case_data: Case context data (transaction details, alert info, etc.)
            thread_id: Unique session key for this investigation (defaults to case_id)

        Returns:
            Dict with 'status' ('interrupted' | 'completed' | 'error') and context
        """
        thread_id = thread_id or case_id
        config = {"configurable": {"thread_id": thread_id}}

        initial_state = make_initial_state(
            case_id=case_id,
            case_data=case_data,
            trace_id=str(uuid.uuid4()),
        )

        logger.info(f"Starting AML workflow — case={case_id}, thread={thread_id}")
        result = self.compiled_graph.invoke(initial_state, config=config)
        return self._interpret_result(result, config)

    def resume(
        self,
        thread_id: str,
        decision: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Resume a paused workflow by supplying the reviewer's decision.

        Args:
            thread_id: The same thread_id used when start() was called
            decision: Dict with keys:
                - decision: 'approve' | 'needs_changes' | 'reject' | 'escalate'
                - reviewer_id: str
                - reviewer_role: str
                - rationale: str
                - additional_query (optional, Gate 1 needs_changes only)
                - feedback (optional, Gate 2 needs_changes only)

        Returns:
            Dict with 'status' ('interrupted' | 'completed' | 'error') and context
        """
        config = {"configurable": {"thread_id": thread_id}}
        logger.info(f"Resuming workflow thread={thread_id} with decision={decision.get('decision')}")
        result = self.compiled_graph.invoke(Command(resume=decision), config=config)
        return self._interpret_result(result, config)

    def _interpret_result(self, result: Any, config: Dict) -> Dict[str, Any]:
        """Translate a graph invocation result into a caller-friendly dict."""
        # Check if the graph is still paused (next nodes pending)
        graph_state = self.compiled_graph.get_state(config)
        if graph_state.next:
            # Still interrupted — extract interrupt context
            interrupts = []
            for task in graph_state.tasks:
                for intr in task.interrupts:
                    interrupts.append(intr.value)
            return {
                "status": "interrupted",
                "interrupt_context": interrupts[0] if interrupts else {},
                "next_nodes": list(graph_state.next),
                "thread_id": config["configurable"]["thread_id"],
            }

        # Graph completed
        final = result if isinstance(result, dict) else {}
        return {
            "status": "completed" if final.get("finalized") else "error",
            "case_id": final.get("case_id"),
            "risk_level": final.get("aggregated_risk_level"),
            "risk_score": final.get("aggregated_risk_score"),
            "recommendation": final.get("recommendation", {}),
            "case_summary": final.get("case_summary", {}),
            "gate_1_decision": final.get("gate_1_decision"),
            "gate_2_decision": final.get("gate_2_decision"),
            "error": final.get("error_message"),
            "thread_id": config["configurable"]["thread_id"],
        }

    # Keep async version for future API integration
    async def run(
        self,
        case_id: str,
        case_data: Dict[str, Any],
        thread_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Async wrapper around start() for API usage."""
        return self.start(case_id, case_data, thread_id)

    def _node_initialize(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Initialize workflow state."""
        logger.info(f"Initializing workflow for case {state['case_id']}")
        state["workflow_start_time"] = datetime.utcnow()

        # Phase 1 (case-driven): load case from aml_cases and fail fast if missing.
        if not self.db_session:
            logger.warning("No db_session in workflow; running in stateless/demo mode")
            return state

        case_lookup = state["case_id"]
        aml_case = self.db_session.execute(
            select(AMLCase).where(AMLCase.case_number == case_lookup)
        ).scalar_one_or_none()

        if aml_case is None:
            try:
                parsed_uuid = uuid.UUID(case_lookup)
                aml_case = self.db_session.execute(
                    select(AMLCase).where(AMLCase.id == parsed_uuid)
                ).scalar_one_or_none()
            except Exception:
                aml_case = None

        if aml_case is None:
            raise ValueError(
                f"Case not found in aml_cases for identifier '{case_lookup}'. "
                "Create aml_cases + transactions first, then run investigation."
            )

        # Normalize workflow state from DB case record
        state["case_number"] = aml_case.case_number
        state["alert_rule_id"] = aml_case.alert_rule_id
        state["metadata"]["case_pk"] = str(aml_case.id)

        transactions = self.db_session.execute(
            select(Transaction).where(Transaction.case_id == aml_case.id)
        ).scalars().all()

        state["case_data"]["case_number"] = aml_case.case_number
        state["case_data"]["alert_rule_id"] = aml_case.alert_rule_id
        state["case_data"]["risk_level"] = aml_case.risk_level
        state["case_data"]["status"] = aml_case.status
        state["case_data"]["transactions"] = [
            {
                "transaction_id": t.transaction_id,
                "transaction_type": t.transaction_type,
                "amount": t.amount,
                "currency": t.currency,
                "timestamp": t.timestamp.isoformat() if t.timestamp else None,
            }
            for t in transactions
        ]

        # Status transition: open -> investigating
        aml_case.status = "investigating"
        aml_case.risk_level = (aml_case.risk_level or "medium").lower()
        self.db_session.add(
            AuditTrail(
                case_id=aml_case.id,
                action="workflow_started",
                actor_id="system",
                actor_role="system",
                details=f"Investigation started for case {aml_case.case_number}",
                trace_id=state.get("trace_id"),
                timestamp=datetime.utcnow(),
            )
        )
        self.db_session.commit()

        return state

    def _node_retrieve_documents(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Retrieve relevant documents using retrieval agent."""
        logger.info("Retrieving documents...")

        # Track how many times retrieval has run for this case
        attempt = state.get("retrieval_attempt_count", 0) + 1
        state["retrieval_attempt_count"] = attempt
        logger.info(f"[retrieval] attempt {attempt}/{RETRIEVAL_ATTEMPT_LIMIT}")

        # Use re-retrieval query if analyst requested changes at Gate 1
        base_query = str(state.get("case_data", {}))[:500]
        additional_query = state.get("gate_1_additional_query")
        query = f"{base_query} {additional_query}".strip() if additional_query else base_query

        # Run retrieval agent
        try:
            retrieval_output = self.retrieval_agent.search_for_query(
                query=query,
                top_k=self.settings.retrieval_top_k,
            )
        except Exception:
            retrieval_output = []

        state["retrieved_documents"] = retrieval_output

        # Persist retrieval lineage at case level so investigators can see
        # exactly which chunks are supporting the current case.
        if self.db_session and state.get("metadata", {}).get("case_pk"):
            case_pk = uuid.UUID(state["metadata"]["case_pk"])
            persisted_links = []
            for result in retrieval_output:
                chunk_id = result.get("chunk_id")
                if not chunk_id:
                    continue

                existing_link = self.db_session.execute(
                    select(CaseEvidenceLink).where(
                        CaseEvidenceLink.case_id == case_pk,
                        CaseEvidenceLink.evidence_chunk_id == chunk_id,
                    )
                ).scalar_one_or_none()

                score = result.get("combined_score", 0.0)
                if existing_link is None:
                    existing_link = CaseEvidenceLink(
                        case_id=case_pk,
                        evidence_chunk_id=chunk_id,
                        link_type="transaction_context",
                        relevance_score=score,
                        added_by="system",
                    )
                    self.db_session.add(existing_link)
                else:
                    existing_link.relevance_score = score

                persisted_links.append(
                    {
                        "chunk_id": str(chunk_id),
                        "relevance_score": score,
                        "link_type": existing_link.link_type,
                    }
                )

            if persisted_links:
                self.db_session.add(
                    AuditTrail(
                        case_id=case_pk,
                        action="evidence_linked",
                        actor_id="system",
                        actor_role="system",
                        details=f"Linked {len(persisted_links)} evidence chunks to case",
                        trace_id=state.get("trace_id"),
                        timestamp=datetime.utcnow(),
                    )
                )
                self.db_session.commit()
                state["evidence_links"] = persisted_links

        logger.info(f"Retrieved {len(retrieval_output)} documents")

        return state

    def _node_risk_analysis(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze risk using risk analysis agent."""
        logger.info("Analyzing risk...")

        input_data = {
            "case_id": state.get("case_id"),
            "case_data": state.get("case_data", {}),
            "retrieved_documents": state.get("retrieved_documents", []),
        }

        risk_output = self._run_agent_sync(self.risk_agent, input_data)

        # Fallback only when LLM call fails; avoids hardcoded outputs.
        if not risk_output.get("success", False):
            txn_risk = self.risk_agent.assess_transaction_risk(state.get("case_data", {}))
            risk_score = float(txn_risk.get("risk_score", 0.5))
            risk_output = {
                "risk_level": "HIGH" if risk_score >= 0.7 else "MEDIUM" if risk_score >= 0.4 else "LOW",
                "risk_score": risk_score,
                "risk_signals": txn_risk.get("risk_signals", []),
                "analysis": "Rule-based fallback risk assessment used due to LLM agent failure.",
                "confidence": 0.4,
                "success": True,
            }

        state["risk_analysis"] = risk_output
        return state

    def _node_policy_validation(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Validate policies using policy validation agent."""
        logger.info("Validating policies...")

        input_data = {
            "case_id": state.get("case_id"),
            "case_data": state.get("case_data", {}),
            "retrieved_policies": state.get("retrieved_documents", []),
        }

        policy_output = self._run_agent_sync(self.policy_agent, input_data)

        # Fallback only when LLM call fails; use basic KYC rule checks.
        if not policy_output.get("success", False):
            kyc_result = self.policy_agent.validate_kyc(
                state.get("case_data", {}).get("customer_profile", {})
            )
            policy_output = {
                "compliant": kyc_result.get("compliant", True),
                "violations": kyc_result.get("violations", []),
                "requirements_met": kyc_result.get("requirements_met", []),
                "validation_report": "Rule-based fallback policy validation used due to LLM agent failure.",
                "confidence": 0.4,
                "success": True,
            }

        state["policy_validation"] = policy_output
        return state

    def _node_aggregate_risk(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Aggregate risk assessments."""
        logger.info("Aggregating risk assessment...")

        # Aggregate risk from multiple sources
        risk_scores = []

        if state.get("risk_analysis"):
            risk_scores.append(state["risk_analysis"].get("risk_score", 0.5))

        if state.get("policy_validation"):
            violations = len(state["policy_validation"].get("violations", []))
            violation_risk = min(0.1 * violations, 1.0)
            risk_scores.append(violation_risk)

        if risk_scores:
            aggregated_score = sum(risk_scores) / len(risk_scores)
        else:
            aggregated_score = 0.5

        # Map to risk level
        if aggregated_score >= 0.8:
            risk_level = "CRITICAL"
        elif aggregated_score >= 0.6:
            risk_level = "HIGH"
        elif aggregated_score >= 0.4:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        state["aggregated_risk_score"] = aggregated_score
        state["aggregated_risk_level"] = risk_level

        logger.info(f"Aggregated risk: {risk_level} ({aggregated_score:.2f})")

        return state

    def _node_gate_1_review(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        HITL Gate 1: Evidence review by analyst.
        Pauses the LangGraph workflow via interrupt() until a human decision
        is submitted via Command(resume={...}).
        """
        logger.info("[HITL] Gate 1 reached — pausing for analyst evidence review")

        docs = state.get("retrieved_documents", [])

        if self.db_session and state.get("metadata", {}).get("case_pk"):
            case_pk = uuid.UUID(state["metadata"]["case_pk"])
            aml_case = self.db_session.execute(
                select(AMLCase).where(AMLCase.id == case_pk)
            ).scalar_one_or_none()
            if aml_case:
                aml_case.status = "pending_gate_1"
                self._create_audit_if_missing(
                    case_id=aml_case.id,
                    action="gate_1_pending",
                    details="Awaiting analyst decision at Gate 1",
                    trace_id=state.get("trace_id"),
                )
                self.db_session.commit()

        preview = [
            {"chunk_index": d.get("chunk_index"), "score": round(d.get("combined_score", 0), 3),
             "text": d.get("chunk_text", "")[:300]}
            for d in docs[:3]
        ]

        # interrupt() serialises this context to the checkpointer and suspends.
        # Execution resumes when Command(resume=decision_dict) is invoked.
        human_decision: Dict[str, Any] = interrupt({
            "gate": 1,
            "prompt": (
                "Gate 1 — Evidence Review\n"
                "Review the retrieved evidence below and decide whether to proceed.\n"
                "Options: approve | needs_changes | reject | escalate"
            ),
            "case_id": state.get("case_id"),
            "risk_level": state.get("aggregated_risk_level"),
            "risk_score": state.get("aggregated_risk_score"),
            "retrieval_attempt_count": state.get("retrieval_attempt_count", 1),
            "retrieved_evidence_preview": preview,
            "total_retrieved": len(docs),
        })

        decision = human_decision.get("decision", "reject")
        state["gate_1_decision"] = decision
        state["gate_1_reviewer_id"] = human_decision.get("reviewer_id", "unknown")
        state["gate_1_rationale"] = human_decision.get("rationale", "")
        state["gate_1_timestamp"] = datetime.utcnow()
        # Allow analyst to refine the retrieval query when requesting changes
        if decision == "needs_changes" and human_decision.get("additional_query"):
            state["gate_1_additional_query"] = human_decision["additional_query"]

        # Persist decision + audit trail via HITLGate
        if self.db_session:
            from src.workflow.hitl_gates import HITLGate
            gate_case_id = state.get("metadata", {}).get("case_pk", state.get("case_id", ""))
            gate = HITLGate(gate_number=1, case_id=gate_case_id, db_session=self.db_session)
            gate.submit_decision(
                decision=decision,
                reviewer_id=human_decision.get("reviewer_id", "unknown"),
                reviewer_role=human_decision.get("reviewer_role", "analyst"),
                rationale=human_decision.get("rationale", ""),
            )

        logger.info(f"[HITL] Gate 1 decision: {decision} by {human_decision.get('reviewer_id')}")
        return state

    def _check_gate_1_decision(self, state: Dict[str, Any]) -> str:
        """Route after Gate 1: approve → summary, needs_changes → re-retrieve, reject/escalate → error."""
        decision = state.get("gate_1_decision", "reject")
        # Enforce retrieval attempt cap: auto-escalate if limit exceeded
        if decision == "needs_changes" and state.get("retrieval_attempt_count", 0) >= RETRIEVAL_ATTEMPT_LIMIT:
            logger.warning(
                f"[HITL] Gate 1 retrieval attempt limit ({RETRIEVAL_ATTEMPT_LIMIT}) reached — "
                "forcing escalate instead of re-retrieval"
            )
            state["gate_1_decision"] = "escalate"
            state["gate_1_rationale"] = (
                state.get("gate_1_rationale", "") +
                f" [auto-escalated: retrieval attempt limit {RETRIEVAL_ATTEMPT_LIMIT} reached]"
            )
            return "escalate"
        logger.info(f"[HITL] Gate 1 routing: {decision}")
        return decision if decision in ("approve", "needs_changes", "reject", "escalate") else "reject"

    def _node_case_summary(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Generate case summary."""
        logger.info("Generating case summary...")

        input_data = {
            "case_id": state.get("case_id"),
            "case_data": state.get("case_data", {}),
            "risk_analysis": state.get("risk_analysis", {}),
            "policy_validation": state.get("policy_validation", {}),
            "retrieved_documents": state.get("retrieved_documents", []),
        }

        summary_output = self._run_agent_sync(self.summary_agent, input_data)

        # If Gate 2 asks for changes, append reviewer feedback into next summary cycle context.
        if state.get("gate_2_feedback"):
            summary_output["reviewer_feedback"] = state["gate_2_feedback"]

        # Fallback only when LLM call fails.
        if not summary_output.get("success", False):
            risk = state.get("risk_analysis", {})
            policy = state.get("policy_validation", {})
            text = self.summary_agent.synthesize_results(
                risk_score=float(risk.get("risk_score", 0.5)),
                policy_violations=len(policy.get("violations", [])),
                compliance_status=bool(policy.get("compliant", True)),
            )
            summary_output = {
                "executive_summary": text,
                "key_findings": risk.get("risk_signals", []),
                "recommendations": ["Escalate for manual compliance review" if not policy.get("compliant", True) else "Proceed with standard review"],
                "next_steps": ["Reviewer sign-off at Gate 2"],
                "priority": state.get("aggregated_risk_level", "MEDIUM"),
                "confidence": 0.4,
                "success": True,
            }

        state["case_summary"] = summary_output
        return state

    def _node_gate_2_review(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        HITL Gate 2: Compliance sign-off.
        Pauses the LangGraph workflow via interrupt() until a compliance reviewer
        submits their decision via Command(resume={...}).
        """
        logger.info("[HITL] Gate 2 reached — pausing for compliance sign-off")

        summary = state.get("case_summary", {})

        if self.db_session and state.get("metadata", {}).get("case_pk"):
            case_pk = uuid.UUID(state["metadata"]["case_pk"])
            aml_case = self.db_session.execute(
                select(AMLCase).where(AMLCase.id == case_pk)
            ).scalar_one_or_none()
            if aml_case:
                aml_case.status = "pending_gate_2"
                self._create_audit_if_missing(
                    case_id=aml_case.id,
                    action="gate_2_pending",
                    details="Awaiting compliance sign-off at Gate 2",
                    trace_id=state.get("trace_id"),
                )
                self.db_session.commit()

        human_decision: Dict[str, Any] = interrupt({
            "gate": 2,
            "prompt": (
                "Gate 2 — Compliance Sign-off\n"
                "Review the case summary and recommendation below.\n"
                "Options: approve | needs_changes | reject"
            ),
            "case_id": state.get("case_id"),
            "risk_level": state.get("aggregated_risk_level"),
            "case_summary": {
                "executive_summary": summary.get("executive_summary", ""),
                "key_findings": summary.get("key_findings", []),
                "recommendations": summary.get("recommendations", []),
                "confidence": summary.get("confidence"),
            },
        })

        decision = human_decision.get("decision", "reject")
        state["gate_2_decision"] = decision
        state["gate_2_reviewer_id"] = human_decision.get("reviewer_id", "unknown")
        state["gate_2_rationale"] = human_decision.get("rationale", "")
        state["gate_2_timestamp"] = datetime.utcnow()
        if decision == "needs_changes" and human_decision.get("feedback"):
            state["gate_2_feedback"] = human_decision["feedback"]

        # Persist decision + audit trail via HITLGate
        if self.db_session:
            from src.workflow.hitl_gates import HITLGate
            gate_case_id = state.get("metadata", {}).get("case_pk", state.get("case_id", ""))
            gate = HITLGate(gate_number=2, case_id=gate_case_id, db_session=self.db_session)
            gate.submit_decision(
                decision=decision,
                reviewer_id=human_decision.get("reviewer_id", "unknown"),
                reviewer_role=human_decision.get("reviewer_role", "compliance"),
                rationale=human_decision.get("rationale", ""),
            )

        logger.info(f"[HITL] Gate 2 decision: {decision} by {human_decision.get('reviewer_id')}")
        return state

    def _check_gate_2_decision(self, state: Dict[str, Any]) -> str:
        """Route after Gate 2: approve → finalize, needs_changes → re-summarise, reject → error."""
        decision = state.get("gate_2_decision", "reject")
        logger.info(f"[HITL] Gate 2 routing: {decision}")
        return decision if decision in ("approve", "needs_changes", "reject") else "reject"

    def _node_finalize(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Finalize investigation and store results."""
        logger.info("Finalizing investigation...")

        state["finalized"] = True
        state["finalized_at"] = datetime.utcnow()
        state["workflow_end_time"] = datetime.utcnow()

        duration = (
            state["workflow_end_time"] - state["workflow_start_time"]
        ).total_seconds()
        logger.info(f"Investigation completed in {duration:.2f} seconds")

        if self.db_session and state.get("metadata", {}).get("case_pk"):
            case_pk = uuid.UUID(state["metadata"]["case_pk"])
            aml_case = self.db_session.execute(
                select(AMLCase).where(AMLCase.id == case_pk)
            ).scalar_one_or_none()
            if aml_case:
                aml_case.status = "closed"
                aml_case.closed_at = datetime.utcnow()
                aml_case.risk_level = (state.get("aggregated_risk_level", "medium") or "medium").lower()

                # Store a minimal recommendation record for closure traceability.
                summary = state.get("case_summary", {})
                recommendation_text = summary.get("executive_summary") or "Case finalized via workflow"
                recommendation = Recommendation(
                    case_id=aml_case.id,
                    recommendation_text=recommendation_text,
                    risk_signals=state.get("risk_analysis", {}).get("risk_signals", []),
                    confidence_score=summary.get("confidence", 0.0),
                    next_action="approve",
                    approved=True,
                    finalized_at=datetime.utcnow(),
                )

                self.db_session.add(recommendation)
                self.db_session.add(
                    AuditTrail(
                        case_id=aml_case.id,
                        action="case_finalized",
                        actor_id="system",
                        actor_role="system",
                        details=f"Case {aml_case.case_number} finalized",
                        trace_id=state.get("trace_id"),
                        timestamp=datetime.utcnow(),
                    )
                )
                self.db_session.commit()

        return state

    def _node_error_handler(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle workflow errors."""
        logger.error(f"Workflow error for case {state['case_id']}")
        state["error_message"] = f"Workflow failed at gate decision"

        if self.db_session and state.get("metadata", {}).get("case_pk"):
            case_pk = uuid.UUID(state["metadata"]["case_pk"])
            aml_case = self.db_session.execute(
                select(AMLCase).where(AMLCase.id == case_pk)
            ).scalar_one_or_none()
            if aml_case:
                gate_1_decision = state.get("gate_1_decision")
                aml_case.status = "escalated" if gate_1_decision == "escalate" else "reopened"
                self.db_session.add(
                    AuditTrail(
                        case_id=aml_case.id,
                        action="workflow_error",
                        actor_id="system",
                        actor_role="system",
                        details=state["error_message"],
                        trace_id=state.get("trace_id"),
                        timestamp=datetime.utcnow(),
                    )
                )
                self.db_session.commit()

        return state
