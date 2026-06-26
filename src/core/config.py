"""
AML Agentic RAG - Core Configuration and Settings
"""
from pydantic_settings import BaseSettings
from typing import Optional, Literal
import os


class Settings(BaseSettings):
    """Application settings loaded from .env file"""
    
    # Database
    database_url: str = "postgresql://aml_user:aml_password@localhost:5432/aml_rag_db"
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "aml_user"
    db_password: str = "aml_password"
    db_name: str = "aml_rag_db"
    
    # LLM Provider
    llm_provider: Literal["groq", "anthropic", "openai"] = "groq"
    llm_model: str = "llama-3.3-70b-versatile"
    groq_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    
    # Embeddings
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_batch_size: int = 32
    
    # Retrieval
    retrieval_top_k: int = 5
    retrieval_semantic_weight: float = 0.6
    retrieval_lexical_weight: float = 0.4
    retrieval_confidence_threshold: float = 0.5
    
    # Agentic
    max_agent_iterations: int = 15
    agent_timeout_seconds: int = 300
    
    # Logging
    log_level: str = "INFO"
    log_format: Literal["json", "text"] = "json"
    
    # Environment
    environment: Literal["development", "staging", "production"] = "development"
    
    class Config:
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()
