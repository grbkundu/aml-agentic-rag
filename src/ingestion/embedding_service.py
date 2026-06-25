"""
Embedding service for AML Agentic RAG.
Generates vector embeddings for document chunks using HuggingFace transformers.
"""

import logging
from typing import Optional
import numpy as np
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import select

from src.core.models import DocumentChunk
from src.core.config import Settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Generate and manage embeddings for document chunks."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        batch_size: int = 32,
        device: str = "cpu",
    ):
        """
        Initialize EmbeddingService.

        Args:
            model_name: HuggingFace model identifier
            batch_size: Batch size for embedding generation
            device: Device to use ('cpu' or 'cuda')
        """
        self.model_name = model_name
        self.batch_size = batch_size
        self.device = device
        self.model = None
        self.embedding_dim = None

    def initialize(self):
        """Load the embedding model (lazy initialization)."""
        if self.model is not None:
            return

        try:
            from sentence_transformers import SentenceTransformer

            logger.info(f"Loading embedding model: {self.model_name}")
            self.model = SentenceTransformer(self.model_name, device=self.device)
            self.embedding_dim = self.model.get_sentence_embedding_dimension()
            logger.info(
                f"Model loaded successfully. Embedding dimension: {self.embedding_dim}"
            )
        except ImportError:
            raise ImportError(
                "sentence-transformers not installed. "
                "Install with: pip install sentence-transformers"
            )
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise

    def embed_text(self, text: str) -> np.ndarray:
        """
        Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector as numpy array
        """
        if self.model is None:
            self.initialize()

        try:
            embedding = self.model.encode(text, convert_to_numpy=True)
            return embedding
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            raise

    def embed_batch(self, texts: list[str]) -> np.ndarray:
        """
        Generate embeddings for multiple texts.

        Args:
            texts: List of texts to embed

        Returns:
            Array of embeddings (shape: [n_texts, embedding_dim])
        """
        if self.model is None:
            self.initialize()

        try:
            logger.debug(f"Embedding batch of {len(texts)} texts")
            embeddings = self.model.encode(
                texts, batch_size=self.batch_size, convert_to_numpy=True
            )
            logger.debug(f"Generated embeddings with shape: {embeddings.shape}")
            return embeddings
        except Exception as e:
            logger.error(f"Error generating batch embeddings: {e}")
            raise

    def embed_chunks(
        self,
        chunks: list[DocumentChunk],
        db_session: Session,
        skip_existing: bool = True,
    ) -> dict:
        """
        Generate embeddings for document chunks and store in database.

        Args:
            chunks: List of DocumentChunk objects
            db_session: SQLAlchemy session
            skip_existing: Skip chunks that already have embeddings

        Returns:
            Dictionary with embedding statistics
        """
        if self.model is None:
            self.initialize()

        logger.info(f"Embedding {len(chunks)} document chunks")

        # Filter out chunks that already have embeddings
        chunks_to_embed = chunks
        if skip_existing:
            chunks_to_embed = [c for c in chunks if c.embedding is None]
            logger.info(
                f"Skipping {len(chunks) - len(chunks_to_embed)} chunks "
                "that already have embeddings"
            )

        if not chunks_to_embed:
            logger.info("No chunks to embed")
            return {
                "total_chunks": len(chunks),
                "embedded_chunks": 0,
                "skipped_chunks": len(chunks),
                "errors": [],
            }

        stats = {
            "total_chunks": len(chunks),
            "embedded_chunks": 0,
            "skipped_chunks": len(chunks) - len(chunks_to_embed),
            "errors": [],
        }

        # Extract texts
        texts = [c.chunk_text for c in chunks_to_embed]

        try:
            # Generate embeddings
            embeddings = self.embed_batch(texts)

            # Store embeddings in database
            for chunk, embedding in zip(chunks_to_embed, embeddings):
                chunk.embedding = embedding.tolist()  # Store as list for pgvector
                chunk.embedding_model = self.model_name
                chunk.embedded_at = datetime.utcnow()

            # Commit to database
            db_session.add_all(chunks_to_embed)
            db_session.commit()

            stats["embedded_chunks"] = len(chunks_to_embed)
            logger.info(
                f"Successfully embedded {len(chunks_to_embed)} chunks "
                "and saved to database"
            )

        except Exception as e:
            db_session.rollback()
            error_msg = f"Error embedding chunks: {e}"
            stats["errors"].append(error_msg)
            logger.error(error_msg)
            raise

        return stats

    def batch_embed_from_database(
        self,
        db_session: Session,
        batch_size: int = 100,
        skip_existing: bool = True,
    ) -> dict:
        """
        Embed all chunks from database that don't have embeddings yet.

        Args:
            db_session: SQLAlchemy session
            batch_size: Process chunks in batches of this size
            skip_existing: Skip chunks that already have embeddings

        Returns:
            Dictionary with embedding statistics
        """
        if self.model is None:
            self.initialize()

        logger.info("Starting batch embedding from database")

        # Query chunks without embeddings
        if skip_existing:
            stmt = select(DocumentChunk).where(DocumentChunk.embedding == None)  # noqa: E711
        else:
            stmt = select(DocumentChunk)

        chunks = db_session.execute(stmt).scalars().all()
        total_chunks = len(chunks)

        logger.info(f"Found {total_chunks} chunks to embed")

        stats = {
            "total_chunks": total_chunks,
            "embedded_chunks": 0,
            "failed_batches": 0,
            "errors": [],
        }

        if total_chunks == 0:
            logger.info("No chunks to embed")
            return stats

        # Process in batches
        for i in range(0, total_chunks, batch_size):
            batch = chunks[i : i + batch_size]
            try:
                logger.info(f"Embedding batch {i // batch_size + 1} ({len(batch)} chunks)")
                batch_stats = self.embed_chunks(
                    batch, db_session, skip_existing=skip_existing
                )
                stats["embedded_chunks"] += batch_stats["embedded_chunks"]
                if batch_stats["errors"]:
                    stats["failed_batches"] += 1
                    stats["errors"].extend(batch_stats["errors"])
            except Exception as e:
                stats["failed_batches"] += 1
                error_msg = f"Error in batch {i // batch_size + 1}: {str(e)}"
                stats["errors"].append(error_msg)
                logger.error(error_msg)

        logger.info(
            f"Batch embedding complete: {stats['embedded_chunks']} embedded, "
            f"{stats['failed_batches']} failed batches"
        )

        return stats

    def get_embedding(self, text: str) -> list[float]:
        """
        Get embedding for text (returns as list for storage).

        Args:
            text: Text to embed

        Returns:
            Embedding as list
        """
        embedding = self.embed_text(text)
        return embedding.tolist()

    @property
    def is_initialized(self) -> bool:
        """Check if model is initialized."""
        return self.model is not None

    def unload_model(self):
        """Unload model from memory to free resources."""
        if self.model is not None:
            logger.info("Unloading embedding model")
            self.model = None
