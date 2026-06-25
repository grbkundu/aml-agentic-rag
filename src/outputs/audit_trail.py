"""
Audit trail and lineage tracking module for AML Agentic RAG.
Tracks all investigative actions and decisions for compliance and debugging.
"""

import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from enum import Enum

from sqlalchemy.orm import Session
from sqlalchemy import select

from src.core.models import AuditTrail

logger = logging.getLogger(__name__)


class ActionType(str, Enum):
    """Types of auditable actions."""

    CASE_CREATED = "case_created"
    DOCUMENTS_RETRIEVED = "documents_retrieved"
    RISK_ANALYSIS_COMPLETED = "risk_analysis_completed"
    POLICY_VALIDATION_COMPLETED = "policy_validation_completed"
    CASE_SUMMARY_GENERATED = "case_summary_generated"
    GATE_1_DECISION = "gate_1_decision"
    GATE_2_DECISION = "gate_2_decision"
    EVIDENCE_LINKED = "evidence_linked"
    RECOMMENDATION_MADE = "recommendation_made"
    CASE_FINALIZED = "case_finalized"
    CASE_REOPENED = "case_reopened"
    EDIT_MADE = "edit_made"


class AuditTrailLogger:
    """
    Comprehensive audit trail logging for compliance.
    
    Tracks:
    - All case activities
    - Agent executions
    - HITL decisions
    - Evidence linking
    - User actions and roles
    """

    def __init__(self, case_id: str, trace_id: str, db_session: Optional[Session] = None):
        """
        Initialize AuditTrailLogger.

        Args:
            case_id: Case identifier
            trace_id: Distributed trace ID
            db_session: SQLAlchemy session
        """
        self.case_id = case_id
        self.trace_id = trace_id
        self.db_session = db_session
        self.logger = logging.getLogger(f"audit.{case_id}")

    def log_action(
        self,
        action: str,
        actor_id: str,
        actor_role: str,
        details: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        Log an action to the audit trail.

        Args:
            action: Action type
            actor_id: ID of actor (user or system)
            actor_role: Role of actor (e.g., 'analyst', 'system', 'reviewer')
            details: Additional details about the action
            metadata: Additional metadata

        Returns:
            Audit trail ID if saved to database, otherwise None
        """
        if not self.db_session:
            self.logger.warning(f"No database session, skipping audit log for {action}")
            return None

        try:
            audit_entry = AuditTrail(
                case_id=self.case_id,
                action=action,
                actor_id=actor_id,
                actor_role=actor_role,
                details=details or "",
                trace_id=self.trace_id,
                timestamp=datetime.utcnow(),
                extra_metadata=metadata or {},
            )

            self.db_session.add(audit_entry)
            self.db_session.commit()

            self.logger.info(
                f"Logged action: {action} (actor: {actor_id}, role: {actor_role})"
            )

            return audit_entry.id

        except Exception as e:
            self.logger.error(f"Error logging action: {e}")
            if self.db_session:
                self.db_session.rollback()
            return None

    def log_case_created(
        self,
        case_number: str,
        alert_rule_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Log case creation."""
        return self.log_action(
            action=ActionType.CASE_CREATED.value,
            actor_id="system",
            actor_role="system",
            details=f"Case {case_number} created (Alert Rule: {alert_rule_id})",
            metadata=metadata,
        )

    def log_documents_retrieved(
        self,
        document_count: int,
        query: str,
        system_id: str = "retrieval_agent",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Log document retrieval."""
        details = f"{document_count} documents retrieved for query: {query[:100]}"
        return self.log_action(
            action=ActionType.DOCUMENTS_RETRIEVED.value,
            actor_id=system_id,
            actor_role="agent",
            details=details,
            metadata=metadata or {"document_count": document_count},
        )

    def log_risk_analysis_completed(
        self,
        risk_level: str,
        risk_score: float,
        system_id: str = "risk_analysis_agent",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Log risk analysis completion."""
        details = f"Risk analysis completed: {risk_level} ({risk_score:.2%})"
        return self.log_action(
            action=ActionType.RISK_ANALYSIS_COMPLETED.value,
            actor_id=system_id,
            actor_role="agent",
            details=details,
            metadata=metadata or {"risk_level": risk_level, "risk_score": risk_score},
        )

    def log_policy_validation_completed(
        self,
        compliant: bool,
        violation_count: int,
        system_id: str = "policy_validation_agent",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Log policy validation completion."""
        compliance_status = "Compliant" if compliant else "Non-compliant"
        details = (
            f"Policy validation completed: {compliance_status} "
            f"({violation_count} violations)"
        )
        return self.log_action(
            action=ActionType.POLICY_VALIDATION_COMPLETED.value,
            actor_id=system_id,
            actor_role="agent",
            details=details,
            metadata=metadata
            or {"compliant": compliant, "violation_count": violation_count},
        )

    def log_gate_decision(
        self,
        gate_number: int,
        decision: str,
        reviewer_id: str,
        reviewer_role: str,
        rationale: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Log HITL gate decision."""
        action = f"gate_{gate_number}_decision"
        details = f"Gate {gate_number} decision: {decision}"
        if rationale:
            details += f" - {rationale[:200]}"

        return self.log_action(
            action=action,
            actor_id=reviewer_id,
            actor_role=reviewer_role,
            details=details,
            metadata=metadata or {"gate": gate_number, "decision": decision},
        )

    def log_evidence_linked(
        self,
        evidence_chunk_id: str,
        link_type: str,
        relevance_score: float,
        linked_by: str = "system",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Log evidence linking."""
        details = (
            f"Evidence linked: chunk {evidence_chunk_id} "
            f"(type: {link_type}, relevance: {relevance_score:.2f})"
        )

        return self.log_action(
            action=ActionType.EVIDENCE_LINKED.value,
            actor_id=linked_by,
            actor_role="system" if linked_by == "system" else "analyst",
            details=details,
            metadata=metadata or {"chunk_id": evidence_chunk_id, "type": link_type},
        )

    def log_edit_made(
        self,
        field: str,
        old_value: str,
        new_value: str,
        edited_by: str,
        editor_role: str = "analyst",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Log an edit to case data."""
        details = f"Edited {field}: '{old_value[:50]}' → '{new_value[:50]}'"

        return self.log_action(
            action=ActionType.EDIT_MADE.value,
            actor_id=edited_by,
            actor_role=editor_role,
            details=details,
            metadata=metadata or {"field": field, "old": old_value, "new": new_value},
        )

    def log_case_finalized(
        self,
        finalized_by: str,
        finalized_role: str = "analyst",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Log case finalization."""
        return self.log_action(
            action=ActionType.CASE_FINALIZED.value,
            actor_id=finalized_by,
            actor_role=finalized_role,
            details="Case investigation finalized",
            metadata=metadata,
        )

    def get_audit_trail(self) -> List[Dict[str, Any]]:
        """Retrieve complete audit trail for this case."""
        if not self.db_session:
            return []

        try:
            stmt = select(AuditTrail).where(
                AuditTrail.case_id == self.case_id
            ).order_by(AuditTrail.timestamp.asc())

            audit_entries = self.db_session.execute(stmt).scalars().all()

            return [
                {
                    "id": entry.id,
                    "timestamp": entry.timestamp.isoformat(),
                    "action": entry.action,
                    "actor_id": entry.actor_id,
                    "actor_role": entry.actor_role,
                    "details": entry.details,
                    "trace_id": entry.trace_id,
                }
                for entry in audit_entries
            ]

        except Exception as e:
            self.logger.error(f"Error retrieving audit trail: {e}")
            return []

    def get_actor_actions(self, actor_id: str) -> List[Dict[str, Any]]:
        """Get all actions performed by a specific actor."""
        if not self.db_session:
            return []

        try:
            stmt = select(AuditTrail).where(
                (AuditTrail.case_id == self.case_id)
                & (AuditTrail.actor_id == actor_id)
            ).order_by(AuditTrail.timestamp.asc())

            audit_entries = self.db_session.execute(stmt).scalars().all()

            return [
                {
                    "timestamp": entry.timestamp.isoformat(),
                    "action": entry.action,
                    "details": entry.details,
                }
                for entry in audit_entries
            ]

        except Exception as e:
            self.logger.error(f"Error retrieving actor actions: {e}")
            return []

    def get_action_timeline(self) -> str:
        """Get a text timeline of all actions."""
        audit_trail = self.get_audit_trail()

        if not audit_trail:
            return "No audit trail available"

        timeline = []
        timeline.append(f"Case ID: {self.case_id}")
        timeline.append(f"Trace ID: {self.trace_id}")
        timeline.append("-" * 80)

        for entry in audit_trail:
            timeline.append(
                f"{entry['timestamp']} [{entry['actor_role']}:{entry['actor_id']}] "
                f"{entry['action']}"
            )
            if entry["details"]:
                timeline.append(f"  → {entry['details']}")

        return "\n".join(timeline)

    def generate_compliance_report(self) -> Dict[str, Any]:
        """Generate compliance report based on audit trail."""
        audit_trail = self.get_audit_trail()

        # Analyze audit trail
        action_counts = {}
        actors = set()
        timeline_start = None
        timeline_end = None

        for entry in audit_trail:
            action = entry["action"]
            action_counts[action] = action_counts.get(action, 0) + 1
            actors.add(entry["actor_id"])

            ts = datetime.fromisoformat(entry["timestamp"])
            if timeline_start is None:
                timeline_start = ts
            timeline_end = ts

        duration_seconds = 0
        if timeline_start and timeline_end:
            duration_seconds = (timeline_end - timeline_start).total_seconds()

        return {
            "case_id": self.case_id,
            "trace_id": self.trace_id,
            "total_actions": len(audit_trail),
            "action_breakdown": action_counts,
            "actors_involved": list(actors),
            "actor_count": len(actors),
            "start_time": timeline_start.isoformat() if timeline_start else None,
            "end_time": timeline_end.isoformat() if timeline_end else None,
            "duration_seconds": duration_seconds,
        }
