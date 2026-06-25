#!/usr/bin/env python3
"""
Test script for retrieval API.
Demonstrates how to query ingested documents using hybrid search.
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
from src.ingestion.embedding_service import EmbeddingService
from src.retrieval.hybrid_search import HybridSearcher
from src.core.models import Document


def test_retrieval(query: str, top_k: int = 5):
    """
    Test retrieval API with a query.
    
    Args:
        query: Search query string
        top_k: Number of top results to return
    """
    logger.info(f"\n{'='*60}")
    logger.info(f"Testing Retrieval API")
    logger.info(f"Query: {query}")
    logger.info(f"Top K: {top_k}")
    logger.info(f"{'='*60}\n")
    
    try:
        # Get database session
        session = next(db_manager.get_session())
        
        # Step 1: Check if documents are ingested
        logger.info("Step 1: Checking ingested documents...")
        documents = session.query(Document).all()
        logger.info(f"Found {len(documents)} documents in database")
        for doc in documents:
            logger.info(f"  - {doc.title} ({doc.chunk_count} chunks)")
        
        if not documents:
            logger.error("No documents found in database. Please ingest documents first.")
            logger.info("Try: python main.py --ingest --file data/FATF Recommendations 2012.pdf")
            return False
        
        # Step 2: Initialize embedding service
        logger.info("\nStep 2: Initializing embedding service...")
        embedding_service = EmbeddingService()
        embedding_service.initialize()
        logger.info(f"Embedding model: {embedding_service.model_name}")
        logger.info(f"Embedding dimension: {embedding_service.embedding_dim}")
        
        # Step 3: Generate query embedding
        logger.info(f"\nStep 3: Generating embedding for query...")
        query_embedding = embedding_service.embed_text(query)
        logger.info(f"Query embedding generated: {len(query_embedding)} dimensions")
        
        # Step 4: Initialize hybrid searcher
        logger.info(f"\nStep 4: Initializing hybrid searcher...")
        hybrid_searcher = HybridSearcher(
            semantic_weight=0.6,
            lexical_weight=0.4,
            top_k=top_k
        )
        logger.info(f"Hybrid search weights: semantic={hybrid_searcher.semantic_weight}, lexical={hybrid_searcher.lexical_weight}")
        
        # Step 5: Perform hybrid search
        logger.info(f"\nStep 5: Performing hybrid search...")
        results = hybrid_searcher.hybrid_search(
            query_text=query,
            query_embedding=query_embedding,
            db_session=session,
            limit=top_k
        )
        
        # Step 6: Display results
        logger.info(f"\n{'='*60}")
        logger.info(f"RETRIEVAL RESULTS ({len(results)} found)")
        logger.info(f"{'='*60}\n")
        
        for i, result in enumerate(results, 1):
            logger.info(f"Result {i}:")
            logger.info(f"  Document: {result.get('document_title', 'Unknown')}")
            logger.info(f"  Chunk Index: {result.get('chunk_index', 'N/A')}")
            logger.info(f"  Semantic Score: {result.get('semantic_score', 0):.4f}")
            logger.info(f"  Lexical Score: {result.get('lexical_score', 0):.4f}")
            logger.info(f"  Combined Score: {result.get('combined_score', 0):.4f}")
            logger.info(f"  Text Preview:")
            chunk_text = result.get('chunk_text', '')[:300]
            for line in chunk_text.split('\n'):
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
        logger.info("Usage: python scripts/test_retrieval.py <query> [top_k]")
        logger.info("\nExamples:")
        logger.info("  python scripts/test_retrieval.py 'money laundering risk'")
        logger.info("  python scripts/test_retrieval.py 'AML compliance requirements' 10")
        logger.info("\nMake sure documents are ingested first:")
        logger.info("  python main.py --ingest --file data/FATF Recommendations 2012.pdf")
        sys.exit(1)
    
    query = sys.argv[1]
    top_k = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    
    success = test_retrieval(query, top_k)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
