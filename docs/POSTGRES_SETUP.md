# PostgreSQL 16 + pgvector Setup for AML Agentic RAG

**Correct Version:** PostgreSQL **16** (NOT 18.4)

## Download Link
👉 **https://www.enterprisedb.com/downloads/postgres-postgresql-windows**

Select: **PostgreSQL 16** → Download `postgresql-16.x-x-windows-x64.exe`

---

## Step-by-Step Installation

### 1️⃣ Run PostgreSQL Installer
```
postgresql-16.x-x-windows-x64.exe
```

**During installation:**
- Installation directory: Default is fine (C:\Program Files\PostgreSQL\16)
- Database password: **aml_password** (remember this!)
- Port: **5432** (default)
- Locale: Default locale
- Click through to finish

### 2️⃣ Verify Installation
```powershell
psql --version
# Should show: psql (PostgreSQL) 16.x
```

If `psql` command not found, add PostgreSQL to PATH:
- Settings → Environment Variables → Path
- Add: `C:\Program Files\PostgreSQL\16\bin`
- Restart PowerShell

### 3️⃣ Install pgvector Extension

**Option A: Download Binary (Easier)**
- Go to: https://github.com/pgvector/pgvector/releases
- Download latest pgvector for Windows
- Follow extraction and installation instructions

**Option B: Check if Included**
- Open: `C:\Program Files\PostgreSQL\16\share\extension\`
- Look for `pgvector--*.sql` files
- If present, pgvector is already installed

### 4️⃣ Create Database and Enable Extensions
```powershell
# Connect to PostgreSQL
psql -U postgres -h localhost

# In psql prompt (password is what you set, e.g., "aml_password"):
```

```sql
CREATE DATABASE aml_rag_db;
\c aml_rag_db
CREATE EXTENSION IF NOT EXISTS pgvector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
\dx
\q
```

Expected output after `\dx`:
```
pgvector | public
pg_trgm  | public
```

### 5️⃣ Configure AML Project

Edit: `c:\AI_Workspace\aml_agentic_rag\.env`

```ini
DATABASE_URL=postgresql://postgres:aml_password@localhost:5432/aml_rag_db
DB_USER=postgres
DB_PASSWORD=aml_password
DB_HOST=localhost
DB_PORT=5432
DB_NAME=aml_rag_db
```

**Replace `aml_password` with your actual PostgreSQL password**

### 6️⃣ Initialize AML Database Schema

```powershell
cd c:\AI_Workspace\aml_agentic_rag
python main.py --init-db
```

Expected output:
```
Setting up database schema...
Database schema initialized successfully
```

### 7️⃣ Verify Connection

```powershell
python main.py --health-check
```

Expected output:
```
✓ Database connection successful
```

---

## ✓ You're Ready!

All tables are created with:
- ✓ Vector embeddings (pgvector)
- ✓ Full-text search indexes
- ✓ Audit trail tables
- ✓ Lineage tracking

---

## Troubleshooting

### psql command not found
```powershell
$env:Path += ";C:\Program Files\PostgreSQL\16\bin"
psql --version
```

### pgvector extension not found
1. Install from: https://github.com/pgvector/pgvector/releases
2. Extract to: `C:\Program Files\PostgreSQL\16\share\extension\`
3. Restart PostgreSQL service

### PostgreSQL service not running
```powershell
# In PowerShell as Admin:
Get-Service | grep postgres  # Find service name
Start-Service postgresql-x64-16
```

### Connection refused
```powershell
# Check if PostgreSQL is listening
netstat -an | findstr 5432
```

### Wrong password
Update `.env` and retry:
```powershell
python main.py --health-check
```

---

## Running for First Time

```powershell
cd c:\AI_Workspace\aml_agentic_rag

# 1. Install Python requirements
pip install -r requirements.txt

# 2. Create .env from template
cp .env.example .env
# Edit .env with your database password

# 3. Initialize database
python main.py --init-db

# 4. Verify connection
python main.py --health-check

# 5. All done!
```

---

**Need help?** Run the helper script:
```powershell
python POSTGRES_SETUP.py
```
