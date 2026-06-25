#!/usr/bin/env python3
"""
PostgreSQL Local Setup Helper
Guide for setting up PostgreSQL 16 with pgvector on Windows
"""
import subprocess
import sys
import os

def print_instructions():
    print("\n" + "="*70)
    print("PostgreSQL 16 + pgvector SETUP INSTRUCTIONS")
    print("="*70)
    
    print("""
STEP 1: Download PostgreSQL 16
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  1. Go to: https://www.enterprisedb.com/downloads/postgres-postgresql-windows
  2. Select: PostgreSQL 16 (not 18)
  3. Download: postgresql-16.x-x-windows-x64.exe
  
STEP 2: Run PostgreSQL Installer
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  1. Run: postgresql-16.x-x-windows-x64.exe
  2. Choose installation directory (default is fine)
  3. When asked for password: use "aml_password" (or your preference)
  4. When asked for port: use 5432 (default)
  5. When asked for locale: use "Default locale"
  6. Click through to finish
  
IMPORTANT: Remember your PostgreSQL password!

STEP 3: Verify PostgreSQL Installation
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Run in PowerShell:
  
  psql --version
  
  Expected output: psql (PostgreSQL) 16.x

STEP 4: Install pgvector Extension
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  
  Option A: Pre-built Binary (Easier)
  ──────────────────────────────────
    1. Download pgvector from: https://github.com/pgvector/pgvector/releases
    2. Extract and follow installation instructions
  
  Option B: Install via Package Manager (If available)
  ──────────────────────────────────────────────────
    choco install pgvector  # If you use Chocolatey
  
  Option C: Verify pgvector exists
  ────────────────────────────────
    The installer may already include pgvector. Check:
    - Installation folder: C:\\Program Files\\PostgreSQL\\16\\
    - Look for pgvector in the extensions folder

STEP 5: Create Database and Enable Extensions
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  
  Run these commands in PowerShell:
  
  # Connect to PostgreSQL (use your password)
  psql -U postgres -h localhost
  
  # In the psql prompt, run:
  CREATE DATABASE aml_rag_db;
  \\c aml_rag_db
  CREATE EXTENSION IF NOT EXISTS pgvector;
  CREATE EXTENSION IF NOT EXISTS pg_trgm;
  
  # If CREATE EXTENSION fails for pgvector, install it first:
  # See Option A, B, or C above
  
  # Verify extensions are loaded:
  \\dx
  
  # Exit psql
  \\q

STEP 6: Update AML Project .env
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  
  Edit: c:\\AI_Workspace\\aml_agentic_rag\\.env
  
  Update these lines:
  
  DATABASE_URL=postgresql://postgres:aml_password@localhost:5432/aml_rag_db
  DB_USER=postgres
  DB_PASSWORD=aml_password
  DB_HOST=localhost
  DB_PORT=5432
  DB_NAME=aml_rag_db
  
  (Use the password you set during PostgreSQL installation)

STEP 7: Initialize AML Project Schema
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  
  Run in PowerShell:
  
  cd c:\\AI_Workspace\\aml_agentic_rag
  python main.py --init-db
  
  Expected output:
  INFO: Setting up database schema...
  INFO: Database schema initialized successfully

STEP 8: Verify Connection
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  
  Run in PowerShell:
  
  python main.py --health-check
  
  Expected output:
  INFO: ✓ Database connection successful

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✓ YOU'RE DONE! PostgreSQL + pgvector is ready for AML project
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

TROUBLESHOOTING:
───────────────
Q: "psql command not found"
A: PostgreSQL PATH not set. Add to PATH:
   1. Open Environment Variables (Windows Search: "environment")
   2. Add: C:\\Program Files\\PostgreSQL\\16\\bin
   3. Restart PowerShell

Q: "pgvector extension not found"
A: Install pgvector separately:
   1. Download from: https://github.com/pgvector/pgvector/releases
   2. Extract to: C:\\Program Files\\PostgreSQL\\16\\share\\extension\\

Q: "Connection refused"
A: PostgreSQL service not running
   1. Open Services (Windows Search: "services")
   2. Look for "postgresql-x64-16"
   3. Right-click → Start (if stopped)

Q: "Password authentication failed"
A: Wrong password in .env
   1. Check password you set during PostgreSQL installation
   2. Update DATABASE_URL in .env
   3. Re-run: python main.py --health-check
""")
    print("="*70 + "\n")


if __name__ == "__main__":
    print_instructions()
