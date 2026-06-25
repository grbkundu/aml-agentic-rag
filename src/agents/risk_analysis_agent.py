"""
Risk Analysis Agent for AML Agentic RAG.
Analyzes transaction patterns and AML risk indicators.
"""

import logging
import json
from typing import Optional, Dict, Any
from datetime import datetime

from sqlalchemy.orm import Session

from src.agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)


class RiskAnalysisAgent(BaseAgent):
    """
    Risk Analysis Agent - Analyzes AML risk patterns in case data.
    
    Responsible for:
    - Analyzing transaction patterns
    - Identifying suspicious activity indicators
    - Calculating risk scores
    - Providing risk assessment rationale
    """

    def __init__(
        self,
        llm: Any,
        db_session: Optional[Session] = None,
    ):
        """
        Initialize RiskAnalysisAgent.

        Args:
            llm: Language model instance
            db_session: SQLAlchemy session
        """
        super().__init__(
            name="risk_analysis",
            llm=llm,
            db_session=db_session,
            description="Analyzes AML risk patterns and suspicious activity indicators",
        )

    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute risk analysis agent logic.

        Args:
            input_data: Dictionary with:
                - case_id: Case identifier
                - case_data: AML case context dict
                - retrieved_documents: Retrieved documents from retrieval agent
                - max_tokens: Max tokens for LLM response (optional)

        Returns:
            Dictionary with:
                - success: Boolean
                - risk_level: 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'
                - risk_score: Float 0-1
                - risk_signals: List of identified risk factors
                - analysis: Text analysis
                - confidence: Confidence score 0-1
        """
        try:
            case_id = input_data.get("case_id")
            case_data = input_data.get("case_data", {})
            retrieved_docs = input_data.get("retrieved_documents", [])

            self.logger.info(f"Analyzing risk for case {case_id}")

            # Build risk analysis prompt
            prompt = self._build_risk_prompt(case_data, retrieved_docs)

            # Call LLM for risk analysis
            response = await self.llm.apredict(prompt)

            # Parse response
            risk_analysis = self._parse_risk_response(response)

            # Create AgentRun record
            self._create_agent_run(
                agent_type="risk_analysis",
                input_text=f"case_id={case_id}",
                output_text=risk_analysis.get("analysis", ""),
                confidence_score=risk_analysis.get("confidence", 0.5),
                metadata={
                    "risk_level": risk_analysis.get("risk_level"),
                    "risk_score": risk_analysis.get("risk_score"),
                },
            )

            return {
                "success": True,
                "case_id": case_id,
                "risk_level": risk_analysis.get("risk_level", "UNKNOWN"),
                "risk_score": risk_analysis.get("risk_score", 0.0),
                "risk_signals": risk_analysis.get("risk_signals", []),
                "analysis": risk_analysis.get("analysis", ""),
                "confidence": risk_analysis.get("confidence", 0.5),
            }

        except Exception as e:
            self.logger.error(f"Error in risk analysis agent: {e}")
            return {
                "success": False,
                "error": str(e),
                "risk_level": "UNKNOWN",
                "risk_score": 0.0,
            }

    def _build_risk_prompt(
        self,
        case_data: Dict[str, Any],
        retrieved_docs: list[Dict[str, Any]],
    ) -> str:
        """Build prompt for risk analysis."""
        docs_text = "\n".join(
            [f"- {doc.get('chunk_text', '')[:200]}" for doc in retrieved_docs[:5]]
        )

        prompt = f"""You are an AML (Anti-Money Laundering) risk analyst. Analyze the following case data and supporting documents to assess AML risk.

CASE DATA:
{json.dumps(case_data, indent=2)}

SUPPORTING DOCUMENTS:
{docs_text}

Provide your analysis in JSON format with the following structure:
{{
  "risk_level": "LOW|MEDIUM|HIGH|CRITICAL",
  "risk_score": 0.0-1.0,
  "risk_signals": ["signal1", "signal2", ...],
  "analysis": "Detailed analysis text",
  "confidence": 0.0-1.0
}}

Focus on:
1. Transaction patterns and anomalies
2. Customer profile inconsistencies
3. Geographic risk factors
4. Regulatory red flags
5. Policy violations"""

        return prompt

    def _parse_risk_response(self, response: str) -> Dict[str, Any]:
        """Parse LLM response into structured format."""
        parsed = self._extract_json_from_text(response)

        # Validate and set defaults
        risk_analysis = {
            "risk_level": parsed.get("risk_level", "MEDIUM"),
            "risk_score": float(parsed.get("risk_score", 0.5)),
            "risk_signals": parsed.get("risk_signals", []),
            "analysis": parsed.get("analysis", response[:500]),
            "confidence": float(parsed.get("confidence", 0.5)),
        }

        # Validate risk_level
        valid_levels = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        if risk_analysis["risk_level"] not in valid_levels:
            risk_analysis["risk_level"] = "MEDIUM"

        # Clamp scores to 0-1
        risk_analysis["risk_score"] = max(0.0, min(1.0, risk_analysis["risk_score"]))
        risk_analysis["confidence"] = max(0.0, min(1.0, risk_analysis["confidence"]))

        return risk_analysis

    def assess_transaction_risk(
        self,
        transaction_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Synchronous method to assess transaction-level risk.

        Args:
            transaction_data: Transaction details

        Returns:
            Risk assessment dictionary
        """
        # Simple rule-based risk assessment
        risk_score = 0.0
        risk_signals = []

        amount = transaction_data.get("amount", 0)
        if amount > 10000:
            risk_score += 0.2
            risk_signals.append("High transaction amount")

        parties = transaction_data.get("parties", {})
        source_country = parties.get("source_country", "")
        dest_country = parties.get("destination_country", "")

        high_risk_countries = ["NK", "IR", "SY", "CU"]  # Example
        if source_country in high_risk_countries or dest_country in high_risk_countries:
            risk_score += 0.3
            risk_signals.append(f"High-risk jurisdiction involved")

        frequency = transaction_data.get("frequency", 0)
        if frequency > 10:
            risk_score += 0.15
            risk_signals.append("High transaction frequency")

        risk_score = min(1.0, risk_score)

        return {
            "risk_score": risk_score,
            "risk_signals": risk_signals,
            "assessment": "Transaction-level AML risk assessment",
        }
