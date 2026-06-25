"""
Case Summary Agent for AML Agentic RAG.
Generates executive summaries and conclusions for AML cases.
"""

import logging
import json
from typing import Optional, Dict, Any
from datetime import datetime

from sqlalchemy.orm import Session

from src.agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)


class CaseSummaryAgent(BaseAgent):
    """
    Case Summary Agent - Generates executive summaries for AML cases.
    
    Responsible for:
    - Synthesizing case information
    - Generating executive summaries
    - Creating recommendations
    - Providing conclusions
    """

    def __init__(
        self,
        llm: Any,
        db_session: Optional[Session] = None,
    ):
        """
        Initialize CaseSummaryAgent.

        Args:
            llm: Language model instance
            db_session: SQLAlchemy session
        """
        super().__init__(
            name="case_summary",
            llm=llm,
            db_session=db_session,
            description="Generates executive summaries and recommendations for AML cases",
        )

    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute case summary agent logic.

        Args:
            input_data: Dictionary with:
                - case_id: Case identifier
                - case_data: AML case context dict
                - risk_analysis: Risk analysis results from risk_analysis_agent
                - policy_validation: Policy validation results
                - retrieved_documents: Supporting documents

        Returns:
            Dictionary with:
                - success: Boolean
                - executive_summary: Executive summary text
                - key_findings: List of key findings
                - recommendations: List of recommendations
                - next_steps: Recommended next steps
                - priority: Priority level (LOW, MEDIUM, HIGH, CRITICAL)
                - confidence: Confidence score 0-1
        """
        try:
            case_id = input_data.get("case_id")
            case_data = input_data.get("case_data", {})
            risk_analysis = input_data.get("risk_analysis", {})
            policy_validation = input_data.get("policy_validation", {})

            self.logger.info(f"Generating summary for case {case_id}")

            # Build summary prompt
            prompt = self._build_summary_prompt(
                case_data, risk_analysis, policy_validation
            )

            # Call LLM for summary
            response = await self.llm.apredict(prompt)

            # Parse response
            summary_result = self._parse_summary_response(response, risk_analysis)

            # Create AgentRun record
            self._create_agent_run(
                agent_type="case_summary",
                input_text=f"case_id={case_id}",
                output_text=summary_result.get("executive_summary", ""),
                confidence_score=summary_result.get("confidence", 0.5),
                metadata={
                    "priority": summary_result.get("priority"),
                    "findings_count": len(summary_result.get("key_findings", [])),
                },
            )

            return {
                "success": True,
                "case_id": case_id,
                "executive_summary": summary_result.get("executive_summary", ""),
                "key_findings": summary_result.get("key_findings", []),
                "recommendations": summary_result.get("recommendations", []),
                "next_steps": summary_result.get("next_steps", []),
                "priority": summary_result.get("priority", "MEDIUM"),
                "confidence": summary_result.get("confidence", 0.5),
            }

        except Exception as e:
            self.logger.error(f"Error in case summary agent: {e}")
            return {
                "success": False,
                "error": str(e),
                "executive_summary": "",
                "key_findings": [],
            }

    def _build_summary_prompt(
        self,
        case_data: Dict[str, Any],
        risk_analysis: Dict[str, Any],
        policy_validation: Dict[str, Any],
    ) -> str:
        """Build prompt for case summary."""
        prompt = f"""You are a senior AML compliance analyst. Generate an executive summary for the following AML case investigation.

CASE DATA:
{json.dumps(case_data, indent=2)}

RISK ANALYSIS RESULTS:
Risk Level: {risk_analysis.get('risk_level', 'UNKNOWN')}
Risk Score: {risk_analysis.get('risk_score', 0.0)}
Risk Signals: {json.dumps(risk_analysis.get('risk_signals', []))}

POLICY VALIDATION RESULTS:
Compliant: {policy_validation.get('compliant', 'Unknown')}
Violations: {json.dumps(policy_validation.get('violations', []))}

Generate your summary in JSON format with the following structure:
{{
  "executive_summary": "Concise 2-3 paragraph summary",
  "key_findings": ["finding1", "finding2", ...],
  "recommendations": ["recommendation1", "recommendation2", ...],
  "next_steps": ["step1", "step2", ...],
  "priority": "LOW|MEDIUM|HIGH|CRITICAL",
  "confidence": 0.0-1.0
}}

Consider:
1. Overall AML risk assessment
2. Policy compliance status
3. Immediate action items
4. Investigation priorities
5. Recommended escalation path"""

        return prompt

    def _parse_summary_response(
        self,
        response: str,
        risk_analysis: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Parse LLM response into structured format."""
        parsed = self._extract_json_from_text(response)

        # Map risk level to priority if not provided
        priority = parsed.get("priority", "MEDIUM")
        if not priority and "risk_level" in risk_analysis:
            priority_map = {
                "LOW": "LOW",
                "MEDIUM": "MEDIUM",
                "HIGH": "HIGH",
                "CRITICAL": "CRITICAL",
            }
            priority = priority_map.get(risk_analysis.get("risk_level"), "MEDIUM")

        summary = {
            "executive_summary": parsed.get(
                "executive_summary", response[:1000]
            ),
            "key_findings": parsed.get("key_findings", []),
            "recommendations": parsed.get("recommendations", []),
            "next_steps": parsed.get("next_steps", []),
            "priority": priority,
            "confidence": float(parsed.get("confidence", 0.5)),
        }

        # Validate priority
        valid_priorities = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        if summary["priority"] not in valid_priorities:
            summary["priority"] = "MEDIUM"

        # Clamp confidence to 0-1
        summary["confidence"] = max(0.0, min(1.0, summary["confidence"]))

        return summary

    def synthesize_results(
        self,
        risk_score: float,
        policy_violations: int,
        compliance_status: bool,
    ) -> str:
        """
        Generate a simple text summary from numeric results.

        Args:
            risk_score: Risk score 0-1
            policy_violations: Number of policy violations
            compliance_status: Compliance status

        Returns:
            Text summary
        """
        summary_parts = []

        if risk_score >= 0.7:
            summary_parts.append("HIGH-RISK case with significant AML concerns.")
        elif risk_score >= 0.4:
            summary_parts.append("MEDIUM-RISK case requiring further investigation.")
        else:
            summary_parts.append("LOW-RISK case with acceptable AML profiles.")

        if policy_violations > 0:
            summary_parts.append(
                f"Identified {policy_violations} policy violations requiring remediation."
            )
        else:
            summary_parts.append("Case is in policy compliance.")

        if not compliance_status:
            summary_parts.append("Immediate compliance review recommended.")

        return " ".join(summary_parts)
