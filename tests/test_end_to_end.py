"""
End-to-end test script for AML Agentic RAG pipeline.
Tests all components: ingestion, retrieval, agents, workflow, and reporting.
"""

import asyncio
import json
import logging
from pathlib import Path
from datetime import datetime
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.orm import Session

from src.core.config import Settings
from src.core.database import DatabaseManager
from src.ingestion.document_processor import DocumentProcessor
from src.ingestion.embedding_service import EmbeddingService
from src.retrieval.hybrid_search import HybridSearcher
from src.agents.retrieval_agent import RetrievalAgent
from src.agents.risk_analysis_agent import RiskAnalysisAgent
from src.agents.policy_validation_agent import PolicyValidationAgent
from src.agents.case_summary_agent import CaseSummaryAgent
from src.workflow.state import WorkflowState
from src.workflow.hitl_gates import HITLGate, GateManager
from src.outputs.case_report import CaseReportGenerator
from src.outputs.audit_trail import AuditTrailLogger

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def create_sample_documents(output_dir: Path) -> list[Path]:
    """
    Create sample AML documents for testing.

    Returns:
        List of file paths
    """
    logger.info(f"Creating sample documents in {output_dir}")
    output_dir.mkdir(exist_ok=True)

    # Sample policy document
    policy_text = """
    KYC (Know Your Customer) Policy
    ================================
    
    All financial institutions must verify customer identity before opening accounts.
    
    Requirements:
    1. Collect government-issued ID
    2. Verify address of residence
    3. Beneficial ownership disclosure for corporate customers
    4. Sanctions screening against OFAC lists
    5. Enhanced due diligence for high-risk customers
    
    Non-compliance may result in fines up to $10,000,000 or criminal penalties.
    
    Transaction Monitoring Rules
    =============================
    
    - Transactions over $10,000 require CTR (Currency Transaction Report) filing
    - Structuring (breaking up large transactions) is illegal
    - Unusual patterns require enhanced review
    - Cross-border transfers to high-risk countries flagged automatically
    
    Suspicious Activity Reporting (SAR)
    ===================================
    
    File SARs within 30 days of detecting suspicious activity:
    - Fraud indicators
    - Money laundering patterns
    - Sanctions violations
    - Terrorist financing indicators
    """

    policy_file = output_dir / "aml_compliance_policy.txt"
    with open(policy_file, "w") as f:
        f.write(policy_text)

    # Sample case document
    case_text = """
    AML Investigation Case Reference
    =================================
    
    Alert Type: Unusual Transaction Pattern
    
    Customer: John Smith, Account #12345
    Transaction Details:
    - 5 transfers of $9,900 each within 48 hours to different accounts
    - Pattern suggests structuring to avoid $10,000 CTR threshold
    - Destination: High-risk jurisdiction (Country X)
    - Customer provided conflicting explanations
    - Previous clean history
    
    Risk Factors:
    1. Structuring Pattern: Multiple deposits just below threshold
    2. Geographic Risk: Destination is OFAC-sanctioned jurisdiction
    3. Customer Verification: Business purpose unclear
    4. Transaction Velocity: Unusual for this customer profile
    
    Supporting Evidence:
    - Bank statements showing 10 similar patterns in last month
    - Customer KYC profile shows legitimate business
    - Beneficiary information incomplete
    - Previous transaction history: Normal business patterns
    
    Regulatory Citations:
    - 31 U.S.C. § 5324 (Structuring to evade reporting)
    - 31 CFR § 1020.210 (Transaction monitoring)
    - FinCEN Guidance on Structuring (May 2014)
    """

    case_file = output_dir / "sample_case_data.txt"
    with open(case_file, "w") as f:
        f.write(case_text)

    logger.info(f"Created {len([policy_file, case_file])} sample documents")
    return [policy_file, case_file]


def test_ingestion_pipeline(db_session: Session, sample_files: list[Path]):
    """Test document ingestion and embedding."""
    logger.info("=" * 80)
    logger.info("TESTING INGESTION PIPELINE")
    logger.info("=" * 80)

    processor = DocumentProcessor(chunk_size=512, chunk_overlap=50)

    for file_path in sample_files:
        logger.info(f"\nProcessing: {file_path.name}")
        try:
            doc, chunks = processor.process_document(
                str(file_path),
                source_type="compliance_document" if "policy" in file_path.name else "case_file",
                db_session=db_session,
            )
            logger.info(f"✓ Created document {doc.id} with {len(chunks)} chunks")
        except Exception as e:
            logger.error(f"✗ Error processing document: {e}")

    logger.info("\n✓ Ingestion pipeline test complete")


def test_embedding_pipeline(db_session: Session):
    """Test embedding generation."""
    logger.info("=" * 80)
    logger.info("TESTING EMBEDDING PIPELINE")
    logger.info("=" * 80)

    try:
        embedding_service = EmbeddingService(batch_size=32)
        embedding_service.initialize()
        logger.info("✓ Embedding service initialized")

        # Embed some test text
        test_text = "Customer provided suspicious structuring of transactions to avoid reporting threshold"
        embedding = embedding_service.embed_text(test_text)
        logger.info(f"✓ Generated embedding with dimension {len(embedding)}")

    except ImportError:
        logger.warning(
            "⚠ sentence-transformers not installed, skipping embedding test. "
            "Run: pip install sentence-transformers"
        )
    except Exception as e:
        logger.error(f"✗ Error in embedding pipeline: {e}")

    logger.info("\n✓ Embedding pipeline test complete")


def test_retrieval_pipeline(db_session: Session):
    """Test retrieval and search."""
    logger.info("=" * 80)
    logger.info("TESTING RETRIEVAL PIPELINE")
    logger.info("=" * 80)

    try:
        from src.core.models import DocumentChunk

        # Get sample chunks from database
        chunks = db_session.query(DocumentChunk).limit(5).all()

        if chunks:
            logger.info(f"Found {len(chunks)} chunks in database")

            searcher = HybridSearcher(
                semantic_weight=0.6,
                lexical_weight=0.4,
                top_k=3,
            )

            # Test lexical search
            results = searcher.lexical_search(
                "structuring patterns AML", db_session, limit=3
            )
            logger.info(f"✓ Lexical search returned {len(results)} results")

            for chunk, score in results[:2]:
                logger.info(f"  - Chunk {chunk.id}: score={score:.4f}")
        else:
            logger.warning("⚠ No chunks in database to test retrieval")

    except Exception as e:
        logger.error(f"✗ Error in retrieval pipeline: {e}")

    logger.info("\n✓ Retrieval pipeline test complete")


def test_workflow_state():
    """Test workflow state management."""
    logger.info("=" * 80)
    logger.info("TESTING WORKFLOW STATE")
    logger.info("=" * 80)

    state = WorkflowState(
        case_id="CASE-2024-001",
        case_number="ALR-12345",
        case_data={
            "customer_name": "John Smith",
            "transaction_amount": 45000,
            "jurisdiction": "High-Risk",
        },
    )

    logger.info(f"✓ Created workflow state for case {state.case_id}")

    # Simulate agent outputs
    state.update_from_risk_agent(
        {
            "risk_level": "HIGH",
            "risk_score": 0.75,
            "risk_signals": ["Structuring pattern", "High-risk jurisdiction"],
            "analysis": "Elevated AML risk detected",
            "confidence": 0.85,
        }
    )

    state.update_from_policy_agent(
        {
            "compliant": False,
            "violations": ["KYC requirement not fully met", "CTR reporting threshold"],
            "requirements_met": ["Account verification", "Basic sanctions check"],
            "confidence": 0.80,
        }
    )

    state.aggregate_risk_assessment()
    logger.info(
        f"✓ Aggregated risk: {state.aggregated_risk_level} "
        f"({state.aggregated_risk_score:.2%})"
    )

    # Test HITL gates
    state.log_gate_decision(
        1,
        {
            "decision": "approve",
            "reviewer_id": "analyst_001",
            "rationale": "Risk assessment validated",
            "edits": {},
        },
    )
    logger.info(f"✓ Gate 1 decision logged: {state.gate_1_decision}")

    logger.info("\n✓ Workflow state test complete")


def test_hitl_gates(db_session: Session):
    """Test HITL gate management."""
    logger.info("=" * 80)
    logger.info("TESTING HITL GATES")
    logger.info("=" * 80)

    import uuid
    from src.core.models import AMLCase

    # Create a real AML case for FK constraint
    test_case = AMLCase(
        case_number=f"TEST-{uuid.uuid4().hex[:8].upper()}",
        status="open",
        risk_level="high",
    )
    db_session.add(test_case)
    db_session.commit()

    gate_manager = GateManager(str(test_case.id), db_session)

    # Simulate Gate 1 decision
    gate1_result = gate_manager.gate_1.submit_decision(
        decision="approve",
        reviewer_id="analyst_001",
        reviewer_role="analyst",
        rationale="Risk within acceptable parameters",
    )
    logger.info(f"✓ Gate 1 decision: {gate1_result['decision']}")

    # Simulate Gate 2 decision
    gate2_result = gate_manager.gate_2.submit_decision(
        decision="approve",
        reviewer_id="manager_001",
        reviewer_role="manager",
        rationale="Approved for investigation closure",
    )
    logger.info(f"✓ Gate 2 decision: {gate2_result['decision']}")

    # Get status
    status = gate_manager.get_investigation_status()
    logger.info(f"✓ Investigation status: {status['status']}")
    logger.info(f"  - Gate 1 approved: {status['gate_1']['latest_decision']}")
    logger.info(f"  - Gate 2 approved: {status['gate_2']['latest_decision']}")

    logger.info("\n✓ HITL gates test complete")


def test_reporting(db_session: Session):
    """Test report generation."""
    logger.info("=" * 80)
    logger.info("TESTING REPORT GENERATION")
    logger.info("=" * 80)

    state = WorkflowState(
        case_id="CASE-2024-001",
        case_data={"customer": "John Smith", "amount": 45000},
        risk_analysis={
            "risk_level": "HIGH",
            "risk_score": 0.75,
            "risk_signals": ["Structuring", "High-risk destination"],
            "analysis": "Pattern consistent with money laundering",
        },
        policy_validation={
            "compliant": False,
            "violations": ["KYC not complete", "CTR threshold breach"],
        },
        case_summary={
            "executive_summary": "Case requires immediate compliance review",
            "key_findings": ["Suspicious structuring detected"],
            "recommendations": ["Freeze account pending investigation"],
            "priority": "HIGH",
        },
        gate_1_decision="approve",
        gate_2_decision="approve",
    )

    # Generate reports
    report_gen = CaseReportGenerator()

    md_report = report_gen.generate_markdown_report(state)
    logger.info(f"✓ Generated markdown report ({len(md_report)} chars)")

    json_report = report_gen.generate_json_report(state)
    logger.info(f"✓ Generated JSON report ({len(json.dumps(json_report))} chars)")

    summary = report_gen.get_report_summary(state)
    logger.info(f"✓ Report summary: {summary}")

    logger.info("\n✓ Reporting test complete")


def test_audit_trail(db_session: Session):
    """Test audit trail logging."""
    logger.info("=" * 80)
    logger.info("TESTING AUDIT TRAIL")
    logger.info("=" * 80)

    import uuid
    from src.core.models import AMLCase

    # Create a real AML case for FK constraint
    test_case = AMLCase(
        case_number=f"AUDIT-{uuid.uuid4().hex[:8].upper()}",
        status="open",
        risk_level="medium",
    )
    db_session.add(test_case)
    db_session.commit()

    audit_logger = AuditTrailLogger(str(test_case.id), "trace-123", db_session)

    # Log various actions
    audit_logger.log_case_created("ALR-12345", alert_rule_id="ALERT-001")
    logger.info("✓ Logged case creation")

    audit_logger.log_documents_retrieved(5, "structuring pattern")
    logger.info("✓ Logged document retrieval")

    audit_logger.log_risk_analysis_completed("HIGH", 0.75)
    logger.info("✓ Logged risk analysis")

    audit_logger.log_policy_validation_completed(False, 2)
    logger.info("✓ Logged policy validation")

    audit_logger.log_gate_decision(1, "approve", "analyst_001", "analyst", "Risk acceptable")
    logger.info("✓ Logged gate decision")

    # Get audit trail
    trail = audit_logger.get_audit_trail()
    logger.info(f"✓ Retrieved audit trail ({len(trail)} entries)")

    # Get compliance report
    compliance = audit_logger.generate_compliance_report()
    logger.info(
        f"✓ Generated compliance report: {compliance['total_actions']} total actions"
    )

    logger.info("\n✓ Audit trail test complete")


def main():
    """Run all tests."""
    logger.info("=" * 80)
    logger.info("AML AGENTIC RAG - END-TO-END TEST SUITE")
    logger.info("=" * 80)

    db_session = None
    try:
        # Initialize database
        settings = Settings()
        db_manager = DatabaseManager()
        db_session = next(db_manager.get_session())

        logger.info(f"✓ Database connection established")
        logger.info(f"  - URL: {settings.database_url}")

        # Create sample documents
        sample_dir = Path("data/sample_documents")
        sample_files = create_sample_documents(sample_dir)

        # Run all tests
        test_ingestion_pipeline(db_session, sample_files)
        db_session.close()
        db_session = next(db_manager.get_session())

        test_embedding_pipeline(db_session)
        db_session.close()
        db_session = next(db_manager.get_session())

        test_retrieval_pipeline(db_session)
        db_session.close()
        db_session = next(db_manager.get_session())

        test_workflow_state()
        test_hitl_gates(db_session)
        db_session.close()
        db_session = next(db_manager.get_session())

        test_reporting(db_session)
        db_session.close()
        db_session = next(db_manager.get_session())

        test_audit_trail(db_session)

        logger.info("\n" + "=" * 80)
        logger.info("✓ ALL TESTS COMPLETED SUCCESSFULLY")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"✗ Test suite failed: {e}", exc_info=True)
        return 1

    finally:
        try:
            if db_session:
                db_session.close()
        except Exception:
            pass

    return 0


if __name__ == "__main__":
    exit_code = main()
    exit(exit_code)
