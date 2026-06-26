# AML Agentic RAG - BFSI AML Investigation Copilot

A production-ready Python implementation of an Agentic RAG system for AML (Anti-Money Laundering) investigations using PostgreSQL + pgvector as the RAG database, LangGraph for orchestration, and human-in-the-loop (HITL) approval gates for compliance.

## Quick Start

### Prerequisites
- Python 3.11+
- Docker and Docker Compose
- PostgreSQL 16+ (or use Docker)
- Groq API key (free at https://console.groq.com/keys) — or Anthropic/OpenAI if you prefer a stronger model

### Setup

1. **Clone and navigate to the project:**
   ```bash
   cd aml_agentic_rag
   ```

2. **Create virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env — set GROQ_API_KEY (or another provider's key) and database URL
   ```

5. **Start PostgreSQL (choose one option):**
   ```bash
   # Option A: Docker (recommended)
   docker-compose up -d
   ```

   ```bash
   # Option B: Local PostgreSQL (without Docker)
   # Install PostgreSQL 16+, create database/user, then enable extensions:
   psql -U postgres -d aml_rag_db -c "CREATE EXTENSION IF NOT EXISTS vector;"
   psql -U postgres -d aml_rag_db -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;"
   ```

6. **Initialize database schema:**
   ```bash
   python main.py --init-db
   ```

7. **Verify database connection:**
   ```bash
   python main.py --health-check
   ```

## Project Structure

```
aml_agentic_rag/
├── src/
│   ├── core/                  # Core utilities and config
│   │   ├── config.py         # Settings and environment config
│   │   ├── database.py       # Database connection manager
│   │   ├── models.py         # SQLAlchemy ORM models
│   │   └── __init__.py
│   │
│   ├── ingestion/            # Document ingestion and processing
│   │   ├── document_processor.py
│   │   ├── embedding_service.py
│   │   └── __init__.py
│   │
│   ├── retrieval/            # PostgreSQL hybrid retrieval
│   │   ├── hybrid_search.py
│   │   ├── rank_fusion.py
│   │   └── __init__.py
│   │
│   ├── agents/               # Specialist agent implementations
│   │   ├── retrieval_agent.py
│   │   ├── risk_analysis_agent.py
│   │   ├── policy_validation_agent.py
│   │   ├── case_summary_agent.py
│   │   └── __init__.py
│   │
│   ├── workflow/             # LangGraph orchestration and HITL
│   │   ├── graph.py
│   │   ├── state.py
│   │   ├── hitl_gates.py
│   │   └── __init__.py
│   │
│   └── outputs/              # Report generation and audit
│       ├── case_report.py
│       ├── audit_trail.py
│       └── __init__.py
│
├── db_schema/                # Database migrations
│   └── 001_initial_schema.sql
│
├── docker/                   # Docker configuration
│   └── init-db.sql          # PostgreSQL initialization
│
├── data/                     # Sample data and test cases
│   └── sample_documents/
│
├── config/                   # Configuration files
├── scripts/                  # Manual runners and diagnostic scripts
│   ├── run_investigation.py
│   ├── test_retrieval.py
│   ├── test_retrieval_simple.py
│   └── ingest_documents.py
│
├── docs/                     # Architecture and operational docs
│   ├── aml_agentic_rag_architecture.md
│   ├── POSTGRES_SETUP.md
│   └── discussion-cheat-sheet.md
│
├── docker-compose.yml        # PostgreSQL + pgvector stack
├── requirements.txt          # Python dependencies
├── .env.example              # Environment variables template
├── main.py                   # Main entry point
└── README.md                 # This file
```

## Key Features

### 1. Evidence-First Architecture
- All recommendations must be backed by retrieved evidence
- Citation-required responses with chunk IDs and policy references
- Low-confidence fallback behavior for uncertain outputs

### 2. Human-in-the-Loop (HITL) Governance
- **Gate 1**: Analyst evidence review and approval
- **Gate 2**: Compliance reviewer recommendation sign-off
- Reviewer edits are persisted and traced
- Full audit trail of all decisions

### 3. Hybrid Retrieval (PostgreSQL + pgvector)
- Semantic search using pgvector embeddings
- Full-text search using PostgreSQL GIN indexes
- Configurable rank fusion (default: 60% semantic, 40% lexical)
- Hybrid weighting and deduplication

### 4. Agentic Orchestration with LangGraph
- Coordinator agent orchestrates specialist agents
- Clear tool contracts and responsibilities
- Conditional routing based on case context
- Timeout and retry controls

### 5. Audit-Ready Outputs
- Full lineage from prompt to recommendation
- Evidence chunk citations with scores
- Policy clause references and applicability
- Reviewer rationale and edits logged
- Complete audit trail for compliance

## Configuration

### Environment Variables
See `.env.example` for all available settings:

```bash
# Database
DATABASE_URL=postgresql://aml_user:aml_password@localhost:5432/aml_rag_db

# LLM Provider — default: Groq free-tier (fast, no cost for MVP)
# To switch provider: change LLM_PROVIDER and LLM_MODEL, no code changes needed
LLM_PROVIDER=groq
LLM_MODEL=llama-3.3-70b-versatile
GROQ_API_KEY=your_key_here
# ANTHROPIC_API_KEY=your_key_here  # set if switching to llm_provider=anthropic
# OPENAI_API_KEY=your_key_here     # set if switching to llm_provider=openai

# Retrieval
RETRIEVAL_TOP_K=5
RETRIEVAL_SEMANTIC_WEIGHT=0.6
RETRIEVAL_LEXICAL_WEIGHT=0.4

# Logging
LOG_LEVEL=INFO
ENVIRONMENT=development
```

## Command Reference (Detailed)

### 1. Environment and Dependency Setup

```bash
# Create and activate virtual environment
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell
.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Create local config
cp .env.example .env
```

### 2. Database Setup Options

```bash
# Option A: Docker (recommended)
docker-compose up -d
docker-compose ps
```

```bash
# Option B: Local PostgreSQL (without Docker)
# 1) Create DB and user (example)
psql -U postgres -c "CREATE DATABASE aml_rag_db;"
psql -U postgres -c "CREATE USER aml_user WITH PASSWORD 'aml_password';"
psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE aml_rag_db TO aml_user;"

# 2) Enable required extensions
psql -U postgres -d aml_rag_db -c "CREATE EXTENSION IF NOT EXISTS vector;"
psql -U postgres -d aml_rag_db -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;"
```

### 3. Initialize and Verify Database

```bash
python main.py --init-db
python main.py --health-check
```

### 4. Ingest Documents

```bash
# Ingest one file
python main.py --ingest --file data/documents/policy.pdf

# Ingest a folder (if supported by your current main.py implementation)
python main.py --ingest data/documents
```

### 5. Run Investigation Workflow

```bash
# Primary runner via main entrypoint
python main.py --run-case --case-id CASE-2026-001

# Interactive HITL demo runner
python scripts/run_investigation.py --case-id CASE-2026-001
```

### 6. Retrieval and Diagnostics

```bash
# Hybrid retrieval diagnostic (embedding + lexical)
python scripts/test_retrieval.py "money laundering risk" 5

# Lexical-only retrieval diagnostic
python scripts/test_retrieval_simple.py "money laundering" 5
```

### 7. Automated Tests

```bash
# Run all tests
pytest

# Run end-to-end test script
python tests/test_end_to_end.py

# Coverage for src
pytest --cov=src
```

### 8. Utility Commands

```bash
# Show supported CLI options
python main.py --help

# Stop database if using Docker
docker-compose down
```

## Database Schema Highlights

### Core Tables
- **documents**: Source documents (policies, watchlists, cases)
- **document_chunks**: Chunked content with embeddings
- **aml_cases**: Investigation cases with status and metadata
- **recommendations**: Final recommendations with evidence links
- **audit_trail**: Complete decision lineage and actions
- **policy_clauses**: AML policy requirements for validation

### Audit Tables
- **agent_runs**: LLM model outputs and token usage
- **retrieval_results**: Retrieved chunks with scores
- **reviewer_decisions**: HITL gate approvals and edits
- **case_evidence_links**: Evidence-to-recommendation traceability

## Development

### Testing
```bash
pytest                          # Run all tests
python scripts/test_retrieval.py "money laundering risk"  # Run retrieval diagnostic script
pytest --cov=src               # Coverage report
```

### Code Quality
```bash
black src/                      # Format code
isort src/                      # Sort imports
flake8 src/                     # Lint check
```

## Deployment

### Local Development
```bash
docker-compose up -d            # Start PostgreSQL
python main.py --init-db       # Initialize schema
# Run your code
```

### Docker Production (TODO)
- Build application container
- Docker Compose stack with PostgreSQL, application, monitoring
- Health checks and restart policies

## Architecture Diagrams

See [docs/aml_agentic_rag_architecture.md](docs/aml_agentic_rag_architecture.md) for:
- End-to-end logical architecture
- Runtime investigation workflow
- Data model and lineage
- Component interaction (sequence)

## Contributing

1. Follow existing code structure and naming conventions
2. Add tests for new features
3. Document complex logic with comments
4. Keep commits atomic and descriptive

## License

Internal project - All rights reserved

## Support

For questions or issues:
1. Check existing documentation in `docs/`
2. Review architecture brief: `docs/aml_agentic_rag_architecture.md`
3. Check database schema: `db_schema/001_initial_schema.sql`
