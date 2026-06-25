"""
Hybrid search module for AML Agentic RAG.
Combines semantic (pgvector) and lexical (FTS) search for comprehensive retrieval.
"""

import logging
from typing import Optional
from datetime import datetime

from sqlalchemy import select, func, text, and_
from sqlalchemy.orm import Session
from pgvector.sqlalchemy import Vector

from src.core.models import DocumentChunk, Document, RetrievalResult, AgentRun
from src.core.config import Settings

logger = logging.getLogger(__name__)


class HybridSearcher:
    """Perform hybrid semantic + lexical search on document chunks."""

    def __init__(
        self,
        semantic_weight: float = 0.6,
        lexical_weight: float = 0.4,
        top_k: int = 5,
    ):
        """
        Initialize HybridSearcher.

        Args:
            semantic_weight: Weight for semantic search (0-1)
            lexical_weight: Weight for lexical search (0-1)
            top_k: Number of top results to return
        """
        self.semantic_weight = semantic_weight
        self.lexical_weight = lexical_weight
        self.top_k = top_k

        # Validate weights sum to 1.0
        total_weight = semantic_weight + lexical_weight
        if abs(total_weight - 1.0) > 0.01:
            logger.warning(
                f"Weights sum to {total_weight}, normalizing to 1.0"
            )
            self.semantic_weight = semantic_weight / total_weight
            self.lexical_weight = lexical_weight / total_weight

    def semantic_search(
        self,
        query_embedding: list[float],
        db_session: Session,
        limit: int = None,
        similarity_threshold: float = 0.0,
    ) -> list[tuple[DocumentChunk, float]]:
        """
        Perform semantic search using pgvector.

        Args:
            query_embedding: Query embedding vector
            db_session: SQLAlchemy session
            limit: Maximum number of results
            similarity_threshold: Minimum similarity score (0-1)

        Returns:
            List of (DocumentChunk, similarity_score) tuples
        """
        if limit is None:
            limit = self.top_k

        try:
            # Query using pgvector distance (cosine similarity)
            # Lower distance = higher similarity
            stmt = (
                select(
                    DocumentChunk,
                    (1 - (DocumentChunk.embedding.cosine_distance(query_embedding)))
                    .label("similarity"),
                )
                .order_by(DocumentChunk.embedding.cosine_distance(query_embedding))
                .limit(limit)
            )

            results = db_session.execute(stmt).all()
            logger.debug(f"Semantic search returned {len(results)} results")

            # Filter by threshold and return
            filtered_results = [
                (chunk, float(score))
                for chunk, score in results
                if float(score) >= similarity_threshold
            ]

            return filtered_results

        except Exception as e:
            logger.error(f"Error in semantic search: {e}")
            raise

    def lexical_search(
        self,
        query_text: str,
        db_session: Session,
        limit: int = None,
        similarity_threshold: float = 0.0,
    ) -> list[tuple[DocumentChunk, float]]:
        """
        Perform lexical search using PostgreSQL full-text search.

        Args:
            query_text: Query text
            db_session: SQLAlchemy session
            limit: Maximum number of results
            similarity_threshold: Minimum relevance score (0-1)

        Returns:
            List of (DocumentChunk, relevance_score) tuples
        """
        if limit is None:
            limit = self.top_k

        try:
            # Convert query to tsquery format
            # Replace spaces with & for AND operation
            query_terms = " & ".join(query_text.split())

            # Raw SQL query using FTS
            sql = text(
                """
                SELECT dc.id, dc.chunk_text, ts_rank(to_tsvector('english', dc.chunk_text), 
                       plainto_tsquery('english', :query)) as rank
                FROM document_chunks dc
                WHERE to_tsvector('english', dc.chunk_text) @@ plainto_tsquery('english', :query)
                ORDER BY rank DESC
                LIMIT :limit
                """
            )

            results = db_session.execute(
                sql, {"query": query_text, "limit": limit}
            ).all()

            logger.debug(f"Lexical search returned {len(results)} results")

            # Fetch full objects and return with scores
            chunk_results = []
            for chunk_id, chunk_text, rank in results:
                chunk = db_session.get(DocumentChunk, chunk_id)
                if chunk and float(rank) >= similarity_threshold:
                    chunk_results.append((chunk, float(rank)))

            return chunk_results

        except Exception as e:
            logger.error(f"Error in lexical search: {e}")
            raise

    def hybrid_search(
        self,
        query_text: str,
        query_embedding: list[float],
        db_session: Session,
        limit: int = None,
        confidence_threshold: float = 0.0,
    ) -> list[dict]:
        """
        Perform hybrid search combining semantic and lexical approaches.

        Args:
            query_text: Query text
            query_embedding: Query embedding vector
            db_session: SQLAlchemy session
            limit: Maximum number of results
            confidence_threshold: Minimum confidence score (0-1)

        Returns:
            List of result dicts with chunk, scores, and metadata
        """
        if limit is None:
            limit = self.top_k

        logger.info(f"Hybrid search for query: {query_text[:100]}...")

        try:
            # Perform both searches
            semantic_results = self.semantic_search(
                query_embedding, db_session, limit=limit * 2
            )
            lexical_results = self.lexical_search(
                query_text, db_session, limit=limit * 2
            )

            logger.debug(
                f"Semantic results: {len(semantic_results)}, "
                f"Lexical results: {len(lexical_results)}"
            )

            # Combine results by chunk ID
            combined = {}

            # Add semantic results
            for chunk, score in semantic_results:
                if chunk.id not in combined:
                    combined[chunk.id] = {
                        "chunk": chunk,
                        "semantic_score": score,
                        "lexical_score": 0.0,
                    }
                else:
                    combined[chunk.id]["semantic_score"] = score

            # Add lexical results
            for chunk, score in lexical_results:
                if chunk.id not in combined:
                    combined[chunk.id] = {
                        "chunk": chunk,
                        "semantic_score": 0.0,
                        "lexical_score": score,
                    }
                else:
                    combined[chunk.id]["lexical_score"] = score

            # Calculate combined scores
            for chunk_id, result in combined.items():
                sem_score = result["semantic_score"]
                lex_score = result["lexical_score"]

                # Normalize lexical score to 0-1 range
                # ts_rank returns 0-1 in most cases
                lex_normalized = min(lex_score, 1.0)

                combined_score = (
                    self.semantic_weight * sem_score +
                    self.lexical_weight * lex_normalized
                )

                result["combined_score"] = combined_score

            # Sort by combined score and filter by threshold
            sorted_results = sorted(
                combined.values(),
                key=lambda x: x["combined_score"],
                reverse=True,
            )

            filtered_results = [
                r for r in sorted_results
                if r["combined_score"] >= confidence_threshold
            ][:limit]

            logger.info(
                f"Hybrid search returned {len(filtered_results)} results "
                f"(confidence >= {confidence_threshold})"
            )

            return filtered_results

        except Exception as e:
            logger.error(f"Error in hybrid search: {e}")
            raise

    def search(
        self,
        query_text: str,
        query_embedding: list[float],
        db_session: Session,
        limit: int = None,
        confidence_threshold: float = 0.0,
    ) -> list[dict]:
        """
        Unified search interface.

        Args:
            query_text: Query text
            query_embedding: Query embedding vector
            db_session: SQLAlchemy session
            limit: Maximum number of results
            confidence_threshold: Minimum confidence score

        Returns:
            List of result dicts
        """
        return self.hybrid_search(
            query_text=query_text,
            query_embedding=query_embedding,
            db_session=db_session,
            limit=limit or self.top_k,
            confidence_threshold=confidence_threshold,
        )

    def search_by_document(
        self,
        document_id: str,
        db_session: Session,
        limit: int = None,
    ) -> list[DocumentChunk]:
        """
        Find similar chunks from same or related documents.

        Args:
            document_id: Document ID
            db_session: SQLAlchemy session
            limit: Maximum number of results

        Returns:
            List of similar DocumentChunks
        """
        if limit is None:
            limit = self.top_k

        try:
            # Get the first chunk of the document
            doc_chunk = db_session.execute(
                select(DocumentChunk)
                .where(DocumentChunk.document_id == document_id)
                .limit(1)
            ).scalar()

            if not doc_chunk or not doc_chunk.embedding:
                logger.warning(f"Document {document_id} has no embeddings")
                return []

            # Find similar chunks
            results = self.semantic_search(
                doc_chunk.embedding, db_session, limit=limit
            )

            return [chunk for chunk, score in results]

        except Exception as e:
            logger.error(f"Error in document-based search: {e}")
            raise
