-- =====================================================
-- AML AGENTIC RAG DATABASE SCHEMA
-- =====================================================

-- 1. DOCUMENTS AND CHUNKS TABLES
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(500) NOT NULL,
    source_type VARCHAR(50) NOT NULL,  -- 'policy', 'watchlist', 'case', 'sop'
    source_url VARCHAR(1000),
    document_hash VARCHAR(64) UNIQUE,  -- for deduplication
    chunk_count INT DEFAULT 0,
    ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}'::JSONB,
    CONSTRAINT doc_title_not_empty CHECK (title <> '')
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INT NOT NULL,
    chunk_text TEXT NOT NULL,
    chunk_hash VARCHAR(64),
    embedding vector(1536),  -- sentence-transformers embedding dimension
    embedding_model VARCHAR(100) DEFAULT 'sentence-transformers/all-MiniLM-L6-v2',
    metadata JSONB DEFAULT '{}'::JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chunk_order CHECK (chunk_index >= 0)
);

CREATE INDEX IF NOT EXISTS idx_document_chunks_doc_id ON document_chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_document_chunks_embedding ON document_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
CREATE INDEX IF NOT EXISTS idx_document_chunks_text_fts ON document_chunks USING gin(to_tsvector('english', chunk_text));

-- 2. CASES AND TRANSACTIONS
CREATE TABLE IF NOT EXISTS aml_cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_number VARCHAR(100) UNIQUE NOT NULL,
    alert_rule_id VARCHAR(100),
    status VARCHAR(50) DEFAULT 'open',  -- 'open', 'closed', 'escalated'
    risk_level VARCHAR(20),  -- 'low', 'medium', 'high', 'critical'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    closed_at TIMESTAMP,
    metadata JSONB DEFAULT '{}'::JSONB,
    CONSTRAINT case_status_valid CHECK (status IN ('open', 'closed', 'escalated'))
);

CREATE TABLE IF NOT EXISTS transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES aml_cases(id) ON DELETE CASCADE,
    transaction_id VARCHAR(100) NOT NULL,
    transaction_type VARCHAR(50),  -- 'wire', 'cash', 'check', 'crypto'
    amount NUMERIC(18, 2),
    currency VARCHAR(3),
    parties JSONB,  -- {'sender': {...}, 'receiver': {...}}
    timestamp TIMESTAMP,
    metadata JSONB DEFAULT '{}'::JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_transactions_case_id ON transactions(case_id);
CREATE INDEX IF NOT EXISTS idx_transactions_transaction_id ON transactions(transaction_id);

-- 3. POLICY AND COMPLIANCE
CREATE TABLE IF NOT EXISTS policy_clauses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    policy_id VARCHAR(100) NOT NULL,
    title VARCHAR(500) NOT NULL,
    section VARCHAR(100),
    requirement_text TEXT NOT NULL,
    applicability_rules JSONB,  -- rules for which cases apply
    source_document_id UUID REFERENCES documents(id) ON DELETE SET NULL,
    version VARCHAR(20),
    effective_date DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_policy_clauses_policy_id ON policy_clauses(policy_id);

-- 4. AGENT RUNS AND OUTPUTS
CREATE TABLE IF NOT EXISTS agent_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES aml_cases(id) ON DELETE CASCADE,
    agent_type VARCHAR(100) NOT NULL,  -- 'retrieval', 'risk_analysis', 'policy_validation', 'case_summary', 'coordinator'
    agent_version VARCHAR(20),
    model_name VARCHAR(100),
    model_version VARCHAR(20),
    prompt_version VARCHAR(20),
    input_text TEXT,
    output_text TEXT,
    confidence_score FLOAT CHECK (confidence_score >= 0 AND confidence_score <= 1),
    token_usage JSONB,  -- {'input_tokens': 100, 'output_tokens': 50}
    status VARCHAR(50) DEFAULT 'completed',  -- 'pending', 'running', 'completed', 'failed'
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_agent_runs_case_id ON agent_runs(case_id);
CREATE INDEX IF NOT EXISTS idx_agent_runs_agent_type ON agent_runs(agent_type);

-- 5. RETRIEVAL RESULTS AND EVIDENCE
CREATE TABLE IF NOT EXISTS retrieval_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_run_id UUID NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
    chunk_id UUID NOT NULL REFERENCES document_chunks(id) ON DELETE CASCADE,
    retrieval_type VARCHAR(50),  -- 'semantic', 'lexical', 'hybrid'
    similarity_score FLOAT,
    rank INT,
    is_approved BOOLEAN DEFAULT NULL,  -- NULL = not reviewed, TRUE = approved, FALSE = rejected
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_retrieval_results_agent_run_id ON retrieval_results(agent_run_id);
CREATE INDEX IF NOT EXISTS idx_retrieval_results_chunk_id ON retrieval_results(chunk_id);

-- 6. CASE EVIDENCE LINEAGE
CREATE TABLE IF NOT EXISTS case_evidence_links (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES aml_cases(id) ON DELETE CASCADE,
    evidence_chunk_id UUID NOT NULL REFERENCES document_chunks(id) ON DELETE CASCADE,
    policy_clause_id UUID REFERENCES policy_clauses(id) ON DELETE SET NULL,
    link_type VARCHAR(50),  -- 'red_flag', 'policy_reference', 'transaction_context'
    relevance_score FLOAT,
    added_by VARCHAR(100),  -- analyst_id or system
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_case_evidence_case_id ON case_evidence_links(case_id);

-- 7. REVIEWER DECISIONS (HITL)
CREATE TABLE IF NOT EXISTS reviewer_decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES aml_cases(id) ON DELETE CASCADE,
    gate_number INT NOT NULL CHECK (gate_number IN (1, 2)),  -- Gate 1: evidence, Gate 2: recommendation
    reviewer_id VARCHAR(100) NOT NULL,
    decision VARCHAR(50) NOT NULL,  -- 'approved', 'rejected', 'needs_revision'
    rationale TEXT,
    edits_made JSONB,  -- changes to evidence or recommendation
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_reviewer_decisions_case_id ON reviewer_decisions(case_id);

-- 8. RECOMMENDATIONS
CREATE TABLE IF NOT EXISTS recommendations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES aml_cases(id) ON DELETE CASCADE,
    recommendation_text TEXT NOT NULL,
    risk_signals JSONB,  -- array of detected signals
    confidence_score FLOAT CHECK (confidence_score >= 0 AND confidence_score <= 1),
    uncertainty_notes TEXT,  -- things the system is unsure about
    next_action VARCHAR(100),  -- 'approve', 'escalate', 'false_positive'
    supporting_evidence_ids UUID[] DEFAULT '{}',  -- references to chunks
    policy_references UUID[] DEFAULT '{}',  -- references to policy clauses
    approved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    finalized_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_recommendations_case_id ON recommendations(case_id);

-- 9. AUDIT TRAIL
CREATE TABLE IF NOT EXISTS audit_trail (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES aml_cases(id) ON DELETE CASCADE,
    action VARCHAR(100) NOT NULL,  -- 'case_created', 'retrieval_executed', 'analysis_generated', 'gate_1_approved', 'gate_2_signed_off', etc.
    actor_id VARCHAR(100),  -- analyst_id, system, etc.
    actor_role VARCHAR(50),  -- 'analyst', 'reviewer', 'system'
    details JSONB,
    trace_id VARCHAR(100),  -- for distributed tracing
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_audit_trail_case_id ON audit_trail(case_id);
CREATE INDEX IF NOT EXISTS idx_audit_trail_trace_id ON audit_trail(trace_id);

-- 10. SYSTEM METRICS AND MONITORING
CREATE TABLE IF NOT EXISTS system_metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    metric_name VARCHAR(100) NOT NULL,
    metric_value FLOAT,
    metric_unit VARCHAR(50),
    case_id UUID REFERENCES aml_cases(id) ON DELETE SET NULL,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_system_metrics_case_id ON system_metrics(case_id);
CREATE INDEX IF NOT EXISTS idx_system_metrics_name_timestamp ON system_metrics(metric_name, recorded_at);
