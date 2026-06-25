"""
Document processing module for AML Agentic RAG.
Handles file ingestion, text extraction, chunking, embedding generation, and metadata extraction.
"""

import hashlib
import logging
import re
from pathlib import Path
from typing import Optional
from datetime import datetime
import json

from sqlalchemy.orm import Session
from sqlalchemy import select

from src.core.models import Document, DocumentChunk
from src.ingestion.embedding_service import EmbeddingService

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Process documents and create chunks with embeddings for RAG."""

    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
        supported_formats: list[str] = None,
        embedding_enabled: bool = True,
    ):
        """
        Initialize DocumentProcessor.

        Args:
            chunk_size: Number of tokens per chunk
            chunk_overlap: Number of overlapping tokens between chunks
            supported_formats: List of supported file extensions (e.g., ['.pdf', '.txt', '.docx'])
            embedding_enabled: Whether to generate embeddings during ingestion
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.supported_formats = supported_formats or [".pdf", ".txt", ".docx"]
        self._token_counter = 0
        self.embedding_enabled = embedding_enabled
        
        # Initialize embedding service if enabled
        self.embedding_service = None
        if embedding_enabled:
            try:
                self.embedding_service = EmbeddingService()
                self.embedding_service.initialize()
                logger.info("Embedding service initialized for document processing")
            except Exception as e:
                logger.warning(f"Could not initialize embedding service: {e}. Continuing without embeddings.")
                self.embedding_enabled = False

    def process_document(
        self,
        file_path: str,
        source_type: str = "document",
        metadata: Optional[dict] = None,
        db_session: Optional[Session] = None,
    ) -> tuple[Document, list[DocumentChunk]]:
        """
        Process a document and return Document + Chunks with embeddings.

        Args:
            file_path: Path to the document file
            source_type: Type of source (e.g., 'pdf', 'regulation', 'policy', 'transaction_report')
            metadata: Additional metadata dictionary
            db_session: SQLAlchemy session for database operations

        Returns:
            Tuple of (Document ORM object, list of DocumentChunk ORM objects with embeddings)

        Raises:
            ValueError: If file format not supported or file not found
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise ValueError(f"File not found: {file_path}")

        if file_path.suffix.lower() not in self.supported_formats:
            raise ValueError(
                f"Unsupported file format: {file_path.suffix}. "
                f"Supported: {self.supported_formats}"
            )

        # Extract text from file
        logger.info(f"Processing document: {file_path.name}")
        text = self._extract_text(file_path)
        logger.info(
            f"Extracted text from {file_path.name}: {len(text):,} characters"
        )

        # Calculate document hash for deduplication
        doc_hash = self._calculate_hash(text)
        logger.info(f"Calculated document hash for {file_path.name}: {doc_hash[:8]}...")

        if db_session:
            existing_document = db_session.execute(
                select(Document).where(Document.document_hash == doc_hash)
            ).scalar_one_or_none()
            if existing_document is not None:
                existing_chunks = list(existing_document.chunks)
                setattr(existing_document, "_ingestion_skipped_duplicate", True)
                logger.info(
                    f"Document {file_path.name} already ingested as {existing_document.id} "
                    f"with {len(existing_chunks)} chunks; skipping duplicate insert"
                )
                return existing_document, existing_chunks

        # Create Document record
        document = Document(
            title=file_path.stem,
            source_type=source_type,
            file_path=str(file_path),
            document_hash=doc_hash,
            file_size_bytes=file_path.stat().st_size,
            ingested_at=datetime.utcnow(),
            extra_metadata=metadata or {},
        )
        setattr(document, "_ingestion_skipped_duplicate", False)

        # Create chunks
        logger.info(
            f"Chunking document {file_path.name} with size={self.chunk_size}, overlap={self.chunk_overlap}"
        )
        chunks_text = self._chunk_text(text)
        document.chunk_count = len(chunks_text)
        logger.info(f"Created {len(chunks_text)} text chunks for {file_path.name}")

        # Generate embeddings for chunks if enabled
        embeddings = None
        if self.embedding_enabled and self.embedding_service:
            try:
                logger.info(f"Generating embeddings for {len(chunks_text)} chunks...")
                embeddings = self.embedding_service.embed_batch(chunks_text)
                logger.info(f"Generated embeddings: shape={embeddings.shape}")
            except Exception as e:
                logger.warning(f"Failed to generate embeddings: {e}. Continuing without embeddings.")
                embeddings = None

        # Create chunks with embeddings
        chunks = []
        for idx, chunk_text in enumerate(chunks_text):
            chunk_data = {
                "document": document,
                "chunk_index": idx,
                "chunk_text": chunk_text,
                "extra_metadata": {
                    "source_file": file_path.name,
                    "chunk_position": idx,
                    "total_chunks": len(chunks_text),
                },
            }
            
            # Add embedding if available
            if embeddings is not None:
                # pgvector can handle lists or numpy arrays
                chunk_data["embedding"] = embeddings[idx].tolist() if hasattr(embeddings[idx], 'tolist') else embeddings[idx]
                chunk_data["embedding_model"] = "sentence-transformers/all-MiniLM-L6-v2"
                chunk_data["embedded_at"] = datetime.utcnow()
            
            chunk = DocumentChunk(**chunk_data)
            chunks.append(chunk)

        logger.info(
            f"Created {len(chunks)} chunks from {file_path.name} "
            f"(hash: {doc_hash[:8]}..., embedding: {'yes' if embeddings is not None else 'no'})"
        )

        # Save to database if session provided
        if db_session:
            try:
                logger.info(f"Saving document record for {file_path.name} to database")
                db_session.add(document)
                db_session.flush()  # Get document ID
                logger.info(
                    f"Document record saved with id {document.id}; persisting {len(chunks)} chunks"
                )
                db_session.add_all(chunks)
                db_session.commit()
                logger.info(
                    f"Saved document {document.id} with {len(chunks)} chunks to database"
                )
            except Exception as e:
                db_session.rollback()
                logger.error(f"Error saving document to database: {e}")
                raise

        return document, chunks

    def _extract_text(self, file_path: Path) -> str:
        """Extract text from file based on extension."""
        suffix = file_path.suffix.lower()

        if suffix == ".txt":
            return self._extract_text_from_txt(file_path)
        elif suffix == ".pdf":
            return self._extract_text_from_pdf(file_path)
        elif suffix == ".docx":
            return self._extract_text_from_docx(file_path)
        else:
            raise ValueError(f"Unsupported file format: {suffix}")

    def _extract_text_from_txt(self, file_path: Path) -> str:
        """Extract text from TXT file."""
        for encoding in ("utf-8", "latin-1", "cp1252"):
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    text = f.read()
                logger.debug(f"Extracted {len(text)} characters from TXT file ({encoding})")
                return text
            except UnicodeDecodeError:
                continue
        # Last resort: decode with replacement
        with open(file_path, "rb") as f:
            text = f.read().decode("utf-8", errors="replace")
        return text

    def _extract_text_from_pdf(self, file_path: Path) -> str:
        """Extract text from PDF file."""
        try:
            import pypdf
        except ImportError:
            raise ImportError(
                "pypdf not installed. Install with: pip install pypdf"
            )

        try:
            text = []
            with open(file_path, "rb") as f:
                reader = pypdf.PdfReader(f)
                total_pages = len(reader.pages)
                logger.info(
                    f"Starting PDF extraction for {file_path.name}: {total_pages} pages"
                )
                for page_num, page in enumerate(reader.pages):
                    page_text = page.extract_text()
                    if page_text:
                        text.append(f"--- Page {page_num + 1} ---\n{page_text}")
                    if (page_num + 1) % 10 == 0 or (page_num + 1) == total_pages:
                        logger.info(
                            f"Extracted PDF page {page_num + 1}/{total_pages} for {file_path.name}"
                        )

            full_text = "\n".join(text)
            logger.debug(
                f"Extracted {len(full_text)} characters from PDF "
                f"({total_pages} pages)"
            )
            return full_text
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
            raise

    def _extract_text_from_docx(self, file_path: Path) -> str:
        """Extract text from DOCX file."""
        try:
            from docx import Document as DocxDocument
        except ImportError:
            raise ImportError(
                "python-docx not installed. Install with: pip install python-docx"
            )

        try:
            doc = DocxDocument(file_path)
            text = []
            for para in doc.paragraphs:
                if para.text.strip():
                    text.append(para.text)

            full_text = "\n".join(text)
            logger.debug(f"Extracted {len(full_text)} characters from DOCX")
            return full_text
        except Exception as e:
            logger.error(f"Error extracting text from DOCX: {e}")
            raise

    def _chunk_text(self, text: str) -> list[str]:
        """
        Split text into chunks with overlap.

        Strategy: Split on sentences/paragraphs, then group into chunks.
        """
        chunks = []
        buffer: list[str] = []

        # Stream tokens instead of materializing text.split() for large PDFs.
        for match in re.finditer(r"\S+", text):
            buffer.append(match.group(0))

            if len(buffer) == self.chunk_size:
                chunks.append(" ".join(buffer))
                buffer = (
                    buffer[-self.chunk_overlap :]
                    if self.chunk_overlap > 0
                    else []
                )

        if buffer and (not chunks or len(buffer) > self.chunk_overlap):
            chunks.append(" ".join(buffer))

        logger.debug(
            f"Chunked text into {len(chunks)} chunks "
            f"(size={self.chunk_size}, overlap={self.chunk_overlap})"
        )
        return chunks

    def _calculate_hash(self, text: str) -> str:
        """Calculate SHA256 hash of document text for deduplication."""
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def batch_ingest(
        self,
        directory_path: str,
        source_type: str = "document",
        recursive: bool = True,
        db_session: Optional[Session] = None,
    ) -> dict:
        """
        Batch ingest documents from a directory.

        Args:
            directory_path: Path to directory containing documents
            source_type: Source type for all documents
            recursive: Whether to search subdirectories
            db_session: SQLAlchemy session

        Returns:
            Dictionary with ingestion statistics
        """
        directory_path = Path(directory_path)

        if not directory_path.is_dir():
            raise ValueError(f"Directory not found: {directory_path}")

        logger.info(f"Starting batch ingestion from {directory_path}")

        stats = {
            "total_files": 0,
            "processed_files": 0,
            "failed_files": 0,
            "total_chunks": 0,
            "total_embeddings_generated": 0,
            "errors": [],
        }

        # Find all supported files
        if recursive:
            files = [
                f for ext in self.supported_formats
                for f in directory_path.rglob(f"*{ext}")
            ]
        else:
            files = [
                f for ext in self.supported_formats
                for f in directory_path.glob(f"*{ext}")
            ]

        stats["total_files"] = len(files)
        logger.info(f"Found {len(files)} documents to process")

        for file_path in files:
            try:
                doc, chunks = self.process_document(
                    file_path=str(file_path),
                    source_type=source_type,
                    db_session=db_session,
                )
                stats["processed_files"] += 1
                stats["total_chunks"] += len(chunks)
                # Count chunks with embeddings
                chunks_with_embeddings = sum(1 for c in chunks if c.embedding is not None)
                stats["total_embeddings_generated"] += chunks_with_embeddings
            except Exception as e:
                stats["failed_files"] += 1
                error_msg = f"Failed to process {file_path.name}: {str(e)}"
                stats["errors"].append(error_msg)
                logger.error(error_msg)

        logger.info(
            f"Batch ingestion complete: {stats['processed_files']} processed, "
            f"{stats['failed_files']} failed, "
            f"{stats['total_chunks']} total chunks, "
            f"{stats['total_embeddings_generated']} embeddings generated"
        )

        return stats
