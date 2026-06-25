"""
Database Connection and Session Management
"""
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import NullPool
from src.core.config import settings
from typing import Generator
import logging

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages database connections and sessions"""
    
    def __init__(self):
        self.engine = None
        self.SessionLocal = None
        self._initialize()
    
    def _initialize(self):
        """Initialize database engine and session factory"""
        try:
            # Create engine with connection pooling
            self.engine = create_engine(
                settings.database_url,
                echo=settings.environment == "development",
                pool_pre_ping=True,  # Verify connections before use
                poolclass=NullPool if settings.environment == "development" else None
            )
            
            # Create session factory
            self.SessionLocal = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=self.engine
            )
            
            logger.info(f"Database engine initialized: {settings.db_name}")
        except Exception as e:
            logger.error(f"Failed to initialize database: {str(e)}")
            raise
    
    def get_session(self) -> Generator[Session, None, None]:
        """Get a database session"""
        session = self.SessionLocal()
        try:
            yield session
        finally:
            session.close()
    
    def health_check(self) -> bool:
        """Check database connection health"""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as e:
            logger.error(f"Database health check failed: {str(e)}")
            return False
    
    def create_all_tables(self):
        """Create all tables from SQLAlchemy models"""
        from src.core.models import Base
        Base.metadata.create_all(bind=self.engine)
        logger.info("All tables created successfully")
    
    def drop_all_tables(self):
        """Drop all tables (use with caution)"""
        from src.core.models import Base
        Base.metadata.drop_all(bind=self.engine)
        logger.warning("All tables dropped")


# Global database manager instance
db_manager = DatabaseManager()
