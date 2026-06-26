# -*- coding: utf-8 -*-
"""
AML Investigation CLI - HITL demo
==================================
Demonstrates the full LangGraph interrupt() / Command(resume=...) HITL pattern.

Flow:
  START
    ↓
  initialize → retrieve_documents → risk_analysis → policy_validation → aggregate_risk
    ↓
  [HITL Gate 1: interrupt() — analyst reviews evidence]       ← PAUSE #1
    ↓ approve / needs_changes (re-retrieve) / reject / escalate
  case_summary
    ↓
  [HITL Gate 2: interrupt() — compliance reviewer signs off]  ← PAUSE #2
    ↓ approve / needs_changes (re-summarise) / reject
  finalize → END

Usage:
    ./.venv/Scripts/python.exe scripts/run_investigation.py
    ./.venv/Scripts/python.exe scripts/run_investigation.py --case-id CASE-2026-001
"""

import sys
import argparse
import logging
import textwrap
import json
from typing import Any
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
load_dotenv(PROJECT_ROOT / ".env")

logging.basicConfig(
    level=logging.WARNING,        # suppress SQLAlchemy/httpx noise in demo
    format="%(levelname)s  %(name)s — %(message)s",
)
logging.getLogger("src.workflow").setLevel(logging.INFO)
logging.getLogger("src.retrieval").setLevel(logging.INFO)

from src.core.database import db_manager
from src.core.models import AMLCase, Transaction
from src.ingestion.embedding_service import EmbeddingService
from src.retrieval.hybrid_search import HybridSearcher
from src.workflow.graph import AMLWorkflow
from src.core.config import Settings

# ── ANSI colour helpers ────────────────────────────────────────────────────────
RESET  = "\033[0m";  BOLD = "\033[1m";  RED   = "\033[31m"
GREEN  = "\033[32m"; YELLOW = "\033[33m"; CYAN  = "\033[36m"; BLUE = "\033[34m"

def _hdr(text: str, colour: str = CYAN) -> str:
    bar = "─" * 70
    return f"\n{colour}{BOLD}{bar}\n  {text}\n{bar}{RESET}"

def _fmt_dict(d: dict, indent: int = 2) -> str:
    return json.dumps(d, indent=indent, default=str)


# ── Prompt helpers ─────────────────────────────────────────────────────────────

RETRIEVAL_ATTEMPT_LIMIT = 5  # must match graph.py RETRIEVAL_ATTEMPT_LIMIT


def _collect_gate_1_decision(ctx: dict) -> dict:
    """Interactive prompt for Gate 1 (analyst evidence review)."""
    print(_hdr("HITL GATE 1 — Analyst Evidence Review", YELLOW))
    print(f"  Case ID   : {ctx.get('case_id')}")
    print(f"  Risk Level: {ctx.get('risk_level')}  (score: {ctx.get('risk_score', 0):.2f})")
    print(f"  Documents retrieved: {ctx.get('total_retrieved', 0)}")

    attempt = ctx.get("retrieval_attempt_count", 1)
    remaining = RETRIEVAL_ATTEMPT_LIMIT - attempt
    print(f"  Retrieval attempt: {attempt}/{RETRIEVAL_ATTEMPT_LIMIT}  "
          f"({'last attempt — needs_changes will auto-escalate' if remaining == 0 else f'{remaining} re-retrieval(s) remaining'})\n")

    previews = ctx.get("retrieved_evidence_preview", [])
    if previews:
        print(f"{BOLD}Evidence Preview (top {len(previews)} chunks):{RESET}")
        for i, p in enumerate(previews, 1):
            text = textwrap.fill(p.get("text", ""), width=80, initial_indent="    ", subsequent_indent="    ")
            print(f"\n  [{i}] Chunk #{p.get('chunk_index')}  score={p.get('score')}")
            print(text)
    else:
        print("  (No evidence retrieved — documents may not be ingested yet)")

    print(f"\n{BOLD}Decision options:{RESET}")
    print("  approve       — evidence is sufficient, proceed to risk summary")
    print("  needs_changes — re-retrieve with a refined search query (prompted next)")
    print("  reject        — close investigation, insufficient evidence")
    print("  escalate      — flag for senior review")
    if remaining == 0:
        print(f"\n  {RED}{BOLD}NOTE: Attempt limit reached. 'needs_changes' will auto-escalate.{RESET}")

    while True:
        decision = input(f"\n{YELLOW}{BOLD}Gate 1 decision [{'/'.join(['approve','needs_changes','reject','escalate'])}]: {RESET}").strip().lower()
        if decision in ("approve", "needs_changes", "reject", "escalate"):
            break
        print(f"  {RED}Invalid choice. Try again.{RESET}")

    reviewer_id = input(f"  Your reviewer ID (e.g. analyst_01): ").strip() or "analyst_01"
    rationale   = input(f"  Rationale (e.g. 'evidence not sufficient — missing offshore txn context'): ").strip() or "Reviewed evidence."

    result = {
        "decision": decision,
        "reviewer_id": reviewer_id,
        "reviewer_role": "analyst",
        "rationale": rationale,
    }

    if decision == "needs_changes":
        print(f"\n  {BOLD}Step 2 of 2 — Refine the retrieval query:{RESET}")
        print("  The system will re-run search using your original case context PLUS this extra query.")
        print("  Example: 'offshore transactions PEP match structuring pattern'")
        print("  (Press Enter to re-run with original query unchanged)")
        extra = input("  Additional search query: ").strip()
        if extra:
            result["additional_query"] = extra
        else:
            print(f"  {YELLOW}No extra query provided — re-running with original case context only.{RESET}")

    return result


def _collect_gate_2_decision(ctx: dict) -> dict:
    """Interactive prompt for Gate 2 (compliance sign-off)."""
    print(_hdr("HITL GATE 2 — Compliance Sign-off", BLUE))
    print(f"  Case ID   : {ctx.get('case_id')}")
    print(f"  Risk Level: {ctx.get('risk_level')}\n")

    summary = ctx.get("case_summary", {})
    if summary:
        print(f"{BOLD}Executive Summary:{RESET}")
        print(textwrap.fill(summary.get("executive_summary", "N/A"), width=80, initial_indent="  ", subsequent_indent="  "))

        findings = summary.get("key_findings", [])
        if findings:
            print(f"\n{BOLD}Key Findings:{RESET}")
            for f in findings:
                print(f"  • {f}")

        recs = summary.get("recommendations", [])
        if recs:
            print(f"\n{BOLD}Recommendations:{RESET}")
            for r in recs:
                print(f"  • {r}")

        print(f"\n  Confidence: {summary.get('confidence', 'N/A')}")

    print(f"\n{BOLD}Decision options:{RESET}")
    print("  approve       — sign off and finalize case")
    print("  needs_changes — return to summary agent with feedback")
    print("  reject        — reject recommendation, reopen investigation")

    while True:
        decision = input(f"\n{BLUE}{BOLD}Gate 2 decision [{'/'.join(['approve','needs_changes','reject'])}]: {RESET}").strip().lower()
        if decision in ("approve", "needs_changes", "reject"):
            break
        print(f"  {RED}Invalid choice. Try again.{RESET}")

    reviewer_id = input(f"  Your reviewer ID (e.g. compliance_01): ").strip() or "compliance_01"
    rationale   = input(f"  Rationale: ").strip() or "Reviewed and approved."

    result = {
        "decision": decision,
        "reviewer_id": reviewer_id,
        "reviewer_role": "compliance",
        "rationale": rationale,
    }

    if decision == "needs_changes":
        feedback = input("  Feedback for summary agent: ").strip()
        if feedback:
            result["feedback"] = feedback

    return result


# ── Main driver ────────────────────────────────────────────────────────────────

def _build_sample_case(case_id: str) -> dict:
    return {
        "case_id": case_id,
        "alert_rule": "STRUCTURING_DETECTION",
        "risk_indicators": ["multiple_cash_deposits", "just_below_threshold"],
        "transaction_summary": (
            "Customer made 5 cash deposits of $9,800 each within 10 days "
            "across different branches. Amounts are just below the $10,000 CTR threshold. "
            "Customer is a sole proprietor with no clear business justification."
        ),
        "customer_profile": {
            "account_type": "business_checking",
            "tenure_years": 2,
            "prior_suspicious_activity": False,
        },
        "query": "structuring cash deposits suspicious transaction AML",
    }


def _build_llm(settings: Settings) -> Any:
    """Create provider-backed LLM from Settings/.env."""
    provider = settings.llm_provider.lower()

    if provider == "groq":
        if not settings.groq_api_key:
            raise RuntimeError("GROQ_API_KEY not set. Update .env before running with llm_provider=groq")
        try:
            from langchain_groq import ChatGroq
            return ChatGroq(
                model_name=settings.llm_model,
                temperature=0,
                groq_api_key=settings.groq_api_key,
            )
        except Exception:
            # Fallback adapter for environments where langchain_groq and
            # langchain_core versions are incompatible.
            from groq import Groq

            class GroqCompatLLM:
                def __init__(self, api_key: str, model_name: str):
                    self.client = Groq(api_key=api_key)
                    self.model_name = model_name

                async def apredict(self, prompt: str) -> str:
                    resp = self.client.chat.completions.create(
                        model=self.model_name,
                        temperature=0,
                        messages=[{"role": "user", "content": prompt}],
                    )
                    content = resp.choices[0].message.content
                    return content if isinstance(content, str) else str(content)

            return GroqCompatLLM(
                api_key=settings.groq_api_key,
                model_name=settings.llm_model,
            )

    if provider == "anthropic":
        if not settings.anthropic_api_key:
            raise RuntimeError("ANTHROPIC_API_KEY not set. Update .env before running with llm_provider=anthropic")
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=settings.llm_model,
            temperature=0,
            anthropic_api_key=settings.anthropic_api_key,
        )

    if provider == "openai":
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY not set. Update .env before running with llm_provider=openai")
        try:
            from langchain_openai import ChatOpenAI
        except ImportError as exc:
            raise RuntimeError(
                "langchain-openai is not installed. Install it to use llm_provider=openai"
            ) from exc
        return ChatOpenAI(
            model=settings.llm_model or "gpt-4o-mini",
            temperature=0,
            api_key=settings.openai_api_key,
        )

    raise RuntimeError(f"Unsupported llm_provider: {settings.llm_provider}")


def _ensure_case_seeded(db_session, case_id: str, case_data: dict) -> None:
    """
    Ensure aml_cases + transactions have a record for the given case identifier.
    This keeps the CLI aligned with case-driven orchestration.
    """
    existing = db_session.query(AMLCase).filter(AMLCase.case_number == case_id).first()
    if existing:
        return

    aml_case = AMLCase(
        case_number=case_id,
        alert_rule_id=case_data.get("alert_rule", "UNKNOWN_RULE"),
        status="open",
        risk_level="medium",
        extra_metadata={
            "source": "run_investigation_demo",
            "risk_indicators": case_data.get("risk_indicators", []),
        },
    )
    db_session.add(aml_case)
    db_session.flush()

    # Seed a small transaction set so case bootstrap has realistic context.
    tx_seed = [
        {"id": "TXN-001", "amount": 9800.0, "ts": datetime.utcnow()},
        {"id": "TXN-002", "amount": 9850.0, "ts": datetime.utcnow()},
        {"id": "TXN-003", "amount": 9600.0, "ts": datetime.utcnow()},
    ]
    for tx in tx_seed:
        db_session.add(
            Transaction(
                case_id=aml_case.id,
                transaction_id=tx["id"],
                transaction_type="cash",
                amount=tx["amount"],
                currency="USD",
                parties={"originator": "Customer A", "beneficiary": "Self"},
                timestamp=tx["ts"],
                extra_metadata={"seeded": True},
            )
        )

    db_session.commit()
    print(f"  Seeded aml_cases + transactions for {case_id}")


def run(case_id: str) -> None:
    print(_hdr(f"AML Investigation Workflow — {case_id}", GREEN))
    print(f"  LangGraph interrupt() HITL demo")
    print(f"  Thread ID = {case_id}\n")

    # ── Build workflow with provider-backed LLM from .env ─────────────────────
    settings = Settings()
    db_session = next(db_manager.get_session())
    llm = _build_llm(settings)
    print(f"  LLM provider: {settings.llm_provider}")

    print("  Initialising embedding service…", end=" ", flush=True)
    embedding_service = EmbeddingService()
    embedding_service.initialize()
    print("done")

    hybrid_searcher = HybridSearcher(
        semantic_weight=settings.retrieval_semantic_weight,
        lexical_weight=settings.retrieval_lexical_weight,
        top_k=settings.retrieval_top_k,
    )

    workflow = AMLWorkflow(
        llm=llm,
        embedding_service=embedding_service,
        hybrid_searcher=hybrid_searcher,
        db_session=db_session,
        settings=settings,
    )

    case_data = _build_sample_case(case_id)
    _ensure_case_seeded(db_session, case_id, case_data)
    gate_pass = {1: 0, 2: 0}   # track how many times each gate is visited

    # ── Run / resume loop ─────────────────────────────────────────────────────
    print("\n  Starting graph…")
    result = workflow.start(case_id=case_id, case_data=case_data, thread_id=case_id)

    MAX_ITERATIONS = 10   # safety cap to prevent infinite loops
    iteration = 0

    while result["status"] == "interrupted" and iteration < MAX_ITERATIONS:
        iteration += 1
        ctx = result["interrupt_context"]
        gate_number = ctx.get("gate")

        if gate_number == 1:
            gate_pass[1] += 1
            if gate_pass[1] > 3:
                print(f"\n{RED}  Gate 1 visited {gate_pass[1]} times — forcing approve to prevent loop.{RESET}")
                decision = {"decision": "approve", "reviewer_id": "system", "reviewer_role": "analyst", "rationale": "Auto-approved after repeated needs_changes."}
            else:
                decision = _collect_gate_1_decision(ctx)

        elif gate_number == 2:
            gate_pass[2] += 1
            if gate_pass[2] > 3:
                print(f"\n{RED}  Gate 2 visited {gate_pass[2]} times — forcing approve.{RESET}")
                decision = {"decision": "approve", "reviewer_id": "system", "reviewer_role": "compliance", "rationale": "Auto-approved after repeated needs_changes."}
            else:
                decision = _collect_gate_2_decision(ctx)

        else:
            print(f"\n{RED}  Unknown gate {gate_number} — aborting.{RESET}")
            break

        print(f"\n  Resuming workflow with decision: {BOLD}{decision['decision']}{RESET}…")
        result = workflow.resume(thread_id=case_id, decision=decision)

    # ── Final output ──────────────────────────────────────────────────────────
    if result["status"] == "completed":
        print(_hdr("INVESTIGATION COMPLETE", GREEN))
        print(f"  Case ID    : {result.get('case_id')}")
        print(f"  Risk Level : {result.get('risk_level')}")
        print(f"  Gate 1     : {result.get('gate_1_decision')}")
        print(f"  Gate 2     : {result.get('gate_2_decision')}")
        summary = result.get("case_summary", {})
        if summary:
            print(f"\n{BOLD}Final Summary:{RESET}")
            print(textwrap.fill(
                summary.get("executive_summary", "No summary generated."),
                width=80, initial_indent="  ", subsequent_indent="  "
            ))
        print(f"\n{GREEN}{BOLD}  Audit trail and reviewer decisions persisted to PostgreSQL.{RESET}\n")

    elif result["status"] == "error":
        print(_hdr("INVESTIGATION ERROR / REJECTED", RED))
        print(f"  {result.get('error', 'Workflow ended without finalisation')}\n")

    else:
        print(f"\n{YELLOW}  Workflow still interrupted after {iteration} iterations.{RESET}\n")

    db_session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AML Investigation HITL CLI")
    parser.add_argument("--case-id", default=f"CASE-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}",
                        help="Case identifier (also used as LangGraph thread_id)")
    args = parser.parse_args()
    run(args.case_id)
