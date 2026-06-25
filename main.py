#!/usr/bin/env python3
"""
AML Agentic RAG - Main Entry Point
"""
import sys
import logging
import argparse
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def setup_database():
    """Initialize database schema"""
    from src.core.database import db_manager
    from sqlalchemy import text
    try:
        logger.info("Setting up database schema...")
        # For now, we'll use raw SQL execution
        with db_manager.engine.connect() as conn:
            # Read and execute schema from file
            schema_file = Path(__file__).parent / "db_schema" / "001_initial_schema.sql"
            with open(schema_file, 'r') as f:
                schema_sql = f.read()
            
            # Split statements by semicolon and execute each
            statements = schema_sql.split(';')
            for statement in statements:
                stmt = statement.strip()
                if stmt:
                    conn.execute(text(stmt))
            
            conn.commit()
        
        logger.info("Database schema initialized successfully")
        return True
    except Exception as e:
        logger.error(f"Failed to setup database: {str(e)}")
        return False


def check_database_health():
    """Check database connection"""
    from src.core.database import db_manager
    logger.info("Checking database health...")
    if db_manager.health_check():
        logger.info("✓ Database connection successful")
        return True
    else:
        logger.error("✗ Database connection failed")
        return False


def ingest_document(file_path: str):
    """
    Ingest a document into the RAG system.
    
    Args:
        file_path: Path to document file (PDF, DOCX, or TXT)
    """
    from src.core.database import db_manager
    from src.ingestion.document_processor import DocumentProcessor
    
    try:
        file = Path(file_path)
        if not file.exists():
            logger.error(f"File not found: {file_path}")
            return False
        
        logger.info(f"Ingesting document: {file.name} ({file.stat().st_size} bytes)")
        
        # Initialize processor
        processor = DocumentProcessor()
        
        # Get database session
        session = next(db_manager.get_session())
        
        try:
            # Process document
            document, chunks = processor.process_document(str(file), db_session=session)
            skipped_duplicate = getattr(document, "_ingestion_skipped_duplicate", False)
            
            if skipped_duplicate:
                logger.info("✓ Document already ingested; reused existing database records")
            else:
                logger.info(f"✓ Document ingested successfully!")
            logger.info(f"  - Document ID: {document.id}")
            logger.info(f"  - Chunks created: {len(chunks)}")
            logger.info(f"  - File path: {document.file_path}")
            logger.info(f"  - File size: {document.file_size_bytes} bytes")
            logger.info(
                "  - Chunk persistence completed successfully"
                if not skipped_duplicate
                else "  - Existing chunk records retained; no override performed"
            )
            
            return True
        finally:
            session.close()
    
    except Exception as e:
        logger.error(f"Ingestion failed: {str(e)}", exc_info=True)
        return False


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="AML Agentic RAG - BFSI AML Investigation Copilot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --init-db          Initialize database schema
  python main.py --health-check     Check database connection
  python main.py --ingest --file data.pdf    Ingest document
  python main.py --run-case --case-id <id>   Run investigation for a case
        """
    )
    
    parser.add_argument('--init-db', action='store_true', help='Initialize database schema')
    parser.add_argument('--health-check', action='store_true', help='Check database health')
    parser.add_argument('--ingest', action='store_true', help='Ingest a document')
    parser.add_argument('--file', type=str, help='Document file path for ingestion')
    parser.add_argument('--run-case', action='store_true', help='Run investigation workflow')
    parser.add_argument('--case-id', type=str, help='Case ID for workflow execution')
    
    args = parser.parse_args()
    
    try:
        if args.health_check:
            check_database_health()
        
        elif args.init_db:
            setup_database()
        
        elif args.ingest:
            if not args.file:
                logger.error("--ingest requires --file argument")
                sys.exit(1)
            ingest_document(args.file)
        
        elif args.run_case:
            if not args.case_id:
                logger.error("--run-case requires --case-id argument")
                sys.exit(1)
            logger.info(f"Workflow execution stub for case: {args.case_id}")
            logger.info("(Phase 3: Orchestration layer to be implemented)")
        
        else:
            logger.info("AML Agentic RAG - BFSI AML Investigation Copilot")
            logger.info("Use --help to see available commands")
    
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
