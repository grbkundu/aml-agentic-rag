#!/usr/bin/env python3
"""
Simple keyword-based retrieval test.
Demonstrates lexical search without requiring embeddings/torch.
"""

import sys
import logging
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

from src.core.database import db_manager
from src.core.models import Document, DocumentChunk
from sqlalchemy import select, text


def keyword_search(query: str, top_k: int = 5):
    """
    Simple keyword-based retrieval using PostgreSQL FTS.
    No embeddings required.
    
    Args:
        query: Search query string
        top_k: Number of top results to return
    """
    logger.info(f"\n{'='*60}")
    logger.info(f"Testing Keyword-Based Retrieval (No Embeddings)")
    logger.info(f"Query: {query}")
    logger.info(f"Top K: {top_k}")
    logger.info(f"{'='*60}\n")
    
    try:
        session = next(db_manager.get_session())
        
        # Step 1: Check documents
        logger.info("Step 1: Checking ingested documents...")
        documents = session.query(Document).all()
        logger.info(f"Found {len(documents)} documents in database")
        for doc in documents:
            logger.info(f"  - {doc.title} ({doc.chunk_count} chunks)")
        
        if not documents:
            logger.error("No documents found. Please ingest documents first.")
            logger.info("Try: python main.py --ingest --file data/FATF*.pdf")
            return False
        
        # Step 2: Perform lexical search (PostgreSQL FTS)
        logger.info(f"\nStep 2: Performing full-text search...")
        
        sql = text("""
            SELECT 
                dc.id,
                dc.chunk_text,
                d.title,
                dc.chunk_index,
                ts_rank(to_tsvector('english', dc.chunk_text), 
                       plainto_tsquery('english', :query)) as rank
            FROM document_chunks dc
            JOIN documents d ON dc.document_id = d.id
            WHERE to_tsvector('english', dc.chunk_text) @@ plainto_tsquery('english', :query)
            ORDER BY rank DESC, d.title, dc.chunk_index
            LIMIT :limit
        """)
        
        results = session.execute(
            sql, {"query": query, "limit": top_k}
        ).fetchall()
        
        # Step 3: Display results
        logger.info(f"\n{'='*60}")
        logger.info(f"SEARCH RESULTS ({len(results)} found)")
        logger.info(f"{'='*60}\n")
        
        if not results:
            logger.info("No results found for this query.")
        else:
            for i, (chunk_id, chunk_text, doc_title, chunk_index, rank) in enumerate(results, 1):
                logger.info(f"Result {i}:")
                logger.info(f"  Document: {doc_title}")
                logger.info(f"  Chunk Index: {chunk_index}")
                logger.info(f"  Relevance Score: {float(rank):.4f}")
                logger.info(f"  Text Preview:")
                text_preview = chunk_text[:400] if chunk_text else "[empty]"
                for line in text_preview.split('\n'):
                    logger.info(f"    {line}")
                logger.info("")
        
        session.close()
        return True
        
    except Exception as e:
        logger.error(f"Error during retrieval: {str(e)}", exc_info=True)
        return False


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        logger.info("Usage: python scripts/test_retrieval_simple.py <query> [top_k]")
        logger.info("\nExamples:")
        logger.info("  python scripts/test_retrieval_simple.py 'money laundering'")
        logger.info("  python scripts/test_retrieval_simple.py 'AML compliance' 10")
        logger.info("  python scripts/test_retrieval_simple.py 'financial' 3")
        logger.info("\nNote: This uses keyword search (no embeddings/torch needed)")
        sys.exit(1)
    
    query = sys.argv[1]
    top_k = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    
    success = keyword_search(query, top_k)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
