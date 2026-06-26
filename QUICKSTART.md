# QUICKSTART - AML Agentic RAG

Get the full pipeline running in 10 minutes.

## Step 1: Install Dependencies (2 minutes)

```powershell
.venv\Scripts\pip.exe install -r requirements.txt
```

Includes: PostgreSQL adapter, LangChain, LangGraph, sentence-transformers, PDF/DOCX parsers.

---

## Step 2: Environment Setup

### Copy Configuration Template
```powershell
Copy-Item .env.example .env
```

### Edit .env File
Add your LLM API key. MVP default is **Groq free-tier** (`llama-3.3-70b-versatile`). Change `LLM_MODEL` or `LLM_PROVIDER` to upgrade without any code changes.

**Option A: Groq (MVP default — free tier, fast)**
```ini
LLM_PROVIDER=groq
LLM_MODEL=llama-3.3-70b-versatile
GROQ_API_KEY=your_groq_api_key_here
# Free API key: https://console.groq.com/keys
```

**Option B: Anthropic Claude (stronger model)**
```ini
LLM_PROVIDER=anthropic
LLM_MODEL=claude-3-5-sonnet-20241022
ANTHROPIC_API_KEY=your_anthropic_api_key_here
```

**Option C: OpenAI**
```ini
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o
OPENAI_API_KEY=your_openai_api_key_here
```

---

## Step 3: Start PostgreSQL (2 minutes)

### Option A: Docker (Recommended)
```powershell
docker-compose up -d
```

Starts:
- PostgreSQL 16 with pgvector + full-text search
- pgAdmin (http://localhost:5050 | admin/admin)

Wait ~10 seconds for startup.

### Option B: Local PostgreSQL 16+ (without Docker)
If you already have PostgreSQL 16+ running locally:
```powershell
# Create database and user
psql -U postgres -c "CREATE DATABASE aml_rag_db;"
psql -U postgres -c "CREATE USER aml_user WITH PASSWORD 'aml_password';"
psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE aml_rag_db TO aml_user;"

# Enable required extensions
psql -U postgres -d aml_rag_db -c "CREATE EXTENSION IF NOT EXISTS vector;"
psql -U postgres -d aml_rag_db -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;"

# Update DATABASE_URL in .env to match your local setup
# DATABASE_URL=postgresql://aml_user:aml_password@localhost:5432/aml_rag_db
```

---

## Step 4: Initialize Database (1 minute)

```powershell
.venv\Scripts\python.exe main.py --init-db
```

Creates:
- 10 ORM-synced tables (documents, chunks, cases, agents, decisions, audit trails)
- pgvector indexes for semantic search
- Full-text search (FTS) indexes
- Foreign key constraints for audit lineage

---

## Step 5: Verify Setup (30 seconds)

```powershell
.venv\Scripts\python.exe main.py --health-check
```

Expected output:
```
✓ Database connection successful
```

---

## Step 6: Run End-to-End Test (1 minute)

Validate entire pipeline from ingestion → retrieval → agents → reporting:

```powershell
.venv\Scripts\python.exe tests\test_end_to_end.py
```

Tests:
- ✓ Document ingestion (PDF/DOCX/TXT parsing, chunking)
- ✓ Embedding generation (sentence-transformers)
- ✓ Hybrid search (semantic + lexical retrieval)
- ✓ Workflow state (LangGraph orchestration)
- ✓ HITL gates (reviewer decisions with audit)
- ✓ Report generation (Markdown + JSON)
- ✓ Audit trail logging (full lineage tracking)

**Expected output**: `✓ ALL TESTS COMPLETED SUCCESSFULLY`

---

## You're Done! ✓

Your system includes:

✓ **Ingestion**: PDF/DOCX/TXT parsing with chunking  
✓ **Embedding**: sentence-transformers/all-MiniLM-L6-v2 (384-dim vectors)  
✓ **Retrieval**: Hybrid search (pgvector + PostgreSQL FTS)  
✓ **Agents**: 4 sequential specialists (Retrieval → Risk → Policy → Summary)  
✓ **Workflow**: LangGraph with 2 HITL approval gates  
✓ **Output**: Markdown/JSON reports + full audit trails  
✓ **Database**: 10 audit-ready tables with lineage  

### Next Steps

**Option A: Ingest Real Documents**
```powershell
# Download AML compliance docs and put in data/documents/
.venv\Scripts\python.exe main.py --ingest data/documents
```

**Option B: Run a Case Investigation**
```powershell
# (After ingesting documents)
# Option 1: via main entrypoint
.venv\Scripts\python.exe main.py --run-case --case-id "CASE-2026-001"

# Option 2: interactive HITL demo runner
.venv\Scripts\python.exe scripts\run_investigation.py --case-id CASE-2026-001
```

**Option C: Extend the System**
- Add custom LLM agents in `src/agents/`
- Implement custom retrieval logic in `src/retrieval/`
- Add BFSI-specific policies in `src/workflows/`
- Build REST API in `src/api/`

---

## Useful Commands

```powershell
# Testing & Validation
.venv\Scripts\python.exe tests\test_end_to_end.py       # Full pipeline test
.venv\Scripts\python.exe main.py --health-check          # DB connection check

# Database Operations
.venv\Scripts\python.exe main.py --init-db               # Create schema
# Or reset database:
# .venv\Scripts\python.exe -c "from src.core.database import db_manager; from src.core.models import Base; Base.metadata.drop_all(bind=db_manager.engine); Base.metadata.create_all(bind=db_manager.engine); print('Done')"

# Document Ingestion
.venv\Scripts\python.exe main.py --ingest --file policy.pdf
.venv\Scripts\python.exe main.py --ingest data/documents

# Investigation
.venv\Scripts\python.exe main.py --run-case --case-id CASE-2026-001

# Interactive HITL demo
.venv\Scripts\python.exe scripts\run_investigation.py --case-id CASE-2026-001

# Retrieval diagnostics (hybrid: embedding + lexical)
.venv\Scripts\python.exe scripts\test_retrieval.py "money laundering risk" 5

# Retrieval diagnostics (lexical only, no embedding/torch needed)
.venv\Scripts\python.exe scripts\test_retrieval_simple.py "money laundering" 5

# View Database (pgAdmin)
# http://localhost:5050 (admin / admin)

# Docker Management
docker-compose up -d      # Start containers
docker-compose down       # Stop containers
docker-compose logs       # View logs
```

---

## Troubleshooting

### Port 5432 already in use
```powershell
docker ps                     # See running containers
docker-compose down           # Stop all containers
# Or edit docker-compose.yml and change port mapping
```

### Database connection fails
```powershell
.venv\Scripts\python.exe main.py --health-check
# Check DATABASE_URL in .env matches your setup
# Ensure PostgreSQL is running: docker-compose up -d
```

### Missing API key
- Edit `.env` and set your API key for the chosen provider (Groq/Anthropic/OpenAI)
- Also set `LLM_MODEL` if switching from the default (`llama-3.3-70b-versatile`)
- `.env` is ignored by git (listed in `.gitignore`) — your credentials will **not** be committed

### pgvector/pg_trgm extension missing
```sql
-- In pgAdmin Query Tool:
CREATE EXTENSION IF NOT EXISTS pgvector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

### Embedding model download fails
```powershell
# sentence-transformers downloads ~500MB on first run
# May need: pip install --upgrade sentence-transformers torch
```

---

## Documentation

- **Full Architecture**: [docs/aml_agentic_rag_architecture.md](docs/aml_agentic_rag_architecture.md)
- **Database Schema**: [db_schema/001_initial_schema.sql](db_schema/001_initial_schema.sql)
- **Configuration Options**: [.env.example](.env.example)
- **Code Structure**:
  - `src/core/` — Database models, config, connections
  - `src/ingestion/` — Document processing, embeddings
  - `src/retrieval/` — Hybrid search, ranking
  - `src/agents/` — Risk, policy, summary specialists
  - `src/workflow/` — LangGraph orchestration, gates
  - `src/outputs/` — Reports, audit trails
    - `tests/test_end_to_end.py` — Full pipeline validation

---

## Architecture Overview

```
Documents (PDF/DOCX/TXT)
    ↓
[Document Processor] → Chunks (512 tokens, 50 overlap)
    ↓
[Embedding Service] → pgvector (384-dim all-MiniLM-L6-v2)
    ↓
[Hybrid Search]
├─ Semantic: pgvector IVFFlat index + cosine distance
└─ Lexical: PostgreSQL FTS (full-text search)
    ↓
[Rank Fusion] → RRF + score normalization
    ↓
[Sequential Agents] (LangGraph)
├─ Retrieval Agent: Fetches documents
├─ Risk Agent: Analyzes AML risk patterns
├─ Policy Agent: Checks regulatory compliance
└─ Summary Agent: Generates recommendations
    ↓
[HITL Gate 1] → Analyst review
    ↓
[HITL Gate 2] → Manager approval
    ↓
[Report Generator] → Markdown + JSON
[Audit Trail] → Lineage + compliance log
```
