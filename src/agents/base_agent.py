"""
Base agent module for AML Agentic RAG.
Defines base class and interfaces for all specialist agents.
"""

import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from datetime import datetime
import uuid

from sqlalchemy.orm import Session

from src.core.models import AgentRun
from src.core.config import Settings

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """Base class for all specialist agents."""

    def __init__(
        self,
        name: str,
        llm: Any,
        db_session: Optional[Session] = None,
        description: str = "",
    ):
        """
        Initialize BaseAgent.

        Args:
            name: Agent name (e.g., 'retrieval', 'risk_analysis')
            llm: Language model instance
            db_session: SQLAlchemy session for database operations
            description: Agent description
        """
        self.name = name
        self.llm = llm
        self.db_session = db_session
        self.description = description
        self.logger = logging.getLogger(f"agents.{name}")

    @abstractmethod
    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute agent logic.

        Args:
            input_data: Input dictionary with context and parameters

        Returns:
            Output dictionary with results
        """
        pass

    def _create_agent_run(
        self,
        agent_type: str,
        input_text: str,
        output_text: str,
        confidence_score: float = 0.0,
        metadata: Optional[Dict] = None,
    ) -> Optional[AgentRun]:
        """
        Create AgentRun record in database.

        Args:
            agent_type: Type of agent
            input_text: Input to the agent
            output_text: Output from the agent
            confidence_score: Confidence score (0-1)
            metadata: Additional metadata

        Returns:
            AgentRun ORM object or None if no session
        """
        if not self.db_session:
            return None

        try:
            agent_run = AgentRun(
                agent_type=agent_type,
                model_name=self.llm.model_name if hasattr(self.llm, "model_name") else "unknown",
                input_text=input_text[:5000],  # Truncate to 5000 chars
                output_text=output_text[:10000],  # Truncate to 10000 chars
                confidence_score=confidence_score,
                token_usage=metadata or {},
                executed_at=datetime.utcnow(),
            )

            self.db_session.add(agent_run)
            self.db_session.commit()

            self.logger.debug(f"Created AgentRun {agent_run.id}")
            return agent_run

        except Exception as e:
            self.logger.error(f"Error creating AgentRun: {e}")
            if self.db_session:
                self.db_session.rollback()
            return None

    def _extract_json_from_text(self, text: str) -> Dict[str, Any]:
        """
        Extract JSON from LLM output.

        Args:
            text: Raw text output from LLM

        Returns:
            Parsed JSON dictionary
        """
        import json
        import re

        try:
            # Try direct JSON parsing
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Try to extract JSON from markdown code blocks
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        # Try to extract JSON object
        json_match = re.search(r"\{.*?\}", text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                pass

        self.logger.warning(f"Could not extract JSON from: {text[:200]}")
        return {}

    def set_db_session(self, session: Session):
        """Set database session for this agent."""
        self.db_session = session
