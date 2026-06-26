"""
LangGraph state schema for AML Agentic RAG workflow.

IMPORTANT: Must be a TypedDict (not a dataclass) so LangGraph 0.2.x can use
dict-subscript access (state['key']) inside graph nodes.
"""

import logging
from typing import Dict, Any, List, Optional
from typing_extensions import TypedDict
from datetime import datetime

logger = logging.getLogger(__name__)


class WorkflowState(TypedDict, total=False):
    """
    Complete state for AML investigation workflow.
    Flows through LangGraph nodes as a plain dict.
    total=False means all keys are optional at construction time;
    make_initial_state() always populates every key.
    """

    # Case Information
    case_id: str
    case_number: str
    alert_rule_id: Optional[str]
    case_data: Dict[str, Any]

    # Retrieval Results
    retrieved_documents: List[Dict[str, Any]]
    retrieved_policies: List[Dict[str, Any]]
    retrieval_agent_output: Dict[str, Any]

    # Agent Outputs
    risk_analysis: Dict[str, Any]
    policy_validation: Dict[str, Any]
    case_summary: Dict[str, Any]

    # HITL Gate 1 - evidence review by analyst
    gate_1_decision: Optional[str]
    gate_1_reviewer_id: Optional[str]
    gate_1_rationale: str
    gate_1_edits: Dict[str, Any]
    gate_1_timestamp: Optional[datetime]
    gate_1_additional_query: Optional[str]
    retrieval_attempt_count: int  # incremented each time retrieve_documents runs; capped at RETRIEVAL_ATTEMPT_LIMIT

    # HITL Gate 2 - compliance sign-off
    gate_2_decision: Optional[str]
    gate_2_reviewer_id: Optional[str]
    gate_2_rationale: str
    gate_2_edits: Dict[str, Any]
    gate_2_timestamp: Optional[datetime]
    gate_2_feedback: Optional[str]

    # Evidence and Risk
    evidence_links: List[Dict[str, Any]]
    aggregated_risk_score: float
    aggregated_risk_level: str

    # Final Recommendation
    recommendation: Dict[str, Any]
    finalized: bool
    finalized_at: Optional[datetime]

    # Audit
    trace_id: str
    workflow_start_time: Optional[datetime]
    workflow_end_time: Optional[datetime]
    metadata: Dict[str, Any]

    # Workflow Control
    error_message: Optional[str]
    should_continue: bool


def make_initial_state(case_id: str, case_data: Dict[str, Any], trace_id: str) -> WorkflowState:
    """Return a fully-populated initial WorkflowState dict for graph.invoke()."""
    return WorkflowState(
        case_id=case_id,
        case_number="",
        alert_rule_id=None,
        case_data=case_data,
        retrieved_documents=[],
        retrieved_policies=[],
        retrieval_agent_output={},
        risk_analysis={},
        policy_validation={},
        case_summary={},
        gate_1_decision=None,
        gate_1_reviewer_id=None,
        gate_1_rationale="",
        gate_1_edits={},
        gate_1_timestamp=None,
        gate_1_additional_query=None,
        retrieval_attempt_count=0,
        gate_2_decision=None,
        gate_2_reviewer_id=None,
        gate_2_rationale="",
        gate_2_edits={},
        gate_2_timestamp=None,
        gate_2_feedback=None,
        evidence_links=[],
        aggregated_risk_score=0.0,
        aggregated_risk_level="MEDIUM",
        recommendation={},
        finalized=False,
        finalized_at=None,
        trace_id=trace_id,
        workflow_start_time=datetime.utcnow(),
        workflow_end_time=None,
        metadata={},
        error_message=None,
        should_continue=True,
    )
