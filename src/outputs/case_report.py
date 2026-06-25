"""
Case report generation module for AML Agentic RAG.
Generates investigation reports in markdown and structured formats.
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime
from io import StringIO

from src.workflow.state import WorkflowState

logger = logging.getLogger(__name__)


class CaseReportGenerator:
    """Generate investigation reports from workflow state."""

    def __init__(self):
        """Initialize CaseReportGenerator."""
        self.logger = logging.getLogger("report_generator")

    def generate_markdown_report(self, state: WorkflowState) -> str:
        """
        Generate markdown-formatted investigation report.

        Args:
            state: Workflow state with investigation results

        Returns:
            Markdown report string
        """
        self.logger.info(f"Generating markdown report for case {state.case_id}")

        report = StringIO()

        # Header
        report.write(f"# AML Investigation Report\n\n")
        report.write(f"**Case ID:** {state.case_id}\n")
        report.write(f"**Report Generated:** {datetime.utcnow().isoformat()}\n")
        report.write(f"**Trace ID:** {state.trace_id}\n\n")

        # Executive Summary
        report.write("## Executive Summary\n\n")
        if state.case_summary:
            report.write(f"{state.case_summary.get('executive_summary', 'N/A')}\n\n")

        # Case Information
        report.write("## Case Information\n\n")
        if state.case_data:
            for key, value in state.case_data.items():
                report.write(f"- **{key}:** {value}\n")
        report.write("\n")

        # Risk Assessment
        report.write("## Risk Assessment\n\n")
        report.write(f"**Aggregated Risk Level:** {state.aggregated_risk_level}\n")
        report.write(f"**Risk Score:** {state.aggregated_risk_score:.2%}\n\n")

        if state.risk_analysis:
            report.write("### Detailed Risk Analysis\n\n")
            report.write(f"**Analysis:** {state.risk_analysis.get('analysis', 'N/A')}\n\n")

            if state.risk_analysis.get("risk_signals"):
                report.write("**Risk Signals Detected:**\n")
                for signal in state.risk_analysis["risk_signals"]:
                    report.write(f"- {signal}\n")
                report.write("\n")

        # Policy Compliance
        report.write("## Policy Compliance\n\n")
        if state.policy_validation:
            compliant = state.policy_validation.get("compliant", "Unknown")
            report.write(f"**Compliant:** {'Yes' if compliant else 'No'}\n\n")

            if state.policy_validation.get("violations"):
                report.write("**Violations Identified:**\n")
                for violation in state.policy_validation["violations"]:
                    report.write(f"- {violation}\n")
                report.write("\n")

            if state.policy_validation.get("requirements_met"):
                report.write("**Requirements Met:**\n")
                for req in state.policy_validation["requirements_met"]:
                    report.write(f"- {req}\n")
                report.write("\n")

        # Key Findings
        report.write("## Key Findings\n\n")
        if state.case_summary and state.case_summary.get("key_findings"):
            for finding in state.case_summary["key_findings"]:
                report.write(f"- {finding}\n")
        report.write("\n")

        # Recommendations
        report.write("## Recommendations\n\n")
        if state.case_summary and state.case_summary.get("recommendations"):
            for i, rec in enumerate(state.case_summary["recommendations"], 1):
                report.write(f"{i}. {rec}\n")
        report.write("\n")

        # Next Steps
        report.write("## Next Steps\n\n")
        if state.case_summary and state.case_summary.get("next_steps"):
            for step in state.case_summary["next_steps"]:
                report.write(f"- {step}\n")
        report.write("\n")

        # Evidence Summary
        report.write("## Supporting Evidence\n\n")
        report.write(f"**Documents Retrieved:** {len(state.retrieved_documents)}\n")
        if state.retrieved_documents:
            report.write("\n**Retrieved Documents:**\n")
            for i, doc in enumerate(state.retrieved_documents[:5], 1):
                report.write(
                    f"{i}. {doc.get('document_title', 'Unknown')} "
                    f"(Score: {doc.get('combined_score', 0):.2f})\n"
                )
            if len(state.retrieved_documents) > 5:
                report.write(
                    f"... and {len(state.retrieved_documents) - 5} more documents\n"
                )
        report.write("\n")

        # HITL Review Status
        report.write("## Review Status\n\n")
        report.write("### Gate 1 - Initial Review\n")
        report.write(f"- **Decision:** {state.gate_1_decision or 'Pending'}\n")
        report.write(f"- **Reviewer:** {state.gate_1_reviewer_id or 'N/A'}\n")
        if state.gate_1_timestamp:
            report.write(f"- **Timestamp:** {state.gate_1_timestamp.isoformat()}\n")
        if state.gate_1_rationale:
            report.write(f"- **Rationale:** {state.gate_1_rationale}\n")
        report.write("\n")

        report.write("### Gate 2 - Final Review\n")
        report.write(f"- **Decision:** {state.gate_2_decision or 'Pending'}\n")
        report.write(f"- **Reviewer:** {state.gate_2_reviewer_id or 'N/A'}\n")
        if state.gate_2_timestamp:
            report.write(f"- **Timestamp:** {state.gate_2_timestamp.isoformat()}\n")
        if state.gate_2_rationale:
            report.write(f"- **Rationale:** {state.gate_2_rationale}\n")
        report.write("\n")

        # Metadata
        report.write("## Investigation Metadata\n\n")
        report.write(f"**Trace ID:** {state.trace_id}\n")
        report.write(f"**Started:** {state.workflow_start_time}\n")
        report.write(f"**Completed:** {state.workflow_end_time}\n")
        if state.workflow_start_time and state.workflow_end_time:
            duration = (
                state.workflow_end_time - state.workflow_start_time
            ).total_seconds()
            report.write(f"**Duration:** {duration:.2f} seconds\n")

        return report.getvalue()

    def generate_json_report(self, state: WorkflowState) -> Dict[str, Any]:
        """
        Generate JSON-formatted investigation report.

        Args:
            state: Workflow state

        Returns:
            Report as dictionary (JSON-serializable)
        """
        self.logger.info(f"Generating JSON report for case {state.case_id}")

        report = {
            "report_type": "aml_investigation",
            "generated_at": datetime.utcnow().isoformat(),
            "case_id": state.case_id,
            "trace_id": state.trace_id,
            "case_data": state.case_data,
            "risk_assessment": {
                "risk_level": state.aggregated_risk_level,
                "risk_score": state.aggregated_risk_score,
                "risk_signals": state.risk_analysis.get("risk_signals", [])
                if state.risk_analysis
                else [],
            },
            "policy_compliance": {
                "compliant": state.policy_validation.get("compliant", False)
                if state.policy_validation
                else False,
                "violations": state.policy_validation.get("violations", [])
                if state.policy_validation
                else [],
            },
            "case_summary": state.case_summary,
            "evidence": {
                "document_count": len(state.retrieved_documents),
                "documents": [
                    {
                        "id": doc.get("chunk_id"),
                        "title": doc.get("document_title"),
                        "score": doc.get("combined_score"),
                    }
                    for doc in state.retrieved_documents[:10]
                ],
            },
            "gate_1_review": {
                "decision": state.gate_1_decision,
                "reviewer": state.gate_1_reviewer_id,
                "timestamp": state.gate_1_timestamp.isoformat()
                if state.gate_1_timestamp
                else None,
                "rationale": state.gate_1_rationale,
            },
            "gate_2_review": {
                "decision": state.gate_2_decision,
                "reviewer": state.gate_2_reviewer_id,
                "timestamp": state.gate_2_timestamp.isoformat()
                if state.gate_2_timestamp
                else None,
                "rationale": state.gate_2_rationale,
            },
            "workflow_metadata": {
                "start_time": state.workflow_start_time.isoformat()
                if state.workflow_start_time
                else None,
                "end_time": state.workflow_end_time.isoformat()
                if state.workflow_end_time
                else None,
                "finalized": state.finalized,
            },
        }

        return report

    def save_report(
        self,
        state: WorkflowState,
        file_path: str,
        format: str = "markdown",
    ) -> str:
        """
        Save report to file.

        Args:
            state: Workflow state
            file_path: Path to save report
            format: Report format ('markdown' or 'json')

        Returns:
            Path to saved file
        """
        self.logger.info(f"Saving {format} report to {file_path}")

        try:
            if format == "markdown":
                content = self.generate_markdown_report(state)
            elif format == "json":
                import json

                content = json.dumps(
                    self.generate_json_report(state), indent=2, default=str
                )
            else:
                raise ValueError(f"Unsupported format: {format}")

            with open(file_path, "w") as f:
                f.write(content)

            self.logger.info(f"Report saved successfully to {file_path}")
            return file_path

        except Exception as e:
            self.logger.error(f"Error saving report: {e}")
            raise

    def get_report_summary(self, state: WorkflowState) -> str:
        """Get a brief text summary of the investigation."""
        summary_parts = []

        summary_parts.append(f"Case: {state.case_id}")
        summary_parts.append(f"Risk: {state.aggregated_risk_level} ({state.aggregated_risk_score:.0%})")

        if state.policy_validation and not state.policy_validation.get("compliant"):
            violations = len(state.policy_validation.get("violations", []))
            summary_parts.append(f"Violations: {violations}")

        if state.case_summary:
            priority = state.case_summary.get("priority", "MEDIUM")
            summary_parts.append(f"Priority: {priority}")

        if state.gate_1_decision and state.gate_2_decision:
            status = "✓ Approved" if (state.is_gate_1_approved and state.is_gate_2_approved) else "✗ Rejected"
            summary_parts.append(f"Status: {status}")

        return " | ".join(summary_parts)
