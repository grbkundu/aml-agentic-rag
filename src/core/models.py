"""
SQLAlchemy Models for AML Agentic RAG
"""
from sqlalchemy import Column, String, Integer, Float, Text, DateTime, JSON, Boolean, ForeignKey, LargeBinary, CheckConstraint, Index, Enum as SQLEnum, ARRAY
from pgvector.sqlalchemy import Vector
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB, TSVECTOR
from datetime import datetime
import uuid as uuid_lib
from typing import Optional, List

Base = declarative_base()


class Document(Base):
    __tablename__ = "documents"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    title = Column(String(500), nullable=False)
    source_type = Column(String(50), nullable=False)  # 'policy', 'watchlist', 'case', 'sop'
    source_url = Column(String(1000))
    file_path = Column(String(1000))
    file_size_bytes = Column(Integer)
    document_hash = Column(String(64), unique=True)
    chunk_count = Column(Integer, default=0)
    ingested_at = Column(DateTime, default=datetime.utcnow)
    last_updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    extra_metadata = Column("metadata", JSONB, default={})
    
    # Relationships
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    chunk_text = Column(Text, nullable=False)
    chunk_hash = Column(String(64))
    embedding = Column(Vector(384))  # 384-dimensional vector from sentence-transformers
    embedding_model = Column(String(100), default="sentence-transformers/all-MiniLM-L6-v2")
    embedded_at = Column(DateTime, nullable=True)
    extra_metadata = Column("metadata", JSONB, default={})
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    document = relationship("Document", back_populates="chunks")


class AMLCase(Base):
    __tablename__ = "aml_cases"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    case_number = Column(String(100), unique=True, nullable=False)
    alert_rule_id = Column(String(100))
    status = Column(String(50), default="open")  # 'open', 'closed', 'escalated'
    risk_level = Column(String(20))  # 'low', 'medium', 'high', 'critical'
    created_at = Column(DateTime, default=datetime.utcnow)
    closed_at = Column(DateTime, nullable=True)
    extra_metadata = Column("metadata", JSONB, default={})
    
    # Relationships
    transactions = relationship("Transaction", back_populates="case", cascade="all, delete-orphan")
    agent_runs = relationship("AgentRun", back_populates="case", cascade="all, delete-orphan")
    evidence_links = relationship("CaseEvidenceLink", back_populates="case", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="case", cascade="all, delete-orphan")
    audit_entries = relationship("AuditTrail", back_populates="case", cascade="all, delete-orphan")


class Transaction(Base):
    __tablename__ = "transactions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("aml_cases.id", ondelete="CASCADE"), nullable=False)
    transaction_id = Column(String(100), nullable=False)
    transaction_type = Column(String(50))  # 'wire', 'cash', 'check', 'crypto'
    amount = Column(Float)
    currency = Column(String(3))
    parties = Column(JSONB)  # {'sender': {...}, 'receiver': {...}}
    timestamp = Column(DateTime)
    extra_metadata = Column("metadata", JSONB, default={})
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    case = relationship("AMLCase", back_populates="transactions")


class PolicyClause(Base):
    __tablename__ = "policy_clauses"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    policy_id = Column(String(100), nullable=False)
    title = Column(String(500), nullable=False)
    section = Column(String(100))
    requirement_text = Column(Text, nullable=False)
    applicability_rules = Column(JSONB)
    source_document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL"))
    version = Column(String(20))
    effective_date = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("aml_cases.id", ondelete="CASCADE"), nullable=True)
    agent_type = Column(String(100), nullable=False)  # 'retrieval', 'risk_analysis', 'policy_validation', etc.
    agent_version = Column(String(20))
    model_name = Column(String(100))
    model_version = Column(String(20))
    prompt_version = Column(String(20))
    input_text = Column(Text)
    output_text = Column(Text)
    confidence_score = Column(Float)
    token_usage = Column(JSONB)  # {'input_tokens': 100, 'output_tokens': 50}
    status = Column(String(50), default="completed")  # 'pending', 'running', 'completed', 'failed'
    error_message = Column(Text)
    executed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    case = relationship("AMLCase", back_populates="agent_runs")


class RetrievalResult(Base):
    __tablename__ = "retrieval_results"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    agent_run_id = Column(UUID(as_uuid=True), ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False)
    chunk_id = Column(UUID(as_uuid=True), ForeignKey("document_chunks.id", ondelete="CASCADE"), nullable=False)
    retrieval_type = Column(String(50))  # 'semantic', 'lexical', 'hybrid'
    similarity_score = Column(Float)
    retrieval_rank = Column(Integer)
    rank = Column(Integer)
    is_approved = Column(Boolean, nullable=True)  # NULL = not reviewed, TRUE = approved, FALSE = rejected
    retrieved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class CaseEvidenceLink(Base):
    __tablename__ = "case_evidence_links"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("aml_cases.id", ondelete="CASCADE"), nullable=False)
    evidence_chunk_id = Column(UUID(as_uuid=True), ForeignKey("document_chunks.id", ondelete="CASCADE"), nullable=False)
    policy_clause_id = Column(UUID(as_uuid=True), ForeignKey("policy_clauses.id", ondelete="SET NULL"))
    link_type = Column(String(50))  # 'red_flag', 'policy_reference', 'transaction_context'
    relevance_score = Column(Float)
    added_by = Column(String(100))  # analyst_id or 'system'
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    case = relationship("AMLCase", back_populates="evidence_links")


class ReviewerDecision(Base):
    __tablename__ = "reviewer_decisions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("aml_cases.id", ondelete="CASCADE"), nullable=False)
    gate_number = Column(Integer, nullable=False)  # Gate 1 or 2
    reviewer_id = Column(String(100), nullable=False)
    reviewer_role = Column(String(50))
    decision = Column(String(50), nullable=False)  # 'approved', 'rejected', 'needs_revision'
    rationale = Column(Text)
    edits_made = Column(JSONB)
    decided_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Recommendation(Base):
    __tablename__ = "recommendations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("aml_cases.id", ondelete="CASCADE"), nullable=False)
    recommendation_text = Column(Text, nullable=False)
    risk_signals = Column(JSONB)  # Array of detected signals
    confidence_score = Column(Float)
    uncertainty_notes = Column(Text)
    next_action = Column(String(100))  # 'approve', 'escalate', 'false_positive'
    supporting_evidence_ids = Column(ARRAY(String), default=[])
    policy_references = Column(ARRAY(String), default=[])
    approved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    finalized_at = Column(DateTime, nullable=True)
    
    # Relationships
    case = relationship("AMLCase", back_populates="recommendations")


class AuditTrail(Base):
    __tablename__ = "audit_trail"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("aml_cases.id", ondelete="CASCADE"), nullable=True)
    action = Column(String(100), nullable=False)
    actor_id = Column(String(100))
    actor_role = Column(String(50))  # 'analyst', 'reviewer', 'system'
    details = Column(Text)
    trace_id = Column(String(100))
    timestamp = Column(DateTime, default=datetime.utcnow)
    extra_metadata = Column("metadata", JSONB, default={})
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    case = relationship("AMLCase", back_populates="audit_entries")
