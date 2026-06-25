-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE aml_rag_db TO aml_user;
