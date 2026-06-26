# BFSI AML Agentic RAG
## Business Problem and Solution Architecture Brief

## Executive Summary

Banks receive large volumes of AML alerts, but investigators spend significant time manually collecting evidence from disconnected systems and documents. This creates slow investigations, inconsistent decisions, and high audit effort. The proposed solution is a governed Agentic RAG system as the unified retrieval backbone, enabling faster, more consistent, and fully traceable AML investigations with mandatory human approvals at key decision gates.

---

## 1. Business Problem

### Problem Statement
AML investigation teams face capacity and consistency challenges due to fragmented evidence and manual processes.

### Problem Details
1. Evidence is fragmented across transaction records, sanctions/watchlists, policy documents, and historical case notes.
2. Analysts spend too much time searching and validating context instead of making decisions.
3. Similar cases can produce different outcomes due to investigator-to-investigator variability.
4. Regulatory and audit teams require clear traceability from recommendation to source evidence and policy clauses.
5. Existing tooling often supports search or summarization, but not governed decision workflows with human approvals.

### Why This Matters Now
1. Alert volumes are increasing while investigation teams remain capacity constrained.
2. Regulatory expectations for explainability and control are rising (OFAC, FinCEN, local AML frameworks).
3. Generative AI can help only if embedded inside auditable workflows, not as standalone chat.

### Financial Impact
- Current cost per case: highly variable due to manual research and rework.
- Target: 40-50% reduction in cycle time translates to headcount redeployment and faster risk containment.

---

## 2. Business Goals and Success Metrics

### Primary Goals
1. Reduce AML case turnaround time by 40-50 percent in pilot scope.
2. Increase analyst throughput without lowering investigation quality.
3. Improve consistency of recommendations across L1 and L2 investigators.
4. Achieve 100% recommendation-to-evidence traceability for audit.
5. Reduce rework and unnecessary escalations from weakly supported case narratives.
6. Create repeatable, reusable architecture pattern for other compliance workflows (fraud, underwriting, QA).

### Measurable Success Criteria
1. **Cycle time per case**: baseline vs post-implementation (target: 40-50% reduction).
2. **Analyst productivity**: alerts handled per analyst per day (target: 25-35% increase).
3. **Quality consistency**: variance in recommendations for comparable cases (target: reduce by 50%).
4. **Citation completeness**: percentage of conclusions with valid evidence and policy references (target: 100%).
5. **Reviewer intervention rate**: percentage of cases requiring major correction before sign-off (target: <5%).
6. **Evidence-backed recommendations**: zero unsupported or hallucinated claims (target: 100% compliance).

---

## 3. Target Users and Use Cases

### Target Personas (Pilot Scope)
1. **L1 AML Analyst**: Triage alerts, gather initial evidence, review Gate 1.
2. **L2 Investigator**: Deeper risk assessment, draft recommendations, handle Gate 2 approvals.
3. **Compliance Reviewer**: Sign-off on recommendations, policy alignment checks.

### Future Personas (Phase 2+)
- **Team Lead/Manager**: Queue prioritization and case routing (Phase 3).
- **Audit/Governance**: Post-hoc case review and regulatory interactions (Phase 3).

---

## Use Case 1: Suspicious Transaction Investigation Copilot

### Actor
L1 or L2 AML Analyst

### Problem
**Current Workflow Inefficiencies:**
1. **Evidence Fragmentation**: Transaction metadata lives in core banking; watchlist hits are in OFAC/sanctions screening; customer KYC is in CIF; policy guidance is buried in PDFs and compliance wikis. Analysts manually search 4+ disconnected systems per case.
2. **Manual Context Gathering** (avg. 45-60 min per case): 
   - Search transaction history for unusual patterns (amounts, frequency, geography)
   - Manually query watchlist systems for match context
   - Review customer profile for inconsistencies
   - Find and read relevant policy documents for guidance
   - Search historical case notes for similar patterns
3. **Inconsistent Decisions**: Two analysts investigating similar transactions may reach different conclusions because evidence quality and interpretation varies based on which sources they happened to check.
4. **Weak Documentation**: Recommendations often lack cited evidence links, making them difficult to defend to compliance reviewers and auditors. Rework rate: ~20-25% of cases sent back for additional documentation.
5. **Analyst Cognitive Load**: Analysts spend 70% of time on evidence collection, only 30% on actual risk assessment and decision-making.

### Solution
**System-Assisted Rapid Investigation:**
1. **Unified Evidence Retrieval** (< 10 seconds): 
   - Analyst provides: `alert_id`, `case_id`, or transaction details
   - System automatically retrieves: top-k most relevant policy excerpts, prior case summaries, transaction patterns, watchlist context
   - Hybrid search combines semantic similarity (pgvector) + keyword matching (PostgreSQL FTS) for comprehensive coverage
   
2. **Structured Evidence Package**:
   - System organizes retrieved evidence into: **Transaction Context** → **Policy Alignment** → **Risk Signals** → **Prior Cases**
   - All evidence includes source document, section reference, and relevance score
   - Evidence presented in analyst-ready summary (not raw search results)

3. **Guided Investigation Workflow**:
   - **Gate 1 (Analyst Review)**: Analyst reviews system-provided evidence package, approves/rejects/requests re-retrieval with refined context
   - **Automated Risk Analysis**: System computes risk indicators from evidence (structuring patterns, sanctioned jurisdiction, PEP match, etc.)
   - **Gate 2 (Compliance Sign-off)**: Reviewer validates recommendation against policy and evidence trail before final approval

4. **Built-in Traceability**:
   - Every recommendation includes: evidence chunk IDs, relevance scores, policy references, analyst/reviewer edits, decision rationale
   - Full audit trail enables rapid regulatory response ("Show me all structuring cases from Q2 with supporting evidence")

### Outcome
- **Cycle Time**: Reduce investigation time from 45-60 min to ~15-20 min per case (67-75% reduction)
- **Analyst Productivity**: Increase from ~8-10 cases/day to ~20-25 cases/day (2-3x throughput)
- **Consistency**: 90%+ of comparable cases reach same decision (vs. current high variance)
- **Rework Reduction**: Drop from 20-25% rework to <5% by forcing citation discipline
- **Audit Readiness**: 100% recommendation-to-evidence traceability; zero unsupported claims

---

## 3.1 Future Use Cases (Phase 2+)
The following use cases are identified for future implementation but are **out of scope for the pilot**:
- **Policy Compliance Validation** (Phase 2): Cross-check recommendations against structured policy clauses
- **SAR Narrative Drafting** (Phase 2): Generate regulatory submission-ready narratives with full citation trail
- **Alert Queue Prioritization** (Phase 3): Risk-based case ranking and team capacity planning
- **Post-Hoc Audit Review** (Phase 3): Advanced governance and model-risk analytics

---

## 4. Solution Architecture Overview

### Architecture Philosophy
- **Evidence-first**: no unsupported claims or hallucinated conclusions.
- **Human authority**: humans retain decision control at critical gates.
- **Modular design**: clear interfaces allow component replacement and scaling.
- **Full lineage**: every recommendation traces back to source evidence and policy.
- **Provider-agnostic**: LLM choice is abstracted to enable model flexibility.

### Core Architecture Components
1. **Data Ingestion and Normalization Layer**: Parse, chunk, and enrich documents and metadata.
2. **Embedding and Chunking Pipeline**: Generate vector embeddings and maintain chunk metadata.
3. **PostgreSQL RAG Store with pgvector**: Unified retrieval platform for vector similarity and full-text search.
4. **Hybrid Retrieval Service**: Rank fusion, deduplication, and scoring for combined semantic/lexical results.
5. **Agentic Orchestration Layer**: Coordinator and specialist agents for decision support.
6. **Human-in-the-Loop (HITL) Approval Gates**: Mandatory checkpoints for evidence and recommendation approval.
7. **Output and Audit Lineage Service**: Case summaries, citations, and full decision trace.
8. **Observability and Security Controls**: Logging, tracing, PII redaction, and compliance alignment.

### Why PostgreSQL + pgvector?
1. **Unified platform**: vector search + full-text search in one system.
2. **SQL-native governance**: familiar operational model and security boundary control.
3. **Cost-effective**: significantly cheaper than dedicated vector DBs at pilot scale.
4. **Portable**: runs locally, on VMs, or managed cloud Postgres (AWS RDS, Azure, Google Cloud SQL).
5. **Audit-friendly**: strong support for role-based access and audit logging.
6. **Migration path**: modular retrieval layer allows migration to specialized vector DB if needed at enterprise scale.

---

## 4.5 Technical Specification

### Technology Stack

| Layer | Component | Technology | Notes |
|---|---|---|---|
| Runtime | Python interpreter | Python 3.12 | All pipeline code |
| Orchestration | Agentic workflow engine | LangGraph 0.0.49 | interrupt() for real HITL pause/resume; MemorySaver checkpointer for state persistence |
| LLM Abstraction | Model interface | LangChain 0.1.x | Provider-agnostic agent interface; supports Groq, Anthropic, or OpenAI |
| LLM Provider | MVP runtime mode | Groq (free-tier first), provider-configurable | `scripts/run_investigation.py` loads `.env` and uses live LLM calls; switch provider/model via config |
| Vector Database | Unified retrieval store | PostgreSQL 15+ with pgvector | VECTOR(384) column; cosine distance operator (<=>); IVFFlat index |
| Relational DB Driver | ORM + connection | SQLAlchemy 2.0 + psycopg2-binary | Async-ready; echo=False in production |
| Embedding Model | Sentence encoder | sentence-transformers/all-MiniLM-L6-v2 | 384-dimensional dense vectors; runs locally on CPU; ~23ms per batch |
| Embedding Framework | Model loading | sentence-transformers 2.2.x | HuggingFace model hub; cached after first load |
| PDF Extraction | Document parsing | pypdf 4.x | Streaming page iteration; avoids OOM on large PDFs |
| Text Chunking | Chunk splitting | LangChain RecursiveCharacterTextSplitter | 512-token chunks; 50-token overlap |
| Deduplication | Content hashing | hashlib SHA-256 | Per-document hash stored in documents.document_hash UNIQUE |
| Configuration | Settings management | Pydantic BaseSettings v2 | Loaded from .env; typed config for DB URL, weights, top_k |
| Containerisation | Local dev DB | Docker Compose (postgres:15 + pgvector) | Single command startup |
| Dependency management | Package pinning | pip + requirements.txt | numpy 1.26.4 / scipy 1.13.1 pinned for sentence-transformers compat |

### Runtime Modes

1. **MVP default (live LLM)**: `scripts/run_investigation.py` reads `.env`, initialises a provider-backed LLM, and executes live calls for risk analysis, policy validation, and case summary.
2. **Cost-optimized mode**: MVP starts with Groq free-tier models for faster validation and low pilot cost.
3. **Stronger model switch**: model/provider can be upgraded by changing `llm_provider` and `llm_model` (for example to stronger Groq/Anthropic/OpenAI models) without changing workflow topology.
4. **Resilient fallback**: if an LLM call fails, nodes use deterministic fallback logic and keep the workflow auditable instead of crashing mid-investigation.
5. **Why LangGraph still matters**: it enforces node sequencing, conditional branches, `interrupt()` pause/resume, thread-isolated state, and checkpointing so LLM steps remain governed and traceable.

### Key Configuration Parameters (src/core/config.py)

| Parameter | Default | Purpose |
|---|---|---|
| `retrieval_top_k` | 5 | Number of chunks returned per search |
| `retrieval_semantic_weight` | 0.6 | pgvector cosine similarity contribution |
| `retrieval_lexical_weight` | 0.4 | PostgreSQL FTS ts_rank contribution |
| `retrieval_confidence_threshold` | 0.5 | Minimum combined score to include a result |
| `embedding_model` | all-MiniLM-L6-v2 | Model name for embedding generation |
| `llm_provider` | groq | Active provider (`groq`/`anthropic`/`openai`) |
| `llm_model` | llama-3.3-70b-versatile | Active model name; can be upgraded to stronger models without code changes |
| `chunk_size` | 512 | Tokens per chunk at ingestion |
| `chunk_overlap` | 50 | Overlapping tokens between adjacent chunks |

---

## 5. System Architecture Diagrams

## Part A: HLD (Presentation Focus)

Use this part during live presentation with Chief Architect and stakeholder audience.
Focus on architecture intent, control points, and end-to-end flow at component level.

## Diagram 5.1: End-to-End Logical Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        DATA SOURCES                              │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐             │
│  │ Transactions │ │ Watchlists & │ │   Customer   │             │
│  │   & Events   │ │   Sanctions  │ │  KYC/Profile │             │
│  └──────────────┘ └──────────────┘ └──────────────┘             │
│  ┌──────────────┐ ┌──────────────┐                               │
│  │ AML Policies │ │ Historical   │                               │
│  │ & SOP Docs   │ │ Case Outcomes│                               │
│  └──────────────┘ └──────────────┘                               │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│          INGESTION & PROCESSING PIPELINE                         │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ Parse | Normalize | Chunk | Enrich Metadata             │   │
│  │ Generate Embeddings (Vector) | Full-Text Index          │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│              POSTGRESQL RAG PLATFORM                             │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐             │
│  │ Documents &  │ │ pgvector     │ │ Full-Text    │             │
│  │ Chunks Table │ │ Embeddings   │ │ Search Index │             │
│  └──────────────┘ └──────────────┘ └──────────────┘             │
│  ┌──────────────┐ ┌──────────────┐                               │
│  │ Case &       │ │ Policy &     │                               │
│  │ Evidence     │ │ Lineage      │                               │
│  │ Linkage      │ │ Tables       │                               │
│  └──────────────┘ └──────────────┘                               │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│           HYBRID RETRIEVAL SERVICE                               │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ Semantic Search (pgvector) + Lexical Search (FTS)       │   │
│  │ Rank Fusion | Deduplication | Scoring & Explanation     │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│         AGENTIC ORCHESTRATION LAYER                              │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐             │
│  │ Coordinator  │ │ Retrieval    │ │ Risk Analysis│             │
│  │ Agent        │ │ Agent        │ │ Agent        │             │
│  └──────────────┘ └──────────────┘ └──────────────┘             │
│  ┌──────────────┐ ┌──────────────┐                               │
│  │ Policy       │ │ Case Summary │                               │
│  │ Validation   │ │ Agent        │                               │
│  │ Agent        │ │              │                               │
│  └──────────────┘ └──────────────┘                               │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│         HUMAN-IN-THE-LOOP (HITL) GATES                           │
│  ┌──────────────────┐         ┌──────────────────┐               │
│  │ Gate 1:          │         │ Gate 2:          │               │
│  │ Evidence Review  │────────▶│ Recommendation   │               │
│  │ & Approval       │         │ Sign-off         │               │
│  └──────────────────┘         └──────────────────┘               │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│            OUTPUT & AUDIT SERVICE                                │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐             │
│  │ Final        │ │ Policy       │ │ Citation &   │             │
│  │ Recommendation│ │ References  │ │ Evidence     │             │
│  └──────────────┘ └──────────────┘ └──────────────┘             │
│  ┌──────────────┐ ┌──────────────┐                               │
│  │ Full Lineage │ │ Audit & Trace│                               │
│  │ & Decision   │ │ Logs         │                               │
│  │ Trail        │ │              │                               │
│  └──────────────┘ └──────────────┘                               │
└─────────────────────────────────────────────────────────────────┘
```

---

## Diagram 5.2: Architecture Overview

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

---

## Diagram 5.3: Agentic Component Flow (Execution Path)

> This diagram reflects the actual LangGraph implementation. Agents run sequentially before Gate 1 (not as a fan-out after it). HITL gates use LangGraph `interrupt()` + `MemorySaver` — the graph truly suspends and resumes on human decision, not auto-approval.

```mermaid
flowchart TD
  A["Analyst or API case input"]
  B["initialize<br/>set case_id"]
  C["retrieve_documents<br/>hybrid search semantic + lexical"]
  D["risk_analysis<br/>score risk signals"]
  F["policy_validation<br/>check compliance"]
  G["aggregate_risk<br/>compute risk level"]
  H{"HITL Gate 1<br/>analyst evidence review<br/>LangGraph interrupt"}
  I["case_summary<br/>draft recommendation"]
  J{"HITL Gate 2<br/>compliance sign-off<br/>LangGraph interrupt"}
  K["finalize<br/>mark case complete"]
  ERR["error_handler"]
  DB[("PostgreSQL<br/>SELECT document_chunks")]
  AUD[("reviewer_decisions and audit_trail written")]
  END1(["END"])
  M(["Investigation complete"])

  A --> B --> C
  C --> DB --> C
  C --> D --> F --> G --> H

  H -->|approve| I
  H -->|needs_changes max_5| C
  H -->|limit_reached| ERR
  H -->|reject| ERR
  H -->|escalate| ERR

  I --> J
  J -->|approve| K
  J -->|needs_changes| I
  J -->|reject| ERR

  ERR --> END1
  K --> AUD
  K --> M
```

**How to present this diagram**:
1. **Sequential pipeline before Gate 1**: retrieval, risk analysis, policy validation, and risk aggregation all complete before the first human sees anything — giving the analyst a fully-assembled evidence package.
2. **Real HITL pause**: `interrupt()` serialises graph state to `MemorySaver`. The process literally suspends. Resumption requires `Command(resume=decision_dict)` with reviewer credentials.
3. **Closed-loop correction with guardrail**: Gate 1 `needs_changes` loops back to `retrieve_documents` with an analyst-supplied query refinement, capped at 5 retrieval attempts before auto-escalation. Gate 2 `needs_changes` loops back to `case_summary` with reviewer feedback.
4. **Audit on every gate decision**: `reviewer_decisions` and `audit_trail` rows are inserted in PostgreSQL at each gate regardless of outcome.
5. **Thread-isolated state**: each `case_id` is a separate `thread_id` in the checkpointer — concurrent cases never share state.

---

## 6. Governance, Security, and Compliance Posture

### Built-in Controls
1. **PII-aware logging**: automatic redaction of sensitive fields (SSN, account numbers, names).
2. **Role-aware access**: analyst vs reviewer boundaries enforced at query and output levels.
3. **Prompt and model version traceability**: every case records which LLM model and prompt version was used.
4. **Citation-required policy**: every recommendation output is validated to have supporting evidence before presentation.
5. **Low-confidence fallback**: if retrieval score or agent confidence is below threshold, system flags for manual review or escalation.
6. **Retained lineage**: full decision trail (prompts, retrieval, edits, approvals) persisted for audit and regulatory review.

### Audit Readiness
- Complete case history with timestamps and actor IDs.
- Retrievable evidence links for each recommendation.
- Reviewer edits and rationale captured.
- Compliance-aligned output formats (SAR narrative with citations).

---

## 7. Implementation Scope and Boundaries

### In Scope for Pilot
1. AML investigation workflow support and case recommendation.
2. PostgreSQL + pgvector RAG retrieval and hybrid search.
3. Agentic orchestration with role-based decision making.
4. HITL approval gates and reviewer override capture.
5. Audit-ready output and full lineage tracking.
6. Local Docker PostgreSQL deployment for development and pilot.

### Out of Scope for First Pilot
1. Full enterprise IAM and role-based access control (role assumptions documented for presales mapping).
2. Multi-region or high-availability production topology.
3. Direct integration to all enterprise core banking and sanctions screening systems (adapters planned, not built in phase 1).
4. Real-time streaming or event-driven alerting (batch or API polling mode only for pilot).

---

## 8. Decision Ask and Next Steps

### Ask
Approve this architecture for an 8-week pilot implementation to validate measurable business outcomes, governance readiness, and presales/RFP-grade technical positioning.

### Immediate Next Steps
1. Confirm pilot data sources, sample case volumes, and compliance constraints.
2. Finalize target NFR thresholds (latency, retrieval quality, reliability) based on risk appetite.
3. Identify pilot user personas and schedule walkthrough sessions.
4. Launch foundation sprint: database schema, ingestion pipeline, and retrieval layer.

---

## 8.1 MVP Timeline: 8-Week Breakdown

### Why 8 Weeks?
The 8-week pilot timeline is designed to validate the **core investigation workflow** (Use Case 1) end-to-end with real data and real analysts, while deferring scope creep to Phase 2-3. This timeline assumes a focused 2-3 person engineering team plus compliance stakeholder availability.

### Week-by-Week Breakdown

| Phase | Week(s) | Deliverables | Effort | Rationale |
|-------|---------|--------------|--------|-----------|
| **Foundation** | 1-2 | PostgreSQL schema + Docker Compose setup; document ingestion pipeline (PDF → chunks → embeddings); initial embedding model validation | 30% | Establish data layer first. Embedding generation is compute-intensive; validate performance early. Must be complete before retrieval testing. |
| **Retrieval & Search** | 2-3 | Hybrid search implementation (pgvector + FTS); retrieval scoring and rank fusion; quality benchmarks on labeled test set | 20% | Core value proposition. Retrieval quality gates everything downstream. Build benchmarks in week 2-3 to measure improvements. |
| **Agents & Orchestration** | 3-4 | LangGraph workflow with 4 agents (retrieval, risk, policy, summary); state management; sequential execution with governed checkpoints | 20% | Orchestration is mechanical once retrieval works. No external integrations yet (keep simple for pilot). |
| **HITL Gates & Persistence** | 4-5 | Gate 1 & Gate 2 implementation (interrupt/resume); reviewer_decisions + audit_trail persistence; case lifecycle management | 15% | HITL is the governance requirement. MemorySaver + PostgreSQL checkpointing proven low-risk. |
| **Integration & Testing** | 5-6 | Connect real pilot data (transactions, policies, case history); end-to-end case walkthrough; HITL simulation with pilot analysts | 10% | Pilot data integration will reveal schema gaps. Analyst feedback loop critical. |
| **Buffer & Refinement** | 6-8 | Performance tuning (embedding batching, query optimization); retrieval quality iteration (re-ranking, parameter tuning); documentation + runbook for handoff | 5% | Final 2-3 weeks absorb delays, analyst feedback loops, and final polish. Retrieval tuning often needs iteration. |

### What This Timeline Delivers (MVP Scope)
✅ **Investigation workflow end-to-end**: alert → evidence retrieval → analyst gate → risk analysis → compliance gate → case closed  
✅ **Hybrid retrieval working**: policy docs + transaction history + prior cases retrievable in <10 seconds  
✅ **HITL gates proven**: analysts can pause/resume, provide feedback, audit trail captures all decisions  
✅ **Lineage traceability**: every recommendation linked to source evidence and policy  
✅ **Pilot user feedback**: real analyst workflow data to inform Phase 2 prioritization  

### What This Timeline Does NOT Include (Phase 2-3)
❌ Policy_clauses structured extraction from documents (deferred to Phase 2)  
❌ SAR narrative template and formatting (deferred to Phase 2)  
❌ Queue prioritization and case routing logic (deferred to Phase 3)  
❌ Multi-agent coordinator loop with LLM-driven orchestration (deferred to Phase 3+)  
❌ Enterprise IAM integration (documented assumptions; real integration Phase 3+)  

### Risk Mitigation in 8-Week Timeline
- **Week 1-2 data quality risk**: Run manual audit of first 100 document chunks to catch metadata/parsing issues early
- **Week 2-3 retrieval quality**: Establish labeled test set with 50-100 "known good" queries; measure precision/recall weekly
- **Week 4-5 analyst adoption**: Schedule weekly walkthrough sessions; gather feedback on evidence presentation and gate UX
- **Week 6-8 integration delays**: Allocate 20-30% buffer for pilot data connectivity and schema adjustments

---

## 9. Risk Register and Mitigations

### Risk 1: Data Quality and Metadata Inconsistency
**Mitigation**: Implement schema validation gates at ingestion; audit first 100 chunks manually; establish data quality SLOs.

### Risk 2: Retrieval Drift as Evidence Corpus Grows
**Mitigation**: Build retrieval quality benchmarks in weeks 2-3; run quarterly re-ranking evaluations; maintain labeled test set.

### Risk 3: Model-Generated Language Not Traceable to Evidence
**Mitigation**: Citation enforcement at output generation; low-confidence fallback; mandatory HITL approvals.

### Risk 4: Integration Complexity with Enterprise Systems
**Mitigation**: Start with CSV/file-based data ingestion for pilot; design adapter interfaces for future system integration; document integration assumptions clearly.

### Risk 5: Slow Initial Analyst Adoption
**Mitigation**: Early user engagement in week 1-2; iterative feedback loops; clear runbook and training materials; pilot with motivated team first.

---

---

## 10. Low-Level Design (LLD) Reference

Use this section after the HLD walkthrough for engineering and compliance deep-dive.

## Diagram 10.1: Runtime Investigation Workflow

```
1. Alert Ingestion
  └─→ Case context: transaction ID, parties, amount, rules triggered

2. Retrieval Agent
  └─→ Execute hybrid search: fetch watchlist hits, policy clauses, prior cases
  └─→ Return: top-k evidence chunks with scores and explanations

3. [HITL Gate 1] Analyst Evidence Review
  └─→ Approve retrieved evidence or request re-retrieval
  └─→ Add manual context if needed
  └─→ Decision: proceed or escalate

4. Risk Analysis Agent
  └─→ Analyze evidence for red flags and suspicious patterns
  └─→ Compose findings with confidence scores

5. Policy Validation Agent
  └─→ Cross-check findings against applicable policies
  └─→ Flag unsupported reasoning or policy misalignments

6. Case Summary Agent
  └─→ Draft recommendation with:
     - Risk signals and findings
     - Supporting evidence citations
     - Policy references
     - Confidence and uncertainty markers
     - Recommended next action (approve, escalate, false positive)

7. [HITL Gate 2] Compliance Reviewer
  └─→ Review recommendation and linked evidence
  └─→ Sign-off or request changes
  └─→ Decision: accept and close, or return to analyst

8. Audit & Lineage Service
  └─→ Persist complete decision lineage:
     - Prompt and case context
     - Retrieved evidence and retrieval scores
     - Agent outputs and reasoning
     - Reviewer edits and rationale
     - Final decision and timestamp
  └─→ Output: SAR-ready narrative, audit record

9. Close Case
  └─→ Generate final package with full citation trail
```

---

## Diagram 10.1b: Table-Level Operations per Flow

This diagram answers: **which database table gets data, and when.**

---

### Flow A: Document Ingestion (`main.py --ingest --file <PDF>`)

```
Step                          DB Operation          Table               Row Detail
─────────────────────────────────────────────────────────────────────────────────────
1. Load PDF file              (none)                —                   File read into memory

2. Extract text from pages    (none)                —                   371,404 chars (streaming)

3. Calculate SHA-256 hash     SELECT                documents           WHERE document_hash = <hash>
   Check for duplicate        ↳ If row found:       —                   SKIP — already ingested
                              ↳ If not found:       —                   Continue to step 4

4. Chunk text (512t / 50ov)   (none)                —                   117 chunks created in memory

5. Generate embeddings        (none)                —                   embed_batch() → (117, 384) array
   via sentence-transformers                                             Runs on CPU, ~5 seconds

6. Save document record       INSERT                documents           1 row:
                                                                        title, file_path, file_size_bytes,
                                                                        document_hash (UNIQUE),
                                                                        chunk_count=117, ingested_at

7. Save all chunks            INSERT (bulk)         document_chunks     117 rows per document:
                                                                        chunk_text, chunk_index,
                                                                        embedding VECTOR(384),
                                                                        embedding_model, embedded_at

─────────────────────────────────────────────────────────────────────────────────────
RESULT: 1 row in documents + 117 rows in document_chunks (embeddings populated)
Re-run same PDF: step 3 finds duplicate → SKIP, 0 rows inserted
```

---

### Flow B: Retrieval Only

Two diagnostic scripts are provided. Use the table below to pick the right one:

| | `scripts/test_retrieval.py` | `scripts/test_retrieval_simple.py` |
|---|---|---|
| **Search type** | Hybrid (semantic + lexical combined) | Lexical only (PostgreSQL FTS) |
| **Requires ML model** | Yes — loads `all-MiniLM-L6-v2` (~500 MB, ~5-10 sec startup) | No — pure SQL, starts in ~1 sec |
| **Result scores** | `semantic_score` + `lexical_score` + `combined_score` | `ts_rank` only |
| **When to use** | Validate production retrieval quality and embedding pipeline | Quick sanity check — confirm DB and FTS are working without ML stack |

**Command:**
```powershell
# Hybrid retrieval (production-accurate)
.venv\Scripts\python.exe scripts\test_retrieval.py "money laundering risk" 5

# Lexical-only retrieval (fast, no embeddings needed)
.venv\Scripts\python.exe scripts\test_retrieval_simple.py "money laundering" 5
```

#### Flow B1: Hybrid Retrieval (`scripts/test_retrieval.py`)

```
Step                          DB Operation          Table               Row Detail
─────────────────────────────────────────────────────────────────────────────────────
1. Check documents exist      SELECT                documents           All rows — confirm corpus loaded

2. Generate query embedding   (none)                —                   embed_text(query) → (384,) vector
   via sentence-transformers                                            In memory only

3. Semantic search            SELECT                document_chunks     ORDER BY embedding <=> :query_vec
   (pgvector cosine)          (read-only)                               LIMIT top_k
                                                                        Returns: chunk_text, similarity

4. Lexical search             SELECT                document_chunks     WHERE tsvector @@ tsquery
   (PostgreSQL FTS)           (read-only)                               ORDER BY ts_rank DESC
                                                                        Returns: chunk_text, rank

5. Rank fusion + merge        (none)                —                   RRF scoring in Python memory

6. Return ranked results      (none)                —                   Printed to terminal with
                                                                        semantic_score, lexical_score,
                                                                        combined_score per chunk

─────────────────────────────────────────────────────────────────────────────────────
RESULT: 0 rows written. Retrieval is entirely read-only.
Tables touched: documents (SELECT), document_chunks (SELECT)
```

#### Flow B2: Lexical-Only Retrieval (`scripts/test_retrieval_simple.py`)

```
Step                          DB Operation          Table               Row Detail
─────────────────────────────────────────────────────────────────────────────────────
1. Check documents exist      SELECT                documents           All rows — confirm corpus loaded

2. Lexical search             SELECT                document_chunks     WHERE tsvector @@ plainto_tsquery
   (PostgreSQL FTS only)      (read-only)                               ORDER BY ts_rank DESC
                                                                        Returns: chunk_text, ts_rank

3. Return ranked results      (none)                —                   Printed to terminal with
                                                                        ts_rank score per chunk

─────────────────────────────────────────────────────────────────────────────────────
RESULT: 0 rows written. No embedding model loaded.
Tables touched: documents (SELECT), document_chunks (SELECT)
```

---

### Flow C: Full HITL Investigation (`scripts/run_investigation.py --case-id CASE-XXX`)

```
Step                          DB Operation          Table               Row Detail
─────────────────────────────────────────────────────────────────────────────────────
1. initialize                 (none)                —                   State dict created in memory
                                                                        trace_id generated

2. retrieve_documents         SELECT                document_chunks     Hybrid search (same as Flow B)
                              (read-only)                               Results stored in workflow state

3. risk_analysis              API call              LLM provider        LLM-based risk analysis
                              (with fallback)       (Groq/others)       Fallback logic if provider/model fails

4. policy_validation          API call              LLM provider        LLM-based compliance validation
                              (with fallback)       (Groq/others)       Fallback logic if provider/model fails

5. aggregate_risk             (none)                —                   Risk level computed in memory

6. ── HITL GATE 1 ──          (none yet)            —                   Graph PAUSES via interrupt()
   Graph suspends             checkpoint save       MemorySaver         Workflow state serialised to
                                                    (in-memory)         checkpointer — NOT PostgreSQL

   Human provides decision    INSERT                reviewer_decisions  1 row:
   (approve / needs_changes   INSERT                audit_trail         gate_number=1, reviewer_id,
    / reject / escalate)                                                 reviewer_role, decision,
                                                                         rationale, decided_at

   needs_changes → back       SELECT                document_chunks     Re-retrieval with refined query
   to step 2

  attempt > 5 with           INSERT                reviewer_decisions  Auto-escalate guardrail to prevent
  needs_changes              INSERT                audit_trail         unbounded re-retrieval loops

7. case_summary               API call              LLM provider        LLM-based case summary + recommendation
                              (with fallback)       (Groq/others)       Fallback logic if provider/model fails

8. ── HITL GATE 2 ──          (none yet)            —                   Graph PAUSES via interrupt()
   Graph suspends             checkpoint save       MemorySaver         State serialised to checkpointer

   Human provides decision    INSERT                reviewer_decisions  1 row:
   (approve / needs_changes   INSERT                audit_trail         gate_number=2, reviewer_id,
    / reject)                                                            reviewer_role, decision,
                                                                         rationale, decided_at

   needs_changes → back       (none)                —                   Re-runs case_summary node
   to step 7

9. finalize                   (none)                —                   State marked finalized=True
                                                                        in MemorySaver checkpointer

─────────────────────────────────────────────────────────────────────────────────────
RESULT: 2 rows in reviewer_decisions + 2 rows in audit_trail (per investigation)
Tables touched for READ:   documents, document_chunks
Tables touched for WRITE:  reviewer_decisions, audit_trail

NOTE: Current pilot runtime status is:
- `aml_cases`, `transactions`, `reviewer_decisions`, `audit_trail` = expected writes in normal completed runs.
- `case_evidence_links` = now populated during retrieval in the current implementation.
- `recommendations` = written on successful `finalize`; if empty, confirm the case reached finalization and that you are checking the same database used by the runner.
- `agent_runs` = expected for LLM agent calls when provider/model is healthy; may be sparse if fallback path is used.
- `retrieval_results` = still target-state persistence and may remain empty until explicit write path is enabled.
- `policy_clauses` = future ingestion layer (Phase 2), so empty is expected in MVP.
```

---

### Quick Reference: Table Population Summary

Status legend:
- **Current** = expected in today's MVP runtime.
- **Target** = designed next-state behavior; table may be empty now.

| Table | Ingestion | Retrieval | HITL Investigation |
|---|---|---|---|
| `documents` | **INSERT 1 row** | SELECT (read) | SELECT (read) |
| `document_chunks` | **INSERT N rows** (with embeddings) | SELECT (read) | SELECT (read) |
| `reviewer_decisions` | — | — | **INSERT per gate** |
| `audit_trail` | — | — | **INSERT per gate** |
| `aml_cases` | — | — | INSERT/UPDATE (case-driven workflow) **[Current]** |
| `recommendations` | — | — | INSERT on finalize **[Current, finalize-dependent]** |
| `agent_runs` | — | — | INSERT by each agent invocation **[Target]** |
| `retrieval_results` | — | — | INSERT by Retrieval Agent **[Target]** |
| `transactions` | — | — | INSERT by upstream alert/case bootstrap **[Current]** |
| `case_evidence_links` | — | — | INSERT/UPDATE by Retrieval Agent **[Current]** |
| `policy_clauses` | — | — | INSERT by policy clause ingestion **[Target / Phase 2]** |

---

## Diagram 10.1c: Case-Driven Orchestration Blueprint (Target State)

This is the recommended production pattern you proposed: upstream AML detection creates the case first, then the investigation workflow runs by case_id.

---

### Entry Contract (from existing bank AML monitoring system)

1. Current bank rules engine detects suspicious pattern and raises alert.
2. Alert service inserts a case record into `aml_cases`.
3. Related transactions are inserted into `transactions`.
4. Analyst queue/notification service assigns the case and alerts analyst.
5. Analyst starts investigation by passing `case_id` only.

---

### Node-by-Node Table Operations (what each orchestrator node must do)

```
Node / Step                    Read Tables                          Write Tables
────────────────────────────────────────────────────────────────────────────────────────
0. case_bootstrap              aml_cases, transactions              audit_trail
  - Validate case exists                                          action='workflow_started'
  - Load alert_rule_id, status, risk, txn context

1. retrieve_documents          document_chunks, documents           agent_runs, retrieval_results,
  - Build query from case facts                                   case_evidence_links, audit_trail
  - Hybrid search (semantic + lexical)                            (link_type='transaction_context'|'policy_reference')
  - Retrieval Agent responsibility:                              
    * `agent_runs` = one row per retrieval invocation            
    * `retrieval_results` = full ranked list for that run        
    * `case_evidence_links` = evidence selected/attached to case

2. risk_analysis               transactions, case_evidence_links    agent_runs, audit_trail
  - Compute risk signals from txn + evidence

3. policy_validation           policy_clauses, case_evidence_links  agent_runs, audit_trail
  - Validate coverage against applicable clauses

4. aggregate_risk              (in-memory + prior outputs)          audit_trail
  - Derive normalized risk score and risk_level

5. HITL Gate 1                 case_evidence_links, retrieval_results reviewer_decisions, audit_trail
  - Analyst approve/reject/needs_changes/escalate
  - needs_changes => loop to retrieve_documents

6. case_summary                aml_cases, transactions,             agent_runs, recommendations,
                     case_evidence_links, policy_clauses  audit_trail
  - Draft recommendation with citations

7. HITL Gate 2                 recommendations, case_evidence_links reviewer_decisions, audit_trail
  - Compliance sign-off
  - needs_changes => loop to case_summary

8. finalize_case               aml_cases, recommendations           aml_cases (status/closed_at/risk_level),
                                              recommendations (approved/finalized_at),
                                              audit_trail
```

---

### Minimal Data Guarantees by Stage

1. Before workflow starts:
  - `aml_cases` has exactly one open row for the input `case_id`.
  - `transactions` has at least one row for that `case_id`.

2. After retrieval stage:
  - `agent_runs` contains one retrieval-agent execution record.
  - `retrieval_results` contains the full ranked result set for that retrieval run.
  - `case_evidence_links` contains the subset of evidence attached to the case for analyst/reviewer use.

3. After Gate 1 and Gate 2:
  - `reviewer_decisions` contains one row per gate decision attempt.
  - `audit_trail` contains immutable decision events.

4. After finalization:
  - `aml_cases.status` is updated to `closed` or `escalated`.
  - `aml_cases.closed_at` is populated when closed.
  - `recommendations.approved` and `recommendations.finalized_at` are updated.

---

### Suggested Status Lifecycle for `aml_cases.status`

1. `open` (created by rules engine)
2. `investigating` (workflow started)
3. `pending_gate_1` (waiting analyst)
4. `pending_gate_2` (waiting compliance)
5. `closed` (approved and finalized)
6. `escalated` (manual escalation)
7. `reopened` (if reviewer rejects and sends back)

---

### Why this target state is better

1. Every investigation is anchored to a real bank-generated case.
2. Retrieval output is no longer detached from case lifecycle.
3. Analyst actions and recommendations are regulator-auditable end-to-end.
4. Operational reporting becomes straightforward (SLA, closure rate, escalation rate).

---

### Retrieval and Policy Data Model Clarification

This distinction is important and should not be collapsed by renaming tables:

1. `documents`
   - One row per source file.
   - Holds file-level metadata: title, source type, hash, path, size, ingest status.

2. `document_chunks`
   - One row per retrievable text chunk from any unstructured source document.
   - Generic corpus table: policies, SOPs, guidance, prior case notes, watchlist narrative, reference material.
   - Should **not** be renamed to "policy documents" because it is broader than policy.

3. `policy_clauses`
   - Structured compliance requirements extracted from policy documents.
   - Used when the Policy Agent must validate explicit requirements, not just retrieve similar text.
   - This is a curated semantic layer built on top of policy source documents, not a replacement for `document_chunks`.

4. `retrieval_results`
   - Full ranked result set returned by the Retrieval Agent for one retrieval run.
   - Purpose: quality tuning, debugging, benchmark analysis, and audit of what the system considered.

5. `case_evidence_links`
   - The evidence subset actually attached to the case and carried forward into analyst review, recommendation, and audit pack.
   - Purpose: case-level evidence lineage.

In short:
- `retrieval_results` answers: **what did search return?**
- `case_evidence_links` answers: **what evidence is attached to this case?**

---

## Diagram 10.2: Data Model and Lineage

```
┌──────────────────────────────────────────────────────────────┐
│                    CORE ENTITIES                              │
├──────────────────────────────────────────────────────────────┤
│                                                                │
│  Case                    Transaction/Event                    │
│  ├─ case_id              ├─ event_id                          │
│  ├─ alert_rule_id        ├─ type (txn, alert, activity)      │
│  ├─ parties              ├─ amount                            │
│  ├─ created_at           ├─ timestamp                         │
│  └─ status               └─ metadata                          │
│                                                                │
│  Evidence Chunk          Policy Clause                        │
│  ├─ chunk_id             ├─ policy_id                         │
│  ├─ content              ├─ title                             │
│  ├─ embedding_vector     ├─ section                           │
│  ├─ source_doc_id        ├─ requirement_text                  │
│  └─ metadata             └─ applicability_rules               │
│                                                                │
│  Agent Run               Reviewer Decision                    │
│  ├─ run_id               ├─ decision_id                       │
│  ├─ agent_type           ├─ reviewer_id                       │
│  ├─ prompt_version       ├─ gate (1 or 2)                     │
│  ├─ output               ├─ action (approved, rejected, edit) │
│  └─ token_usage          ├─ rationale                         │
│                          └─ timestamp                         │
│                                                                │
│  Recommendation          Audit Trail Entry                    │
│  ├─ recommendation_id    ├─ entry_id                          │
│  ├─ case_id              ├─ case_id                           │
│  ├─ risk_signals         ├─ step (retrieval, analysis, etc.)  │
│  ├─ confidence_score     ├─ actor_id                          │
│  ├─ evidence_chunk_ids   ├─ action_taken                      │
│  ├─ policy_refs          ├─ timestamp                         │
│  └─ next_action          └─ trace_id                          │
│                                                                │
└──────────────────────────────────────────────────────────────┘

LINEAGE FLOW PER CASE:
├─ Retrieval → Evidence_Chunk IDs + Scores
├─ Risk_Analysis → Agent_Run Output (findings, signals)
├─ Policy_Validation → Policy_Clause IDs Matched
├─ Case_Summary → Recommendation (with all links)
├─ Reviewer_Gate_1 → Approved_Evidence_Set
├─ Reviewer_Gate_2 → Final_Decision + Rationale
└─ Audit_Trail → Complete Lineage Record
```

---

## Diagram 10.3: Component Interaction (Sequence View)

```
Analyst          Hybrid Retrieval    Agents          HITL Gate    PostgreSQL
  │                    │                │                │              │
  │──Case Input────────▶│                │                │              │
  │                     │──Query Vector+Text──────────────┼─────────────▶│
  │                     │                                  │              │
  │                     │◀────Results (chunks+scores)──────┼──────────────│
  │                     │                                  │              │
  │                     │──Evidence Summary──▶│            │              │
  │                     │                     │            │              │
  │                     │                     │──Analysis──▶│ Store Run    │
  │                     │                     │            │              │
  │                     │                     │◀Return Results──────────▶│
  │                     │                     │            │              │
  │◀────Evidence Ready──┼─────────────────────┼────────────│              │
  │                     │                     │            │              │
  │──Approve/Edit──────▶│                     │            │──Store Decision
  │                     │                     │            │              │
  │                     │                     │◀Re-gen if Edited         │
  │                     │                     │            │              │
  │                     │                     │──Final Rec▶│            │
  │                     │                     │            │              │
  │◀────Recommendation──┴─────────────────────┼────────────│              │
  │                     │                     │            │              │
  │──Sign-off or Edit──▶│                     │            │──Store Final │
  │                     │                     │            │              │
  │◀────Case Closed─────────────────────────▶│            │──Lineage Rec
  │                     │                     │            │              │
```

---

## 10.4 Database Tables Reference

### Core Document Storage

#### `documents` table
**Purpose**: Stores metadata about uploaded documents (policies, case files, reference materials)
**Key Fields**:
- `id` (UUID PK): Unique document identifier
- `file_path` (VARCHAR): Original file path/name
- `file_size_bytes` (INTEGER): Document size in bytes
- `extra_metadata` (JSONB): Custom metadata (source system, category, retention policy, etc.)
- `hash` (VARCHAR): SHA256 hash for deduplication and integrity verification
- `chunk_count` (INTEGER): Number of chunks this document was split into
- `ingested_at` (TIMESTAMP): When document was ingested
**Example Use**: Store "KYC_Policy_v2.pdf", track source system, detect duplicate uploads

#### `document_chunks` table
**Purpose**: Stores individual text chunks extracted from documents with their embeddings
**Key Fields**:
- `id` (UUID PK): Unique chunk identifier
- `document_id` (UUID FK → documents.id): **Which document this chunk belongs to**
- `chunk_index` (INTEGER): Sequential position within document (0, 1, 2, ...)
- `chunk_text` (TEXT): Actual text content (512-token chunks with 50-token overlap)
- `embedding` (VECTOR/pgvector): Vector embedding (384-dim from all-MiniLM-L6-v2)
- `embedded_at` (TIMESTAMP): When embedding was generated
- `extra_metadata` (JSONB): Page number, section name, confidence score, etc.
- `embedding_model` (VARCHAR): Model used for embedding (e.g., "all-MiniLM-L6-v2")
**Example Use**: KYC policy ingested → 5 chunks created → each stored with document_id linking back to parent
**Index**: pgvector IVFFlat on embedding column for semantic search

---

### AML Case & Evidence

#### `aml_cases` table
**Purpose**: Individual AML investigation cases tied to specific alerts
**Key Fields**:
- `id` (UUID PK): Case identifier
- `case_number` (VARCHAR UNIQUE): Human-readable case reference (e.g., "CASE-2024-001")
- `alert_rule_id` (VARCHAR): Which AML rule triggered the alert
- `status` (ENUM): ['OPEN', 'INVESTIGATING', 'ESCALATED', 'CLOSED', 'ARCHIVED']
- `risk_level` (ENUM): ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
- `extra_metadata` (JSONB): Alert details, threshold values, linked transaction IDs
- `created_at` (TIMESTAMP): When case was created
**Example Use**: Transaction triggers structuring rule → case opened → investigation proceeds

#### `transactions` table
**Purpose**: Financial transactions being investigated
**Key Fields**:
- `id` (UUID PK): Transaction identifier
- `transaction_id` (VARCHAR): Bank system transaction ID
- `amount` (NUMERIC): Transaction amount
- `parties` (JSONB): {"originator": "...", "beneficiary": "...", "institution": "..."}
- `timestamp` (TIMESTAMP): When transaction occurred
- `extra_metadata` (JSONB): Transaction type, channel, purpose, swift codes, etc.
**Example Use**: Store transaction details retrieved from core banking system

#### `case_evidence_links` table
**Purpose**: Links between cases and evidence chunks (which documents are relevant to which case)
**Key Fields**:
- `id` (UUID PK)
- `case_id` (UUID FK → aml_cases.id): Which case
- `chunk_id` (UUID FK → document_chunks.id): Which evidence chunk
- `link_type` (ENUM): ['POLICY_REFERENCE', 'TRANSACTION_HISTORY', 'WATCHLIST_HIT', 'PRIOR_CASE', 'KYC_DOCUMENT']
- `relevance_score` (FLOAT 0-1): How relevant this chunk is to the case
- `retrieved_at` (TIMESTAMP): When this evidence was retrieved/linked
- `is_approved` (BOOLEAN): Whether human reviewer approved using this evidence
**Example Use**: Case CASE-2024-001 linked to KYC policy chunk #2 (policy reference) with 0.89 relevance score

---

### AML Policy & Compliance

#### `policy_clauses` table
**Purpose**: Stores individual policy requirements for compliance validation
**Key Fields**:
- `id` (UUID PK): Policy clause identifier
- `policy_id` (String): Unique policy identifier
- `title` (String): Policy name
- `section` (String): Section within policy
- `requirement_text` (TEXT): The actual policy requirement
- `applicability_rules` (JSONB): When this clause applies
- `source_document_id` (FK): Links back to source document if extracted
- `version`, `effective_date`: Policy versioning for audit trail

**Example Use**: Store requirement "OFAC screening required within 24 hours of transaction" with applicability to high-risk jurisdictions.

**Note**: Populating `policy_clauses` is **deferred to Phase 2**. For MVP pilot, rely on document retrieval alone. If analyst feedback (Week 5-6) shows policy-related rework, add manual policy clause curation in Week 7.

---

### Agent Execution Tracking

#### `agent_runs` table
**Purpose**: Audit trail of all LLM agent executions and their outputs
**Key Fields**:
- `id` (UUID PK): Agent run identifier
- `case_id` (UUID FK → aml_cases.id, nullable): Which case this agent was run for
- `agent_type` (VARCHAR): Type of agent ('retrieval', 'risk_analysis', 'policy_validation', 'case_summary')
- `model_name` (VARCHAR): LLM model used (provider-specific model ID, e.g., "gpt-4o", "llama-3.1-70b")
- `input_text` (TEXT): The prompt/input sent to LLM
- `output_text` (TEXT): The response from LLM
- `confidence_score` (FLOAT 0-1): Agent's confidence in its response
- `executed_at` (TIMESTAMP): When agent was executed
- `status` (VARCHAR): ['SUCCESS', 'FAILED', 'TIMEOUT', 'DEGRADED']
- `extra_metadata` (JSONB): Token usage, latency, error details
**Example Use**: Audit why Risk Analysis Agent flagged a case as HIGH risk (trace prompt, output, confidence)

---

### Human-in-the-Loop Review Gates

#### `reviewer_decisions` table
**Purpose**: Track approvals/rejections at HITL gates with reviewer rationale
**Key Fields**:
- `id` (UUID PK): Decision identifier
- `case_id` (UUID FK → aml_cases.id): Which case
- `gate_number` (INTEGER): Gate 1 (evidence review) or Gate 2 (recommendation sign-off)
- `reviewer_id` (VARCHAR): User ID of reviewer
- `reviewer_role` (VARCHAR): Role of reviewer ('ANALYST', 'INVESTIGATOR', 'MANAGER', 'COMPLIANCE')
- `decision` (ENUM): ['APPROVED', 'REJECTED', 'NEEDS_CHANGES', 'ESCALATED']
- `rationale` (TEXT): Why reviewer made this decision
- `decided_at` (TIMESTAMP): When decision was made
- `extra_metadata` (JSONB): Time spent, edits made, requested re-retrieval parameters
**Example Use**: Gate 1 Analyst approves retrieved evidence (decision=APPROVED) with rationale "All relevant policies retrieved"

---

### Evidence & Retrieval Quality

#### `retrieval_results` table
**Purpose**: Tracks which chunks were retrieved for which cases (for quality metrics)
**Key Fields**:
- `id` (UUID PK)
- `case_id` (UUID FK → aml_cases.id): Which case
- `chunk_id` (UUID FK → document_chunks.id): Which chunk was retrieved
- `similarity_score` (FLOAT 0-1): Semantic similarity score (from pgvector distance)
- `retrieval_rank` (INTEGER): Rank in result list (1st, 2nd, 3rd, etc.)
- `retrieved_at` (TIMESTAMP): When this chunk was retrieved
- `is_approved` (BOOLEAN): Whether reviewer approved this as relevant
- `extra_metadata` (JSONB): Query used, retrieval method (semantic/lexical), latency
**Example Use**: Track whether retrieved chunks were actually useful (approved=true) or noise (approved=false)

#### `recommendations` table
**Purpose**: Final case recommendations with their supporting evidence and risk signals
**Key Fields**:
- `id` (UUID PK)
- `case_id` (UUID FK → aml_cases.id): Which case this recommendation is for
- `recommendation_text` (TEXT): The actual recommendation narrative
- `risk_signals` (JSONB): List of detected risk signals with confidence scores
- `evidence_chunk_ids` (JSONB ARRAY): References to supporting evidence chunks
- `policy_refs` (JSONB ARRAY): References to applicable policy clauses
- `confidence_score` (FLOAT 0-1): Overall confidence in recommendation
- `created_at` (TIMESTAMP): When recommendation was generated
- `extra_metadata` (JSONB): Next actions, escalation triggers, suggested SAR filing
**Example Use**: Final recommendation "File SAR - structuring pattern detected" with 5 supporting chunks and policy references

---

### Audit & Compliance Lineage

#### `audit_trail` table
**Purpose**: Complete lineage audit log for compliance and debugging
**Key Fields**:
- `id` (UUID PK): Audit log entry identifier
- `case_id` (UUID FK → aml_cases.id, nullable): Associated case (nullable for system-level events)
- `trace_id` (VARCHAR): Distributed trace ID linking related actions
- `action` (VARCHAR): Action type ('CASE_CREATED', 'DOCUMENTS_RETRIEVED', 'RISK_ANALYSIS_COMPLETED', 'GATE_DECISION', 'CASE_FINALIZED', etc.)
- `actor_id` (VARCHAR): User/system that performed action
- `actor_role` (VARCHAR): Role of actor ('SYSTEM', 'ANALYST', 'MANAGER', 'API_CLIENT')
- `details` (TEXT): Human-readable action details
- `extra_metadata` (JSONB): Additional context (IP address, session ID, changes made)
- `timestamp` (TIMESTAMP): When action occurred
**Example Use**: 
  - Compliance audit: "Show me every action for case CASE-2024-001" → retrieves 20 audit entries
  - Debugging: "Which analyst retrieved evidence?" → trace_id links retrieval to specific user
  - Regulatory: "Prove evidence wasn't modified after approval" → audit trail timestamp proves immutability

---

### Summary Table Reference (Function + Table Type)

| Table Name | Primary Function | Table Type | Primary User |
|------------|------------------|------------|--------------|
| **documents** | Stores document-level metadata and ingestion state | **Application Table** | Data Engineer, Compliance |
| **document_chunks** | Stores chunked text and embeddings for retrieval | **Application Table** | Retrieval Engine, Agent |
| **aml_cases** | Stores AML case records and lifecycle status | **Application Table** | Analyst, Manager |
| **transactions** | Stores transaction evidence tied to investigations | **Application Table** | Agent, Analyst |
| **case_evidence_links** | Maps cases to supporting evidence chunks | **Application Table** | Report Generator, Auditor |
| **policy_clauses** | Stores policy requirements used for compliance checks | **Application Table** | Policy Validation Agent, Reviewer |
| **agent_runs** | Tracks agent execution inputs, outputs, and status | **System Table** | Auditor, Debugging |
| **reviewer_decisions** | Tracks HITL gate approvals/rejections with rationale | **System Table** | Reviewer, Compliance |
| **retrieval_results** | Tracks retrieval scores/ranks for quality monitoring | **System Table** | ML Engineer, Analyst |
| **recommendations** | Stores final case recommendation with citations | **Application Table** | Case Manager, SAR Filer |
| **audit_trail** | Stores full lineage and action-by-action audit log | **System Table** | Auditor, Regulatory, Debugging |

**Classification Note**:
- **Application Table**: Stores business/domain data used by AML investigation workflows.
- **System Table**: Stores platform operational, governance, review, and audit telemetry used to manage and control the application.
