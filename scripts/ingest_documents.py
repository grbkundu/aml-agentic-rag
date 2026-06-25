#!/usr/bin/env python3
"""
Batch/single-file ingestion helper.

Examples:
  python scripts/ingest_documents.py --file data/sample_documents/aml_compliance_policy.txt
  python scripts/ingest_documents.py --dir data/sample_documents
"""

import argparse
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.core.database import db_manager
from src.ingestion.document_processor import DocumentProcessor

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def ingest_one(file_path: Path, processor: DocumentProcessor) -> tuple[int, int]:
    """Ingest one file and return (documents_ingested, chunks_created)."""
    session = next(db_manager.get_session())
    try:
        document, chunks = processor.process_document(str(file_path), db_session=session)
        logger.info(
            "Ingested %s | document_id=%s | chunks=%s",
            file_path.name,
            document.id,
            len(chunks),
        )
        return 1, len(chunks)
    except Exception:
        logger.exception("Failed to ingest %s", file_path)
        return 0, 0
    finally:
        session.close()


def collect_files(input_dir: Path) -> list[Path]:
    """Collect supported files recursively from a directory."""
    files = [p for p in input_dir.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS]
    return sorted(files)


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest AML documents into PostgreSQL RAG store")
    parser.add_argument("--file", type=str, help="Single file path (.pdf/.docx/.txt)")
    parser.add_argument("--dir", type=str, help="Directory path (recursive ingestion)")
    args = parser.parse_args()

    if not args.file and not args.dir:
        parser.error("Provide either --file or --dir")

    processor = DocumentProcessor()

    total_docs = 0
    total_chunks = 0

    if args.file:
        file_path = (PROJECT_ROOT / args.file).resolve() if not Path(args.file).is_absolute() else Path(args.file)
        if not file_path.exists() or file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            logger.error("Invalid file: %s", file_path)
            return 1
        docs, chunks = ingest_one(file_path, processor)
        total_docs += docs
        total_chunks += chunks

    if args.dir:
        dir_path = (PROJECT_ROOT / args.dir).resolve() if not Path(args.dir).is_absolute() else Path(args.dir)
        if not dir_path.exists() or not dir_path.is_dir():
            logger.error("Invalid directory: %s", dir_path)
            return 1

        files = collect_files(dir_path)
        if not files:
            logger.warning("No supported files found in %s", dir_path)
            return 0

        logger.info("Found %s files under %s", len(files), dir_path)
        for file_path in files:
            docs, chunks = ingest_one(file_path, processor)
            total_docs += docs
            total_chunks += chunks

    logger.info("Ingestion complete | documents=%s | chunks=%s", total_docs, total_chunks)
    return 0 if total_docs > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
