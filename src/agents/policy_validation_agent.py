"""
Policy Validation Agent for AML Agentic RAG.
Validates cases against regulatory policies and requirements.
"""

import logging
import json
from typing import Optional, Dict, Any
from datetime import datetime

from sqlalchemy.orm import Session

from src.agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)


class PolicyValidationAgent(BaseAgent):
    """
    Policy Validation Agent - Validates cases against regulatory policies.
    
    Responsible for:
    - Checking regulatory compliance
    - Validating policy requirements
    - Identifying policy violations
    - Generating compliance reports
    """

    def __init__(
        self,
        llm: Any,
        db_session: Optional[Session] = None,
    ):
        """
        Initialize PolicyValidationAgent.

        Args:
            llm: Language model instance
            db_session: SQLAlchemy session
        """
        super().__init__(
            name="policy_validation",
            llm=llm,
            db_session=db_session,
            description="Validates cases against regulatory policies and compliance requirements",
        )

    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute policy validation agent logic.

        Args:
            input_data: Dictionary with:
                - case_id: Case identifier
                - case_data: AML case context dict
                - retrieved_policies: Policy documents from retrieval agent
                - alert_rule: Alert rule name (optional)

        Returns:
            Dictionary with:
                - success: Boolean
                - compliant: Boolean
                - violations: List of policy violations
                - requirements_met: List of met requirements
                - validation_report: Detailed report
                - confidence: Confidence score 0-1
        """
        try:
            case_id = input_data.get("case_id")
            case_data = input_data.get("case_data", {})
            retrieved_policies = input_data.get("retrieved_policies", [])

            self.logger.info(f"Validating policy compliance for case {case_id}")

            # Build validation prompt
            prompt = self._build_validation_prompt(case_data, retrieved_policies)

            # Call LLM for validation
            response = await self.llm.apredict(prompt)

            # Parse response
            validation_result = self._parse_validation_response(response)

            # Create AgentRun record
            self._create_agent_run(
                agent_type="policy_validation",
                input_text=f"case_id={case_id}",
                output_text=validation_result.get("validation_report", ""),
                confidence_score=validation_result.get("confidence", 0.5),
                metadata={
                    "compliant": validation_result.get("compliant"),
                    "violations_count": len(validation_result.get("violations", [])),
                },
            )

            return {
                "success": True,
                "case_id": case_id,
                "compliant": validation_result.get("compliant", True),
                "violations": validation_result.get("violations", []),
                "requirements_met": validation_result.get("requirements_met", []),
                "validation_report": validation_result.get("validation_report", ""),
                "confidence": validation_result.get("confidence", 0.5),
            }

        except Exception as e:
            self.logger.error(f"Error in policy validation agent: {e}")
            return {
                "success": False,
                "error": str(e),
                "compliant": True,
                "violations": [],
            }

    def _build_validation_prompt(
        self,
        case_data: Dict[str, Any],
        retrieved_policies: list[Dict[str, Any]],
    ) -> str:
        """Build prompt for policy validation."""
        policies_text = "\n".join(
            [f"- {policy.get('chunk_text', '')[:300]}" for policy in retrieved_policies[:5]]
        )

        prompt = f"""You are a regulatory compliance officer. Validate the following case against relevant policies and regulations.

CASE DATA:
{json.dumps(case_data, indent=2)}

APPLICABLE POLICIES:
{policies_text}

Provide your validation in JSON format with the following structure:
{{
  "compliant": true|false,
  "violations": ["violation1", "violation2", ...],
  "requirements_met": ["requirement1", "requirement2", ...],
  "validation_report": "Detailed compliance analysis",
  "confidence": 0.0-1.0,
  "recommendations": ["recommendation1", ...]
}}

Check for:
1. Customer KYC (Know Your Customer) requirements
2. Transaction monitoring obligations
3. Suspicious activity reporting rules
4. Record-keeping requirements
5. Sanctions compliance
6. AML program requirements"""

        return prompt

    def _parse_validation_response(self, response: str) -> Dict[str, Any]:
        """Parse LLM response into structured format."""
        parsed = self._extract_json_from_text(response)

        # Validate and set defaults
        validation = {
            "compliant": parsed.get("compliant", True),
            "violations": parsed.get("violations", []),
            "requirements_met": parsed.get("requirements_met", []),
            "validation_report": parsed.get("validation_report", response[:1000]),
            "confidence": float(parsed.get("confidence", 0.5)),
            "recommendations": parsed.get("recommendations", []),
        }

        # Ensure compliant is boolean
        if isinstance(validation["compliant"], str):
            validation["compliant"] = validation["compliant"].lower() in ["true", "yes", "1"]

        # Clamp confidence to 0-1
        validation["confidence"] = max(0.0, min(1.0, validation["confidence"]))

        return validation

    def validate_kyc(self, customer_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Synchronous method for KYC validation.

        Args:
            customer_data: Customer information

        Returns:
            KYC validation result
        """
        violations = []
        requirements_met = []

        # Check required fields
        required_fields = ["name", "address", "id_document", "dob"]
        for field in required_fields:
            if field in customer_data and customer_data[field]:
                requirements_met.append(f"{field}_provided")
            else:
                violations.append(f"Missing {field}")

        # Check beneficial ownership
        if customer_data.get("is_pep"):
            violations.append("Politically Exposed Person - requires enhanced due diligence")

        # Check sanctions list
        if customer_data.get("on_sanctions_list"):
            violations.append("Customer on sanctions list - IMMEDIATE ACTION REQUIRED")

        return {
            "compliant": len(violations) == 0,
            "violations": violations,
            "requirements_met": requirements_met,
        }

    def validate_transaction(self, transaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Synchronous method for transaction validation.

        Args:
            transaction_data: Transaction details

        Returns:
            Transaction validation result
        """
        violations = []
        requirements_met = []

        # Check transaction documentation
        if transaction_data.get("has_invoice"):
            requirements_met.append("Invoice_provided")
        else:
            violations.append("Missing transaction documentation")

        # Check amount thresholds
        amount = transaction_data.get("amount", 0)
        if amount > 100000:
            violations.append("Large transaction requires additional review")

        if amount > 10000:
            requirements_met.append("CTR_reporting_applicable")

        # Check money laundering red flags
        if transaction_data.get("structuring"):
            violations.append("Possible structuring detected")

        if transaction_data.get("unusual_destination"):
            violations.append("Unusual destination - potential elevated risk")

        return {
            "compliant": len(violations) == 0,
            "violations": violations,
            "requirements_met": requirements_met,
        }
