#!/usr/bin/env python3
"""
Project Status and Verification Script
Shows what's installed and ready to run
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

def check_files():
    """Verify all essential files exist"""
    required_files = [
        'main.py',
        'scripts/init_project.py',
        'scripts/verify_project.py',
        'scripts/ingest_documents.py',
        'tests/test_end_to_end.py',
        'requirements.txt',
        '.env.example',
        'README.md',
        'docker-compose.yml',
        'db_schema/001_initial_schema.sql',
        'docker/init-db.sql',
        'src/core/config.py',
        'src/core/database.py',
        'src/core/models.py',
    ]
    
    print("\n" + "="*60)
    print("PROJECT FILE STATUS")
    print("="*60)
    
    all_present = True
    for file_path in required_files:
        full_path = PROJECT_ROOT / file_path
        exists = full_path.exists()
        status = "✓" if exists else "✗"
        print(f"{status} {file_path}")
        if not exists:
            all_present = False
    
    return all_present


def check_directories():
    """Verify all directories exist"""
    required_dirs = [
        'src/core',
        'src/ingestion',
        'src/retrieval',
        'src/agents',
        'src/workflow',
        'src/outputs',
        'db_schema',
        'docker',
        'data',
        'config',
    ]
    
    print("\n" + "="*60)
    print("PROJECT DIRECTORY STATUS")
    print("="*60)
    
    all_present = True
    for dir_path in required_dirs:
        full_path = PROJECT_ROOT / dir_path
        exists = full_path.exists()
        status = "✓" if exists else "✗"
        print(f"{status} {dir_path}/")
        if not exists:
            all_present = False
    
    return all_present


def print_next_steps():
    """Print instructions for next steps"""
    print("\n" + "="*60)
    print("NEXT STEPS TO GET STARTED")
    print("="*60)
    print("""
1. SETUP ENVIRONMENT
   a. Create .env file from template:
    Copy-Item .env.example .env
   
   b. Edit .env and add your API keys:
      - GROQ_API_KEY (or ANTHROPIC_API_KEY/OPENAI_API_KEY)
      - DATABASE_URL (if using external PostgreSQL)

2. START POSTGRESQL (if using Docker)
   docker-compose up -d
   # Wait for PostgreSQL to be ready (~10 seconds)

3. INITIALIZE DATABASE
   python main.py --init-db

4. VERIFY CONNECTION
   python main.py --health-check

5. REVIEW PROJECT
    python scripts/verify_project.py
    Get-Content README.md
    Get-Content db_schema/001_initial_schema.sql
   
6. NEXT PHASES
    - Run end-to-end validation: python tests/test_end_to_end.py
    - Batch ingest docs: python scripts/ingest_documents.py --dir data/sample_documents
""")


def main():
    print("\n╔════════════════════════════════════════════════════════╗")
    print("║  AML AGENTIC RAG - PROJECT VERIFICATION               ║")
    print("║  BFSI AML Investigation Copilot                       ║")
    print("╚════════════════════════════════════════════════════════╝")
    
    files_ok = check_files()
    dirs_ok = check_directories()
    
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    if files_ok and dirs_ok:
        print("✓ All project files and directories are in place!")
        print("✓ Project is READY TO EXECUTE")
        print_next_steps()
        return 0
    else:
        print("✗ Some files or directories are missing!")
        print("✗ Please verify your workspace setup")
        return 1


if __name__ == "__main__":
    sys.exit(main())
