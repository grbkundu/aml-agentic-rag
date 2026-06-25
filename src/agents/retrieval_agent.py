"""
Retrieval agent for AML Agentic RAG.
Fetches relevant documents and policies for case investigation.
"""

import logging
from typing import Optional, Dict, Any
from datetime import datetime

from sqlalchemy.orm import Session

from src.agents.base_agent import BaseAgent
from src.retrieval.hybrid_search import HybridSearcher
from src.ingestion.embedding_service import EmbeddingService
from src.core.models import RetrievalResult, AgentRun

logger = logging.getLogger(__name__)


class RetrievalAgent(BaseAgent):
    """
    Retrieval Agent - Fetches relevant documents for case investigation.
    
    Responsible for:
    - Converting case queries to embeddings
    - Performing hybrid semantic+lexical search
    - Ranking results by relevance
    - Storing retrieval results in database
    """

    def __init__(
        self,
        llm: Any,
        embedding_service: EmbeddingService,
        hybrid_searcher: HybridSearcher,
        db_session: Optional[Session] = None,
    ):
        """
        Initialize RetrievalAgent.

        Args:
            llm: Language model instance
            embedding_service: Service for generating embeddings
            hybrid_searcher: Hybrid search service
            db_session: SQLAlchemy session
        """
        super().__init__(
            name="retrieval",
            llm=llm,
            db_session=db_session,
            description="Retrieves relevant documents and policies for AML investigation",
        )
        self.embedding_service = embedding_service
        self.hybrid_searcher = hybrid_searcher

    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute retrieval agent logic.

        Args:
            input_data: Dictionary with:
                - case_id: Case identifier
                - query: Search query string
                - top_k: Number of results (optional, default 5)
                - confidence_threshold: Min confidence (optional, default 0.0)

        Returns:
            Dictionary with:
                - success: Boolean
                - retrieved_documents: List of document dicts
                - total_results: Count of results
                - agent_run_id: ID of AgentRun record
        """
        try:
            case_id = input_data.get("case_id")
            query = input_data.get("query", "")
            top_k = input_data.get("top_k", self.hybrid_searcher.top_k)
            confidence_threshold = input_data.get("confidence_threshold", 0.0)

            self.logger.info(f"Retrieving documents for case {case_id}: {query[:100]}")

            # Generate query embedding
            if not self.embedding_service.is_initialized:
                self.embedding_service.initialize()

            query_embedding = self.embedding_service.embed_text(query)

            # Perform hybrid search
            search_results = self.hybrid_searcher.hybrid_search(
                query_text=query,
                query_embedding=query_embedding.tolist(),
                db_session=self.db_session,
                limit=top_k,
                confidence_threshold=confidence_threshold,
            )

            self.logger.info(f"Found {len(search_results)} relevant documents")

            # Format results for return
            retrieved_documents = []
            for result in search_results:
                doc_dict = {
                    "chunk_id": result["chunk"].id,
                    "document_id": result["chunk"].document_id,
                    "chunk_text": result["chunk"].chunk_text,
                    "document_title": result["chunk"].document.title if result["chunk"].document else "Unknown",
                    "source_type": result["chunk"].document.source_type if result["chunk"].document else "unknown",
                    "semantic_score": result.get("semantic_score", 0.0),
                    "lexical_score": result.get("lexical_score", 0.0),
                    "combined_score": result.get("combined_score", 0.0),
                }
                retrieved_documents.append(doc_dict)

            # Store retrieval results in database if agent_run_id provided
            agent_run_id = input_data.get("agent_run_id")
            if agent_run_id and self.db_session:
                self._store_retrieval_results(agent_run_id, search_results)

            # Create AgentRun record
            output_text = f"Retrieved {len(search_results)} documents for query: {query}"
            avg_confidence = (
                sum(r.get("combined_score", 0) for r in search_results) / len(search_results)
                if search_results
                else 0.0
            )

            self._create_agent_run(
                agent_type="retrieval",
                input_text=f"case_id={case_id}, query={query}",
                output_text=output_text,
                confidence_score=avg_confidence,
                metadata={"query_tokens": len(query.split())},
            )

            return {
                "success": True,
                "retrieved_documents": retrieved_documents,
                "total_results": len(retrieved_documents),
                "average_confidence": avg_confidence,
                "case_id": case_id,
            }

        except Exception as e:
            self.logger.error(f"Error in retrieval agent: {e}")
            return {
                "success": False,
                "error": str(e),
                "retrieved_documents": [],
                "total_results": 0,
            }

    def _store_retrieval_results(
        self,
        agent_run_id: str,
        search_results: list[Dict[str, Any]],
    ):
        """
        Store retrieval results in database.

        Args:
            agent_run_id: AgentRun ID
            search_results: Search results from hybrid search
        """
        try:
            for idx, result in enumerate(search_results):
                chunk = result["chunk"]
                retrieval_result = RetrievalResult(
                    agent_run_id=agent_run_id,
                    chunk_id=chunk.id,
                    similarity_score=result.get("combined_score", 0.0),
                    retrieval_rank=idx,
                    retrieved_at=datetime.utcnow(),
                )
                self.db_session.add(retrieval_result)

            self.db_session.commit()
            self.logger.debug(f"Stored {len(search_results)} retrieval results")

        except Exception as e:
            self.logger.error(f"Error storing retrieval results: {e}")
            if self.db_session:
                self.db_session.rollback()

    def search_for_query(
        self,
        query: str,
        top_k: int = 5,
        confidence_threshold: float = 0.0,
    ) -> list[Dict[str, Any]]:
        """
        Convenience method for searching without async context.

        Args:
            query: Search query
            top_k: Number of results
            confidence_threshold: Minimum confidence

        Returns:
            List of result dictionaries
        """
        if not self.embedding_service.is_initialized:
            self.embedding_service.initialize()

        query_embedding = self.embedding_service.embed_text(query)

        search_results = self.hybrid_searcher.hybrid_search(
            query_text=query,
            query_embedding=query_embedding.tolist(),
            db_session=self.db_session,
            limit=top_k,
            confidence_threshold=confidence_threshold,
        )

        results = []
        for result in search_results:
            results.append({
                "chunk_id": result["chunk"].id,
                "document_id": result["chunk"].document_id,
                "chunk_text": result["chunk"].chunk_text,
                "combined_score": result.get("combined_score", 0.0),
            })

        return results
