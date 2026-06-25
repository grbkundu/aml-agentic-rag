"""
HITL (Human-in-the-Loop) approval gates for AML Agentic RAG.
Manages reviewer decisions, audit trails, and governance workflows.
"""

import logging
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum

from sqlalchemy.orm import Session
from src.core.models import ReviewerDecision, AuditTrail

logger = logging.getLogger(__name__)


class DecisionType(str, Enum):
    """Reviewer decision types."""

    APPROVE = "approve"
    REJECT = "reject"
    NEEDS_CHANGES = "needs_changes"
    REQUEST_REVIEW = "request_review"
    ESCALATE = "escalate"


class HITLGate:
    """
    HITL approval gate management.
    
    Manages:
    - Reviewer decisions with rationale
    - Audit trails of all actions
    - Decision tracking and versioning
    """

    def __init__(
        self,
        gate_number: int,
        case_id: str,
        db_session: Optional[Session] = None,
    ):
        """
        Initialize HITLGate.

        Args:
            gate_number: Gate number (1 or 2)
            case_id: Case identifier
            db_session: SQLAlchemy session
        """
        if gate_number not in [1, 2]:
            raise ValueError("Gate number must be 1 or 2")

        self.gate_number = gate_number
        self.case_id = case_id
        self.db_session = db_session
        self.logger = logging.getLogger(f"gates.gate_{gate_number}")

    def submit_decision(
        self,
        decision: str,
        reviewer_id: str,
        reviewer_role: str,
        rationale: str,
        edits: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Submit a reviewer decision.

        Args:
            decision: Decision type ('approve', 'reject', 'request_review', 'escalate')
            reviewer_id: ID of reviewer
            reviewer_role: Role of reviewer (e.g., 'analyst', 'manager', 'compliance_officer')
            rationale: Decision rationale/comments
            edits: Any edits or modifications made

        Returns:
            Decision record dictionary
        """
        if decision not in [d.value for d in DecisionType]:
            raise ValueError(f"Invalid decision: {decision}")

        self.logger.info(
            f"Submitting Gate {self.gate_number} decision: {decision} "
            f"(reviewer: {reviewer_id})"
        )

        # Create ReviewerDecision record
        if self.db_session:
            try:
                reviewer_decision = ReviewerDecision(
                    case_id=self.case_id,
                    gate_number=self.gate_number,
                    reviewer_id=reviewer_id,
                    reviewer_role=reviewer_role,
                    decision=decision,
                    rationale=rationale,
                    edits_made=edits or {},
                    decided_at=datetime.utcnow(),
                )

                self.db_session.add(reviewer_decision)
                self.db_session.commit()

                self.logger.info(
                    f"Stored ReviewerDecision {reviewer_decision.id} for gate {self.gate_number}"
                )

                # Create audit trail entry
                self._create_audit_trail(
                    action=f"gate_{self.gate_number}_decision",
                    actor_id=reviewer_id,
                    actor_role=reviewer_role,
                    details=decision,
                )

                return {
                    "decision_id": reviewer_decision.id,
                    "decision": decision,
                    "reviewer_id": reviewer_id,
                    "timestamp": reviewer_decision.decided_at,
                    "gate_number": self.gate_number,
                }

            except Exception as e:
                self.logger.error(f"Error storing reviewer decision: {e}")
                if self.db_session:
                    self.db_session.rollback()
                raise

        return {
            "decision": decision,
            "reviewer_id": reviewer_id,
            "timestamp": datetime.utcnow(),
        }

    def _create_audit_trail(
        self,
        action: str,
        actor_id: str,
        actor_role: str,
        details: str,
    ):
        """Create audit trail entry."""
        if not self.db_session:
            return

        try:
            audit_trail = AuditTrail(
                case_id=self.case_id,
                action=action,
                actor_id=actor_id,
                actor_role=actor_role,
                details=details,
                timestamp=datetime.utcnow(),
            )

            self.db_session.add(audit_trail)
            self.db_session.commit()

            self.logger.debug(f"Created audit trail entry for {action}")

        except Exception as e:
            self.logger.error(f"Error creating audit trail: {e}")
            if self.db_session:
                self.db_session.rollback()

    def get_decision_history(self) -> list[Dict[str, Any]]:
        """
        Get decision history for this case at this gate.

        Returns:
            List of decision records
        """
        if not self.db_session:
            return []

        try:
            from sqlalchemy import select

            stmt = select(ReviewerDecision).where(
                (ReviewerDecision.case_id == self.case_id)
                & (ReviewerDecision.gate_number == self.gate_number)
            ).order_by(ReviewerDecision.decided_at.desc())

            decisions = self.db_session.execute(stmt).scalars().all()

            return [
                {
                    "id": d.id,
                    "decision": d.decision,
                    "reviewer_id": d.reviewer_id,
                    "reviewer_role": d.reviewer_role,
                    "rationale": d.rationale,
                    "decided_at": d.decided_at,
                    "edits_made": d.edits_made,
                }
                for d in decisions
            ]

        except Exception as e:
            self.logger.error(f"Error retrieving decision history: {e}")
            return []

    def get_audit_trail(self) -> list[Dict[str, Any]]:
        """
        Get audit trail for this case.

        Returns:
            List of audit trail entries
        """
        if not self.db_session:
            return []

        try:
            from sqlalchemy import select

            stmt = (
                select(AuditTrail)
                .where(AuditTrail.case_id == self.case_id)
                .order_by(AuditTrail.timestamp.desc())
            )

            trails = self.db_session.execute(stmt).scalars().all()

            return [
                {
                    "id": t.id,
                    "action": t.action,
                    "actor_id": t.actor_id,
                    "actor_role": t.actor_role,
                    "details": t.details,
                    "timestamp": t.timestamp,
                }
                for t in trails
            ]

        except Exception as e:
            self.logger.error(f"Error retrieving audit trail: {e}")
            return []

    def can_proceed_to_next_gate(self) -> bool:
        """
        Check if case can proceed to next gate.

        Returns:
            True if current gate is approved
        """
        history = self.get_decision_history()

        if not history:
            return False

        latest_decision = history[0]
        return latest_decision["decision"] == "approve"

    def request_additional_review(
        self,
        reviewer_id: str,
        reason: str,
    ) -> Dict[str, Any]:
        """
        Request additional review from another analyst.

        Args:
            reviewer_id: ID of requesting reviewer
            reason: Reason for requesting review

        Returns:
            Request record
        """
        self.logger.info(
            f"Requesting additional review for Gate {self.gate_number}: {reason}"
        )

        return self.submit_decision(
            decision="request_review",
            reviewer_id=reviewer_id,
            reviewer_role="analyst",
            rationale=f"Requesting additional review: {reason}",
        )

    def escalate_to_manager(
        self,
        analyst_id: str,
        reason: str,
    ) -> Dict[str, Any]:
        """
        Escalate case to manager for review.

        Args:
            analyst_id: ID of analyst requesting escalation
            reason: Reason for escalation

        Returns:
            Escalation record
        """
        self.logger.info(
            f"Escalating Gate {self.gate_number} to manager: {reason}"
        )

        return self.submit_decision(
            decision="escalate",
            reviewer_id=analyst_id,
            reviewer_role="analyst",
            rationale=f"Escalated to manager: {reason}",
        )

    def get_stats(self) -> Dict[str, Any]:
        """Get statistics for this gate."""
        history = self.get_decision_history()

        if not history:
            return {
                "gate_number": self.gate_number,
                "total_decisions": 0,
                "approvals": 0,
                "rejections": 0,
                "escalations": 0,
            }

        decisions = {}
        for d in history:
            decision_type = d["decision"]
            decisions[decision_type] = decisions.get(decision_type, 0) + 1

        return {
            "gate_number": self.gate_number,
            "total_decisions": len(history),
            "approvals": decisions.get("approve", 0),
            "rejections": decisions.get("reject", 0),
            "escalations": decisions.get("escalate", 0),
            "review_requests": decisions.get("request_review", 0),
            "latest_decision": history[0]["decision"] if history else None,
            "latest_reviewer": history[0]["reviewer_id"] if history else None,
        }


class GateManager:
    """Manage multiple HITL gates for a case."""

    def __init__(self, case_id: str, db_session: Optional[Session] = None):
        """
        Initialize GateManager.

        Args:
            case_id: Case identifier
            db_session: SQLAlchemy session
        """
        self.case_id = case_id
        self.db_session = db_session
        self.gate_1 = HITLGate(1, case_id, db_session)
        self.gate_2 = HITLGate(2, case_id, db_session)
        self.logger = logging.getLogger("gate_manager")

    def get_gate(self, gate_number: int) -> HITLGate:
        """Get a specific gate."""
        if gate_number == 1:
            return self.gate_1
        elif gate_number == 2:
            return self.gate_2
        else:
            raise ValueError("Gate number must be 1 or 2")

    def get_investigation_status(self) -> Dict[str, Any]:
        """Get overall investigation status across all gates."""
        gate1_stats = self.gate_1.get_stats()
        gate2_stats = self.gate_2.get_stats()

        gate1_complete = self.gate_1.can_proceed_to_next_gate()
        gate2_complete = self.gate_2.can_proceed_to_next_gate()

        status = "pending"
        if gate1_complete and gate2_complete:
            status = "approved"
        elif gate1_complete and not gate2_complete:
            status = "in_final_review"
        elif gate1_complete:
            status = "awaiting_gate_2"

        return {
            "case_id": self.case_id,
            "status": status,
            "gate_1": gate1_stats,
            "gate_2": gate2_stats,
            "fully_approved": gate1_complete and gate2_complete,
            "audit_trail": self.gate_1.get_audit_trail(),
        }
