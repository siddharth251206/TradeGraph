# New Machine Installation & Setup Guide

This guide provides complete, step-by-step instructions for cloning, installing dependencies, configuring the environment, seeding the database, and running the **B2B Content Licensing Recommendation Engine** on a fresh machine.

---

## 1. System Prerequisites

Before starting, ensure the following software is installed on your operating system:

| Dependency | Required Version | Purpose |
|---|---|---|
| **Python** | `3.11` or `3.12` | Backend FastAPI application and recommendation engine |
| **Node.js & npm** | Node `18.0+` (LTS recommended) & npm `9.0+` | Frontend Next.js 16 web application |
| **PostgreSQL** | `14.0` or higher (or Docker) | Relational database holding titles, rights units, and demand data |
| **Git** | Any modern version | Source code version control |
| **C++ Build Tools** | Visual Studio Build Tools (Windows) / `build-essential` (Linux) / Xcode CLI (macOS) | Required by C-extensions (`pyroaring`, `psycopg2`) if binary wheels are not cached |

---

## 2. Step 1: Clone the Codebase

```bash
git clone https://github.com/siddharth251206/b2b-recommendation-engine.git
cd b2b-recommendation-engine
```

---

## 3. Step 2: Python Virtual Environment Setup

Always use a dedicated virtual environment to prevent package version conflicts.

### Windows (PowerShell):
```powershell
# Create virtual environment
python -m venv .venv

# If script execution is restricted on Windows, allow it for this session:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process

# Activate virtual environment
.\.venv\Scripts\Activate.ps1
```

### macOS / Linux (Bash or Zsh):
```bash
# Create virtual environment
python3 -m venv .venv

# Activate virtual environment
source .venv/bin/activate
```

---

## 4. Step 3: Install Backend Dependencies

Upgrade `pip` and install the package dependencies:

```bash
pip install --upgrade pip

# Option A: Editable install with development tools (Recommended)
pip install -e ".[dev]"

# Option B: Standard requirements.txt install
pip install -r requirements.txt
```

> [!NOTE]
> If `pyroaring` or `psycopg2-binary` fails to compile, ensure you have C++ compiler tools installed (`build-essential` on Ubuntu/Debian, or Visual Studio C++ Build Tools on Windows).

---

## 5. Step 4: Install Frontend Dependencies

Navigate to the `ui/` directory and install the Node.js packages:

```bash
cd ui
npm install
cd ..
```

---

## 6. Step 5: Database Setup (PostgreSQL)

You can run PostgreSQL locally or via Docker.

### Option A: Local PostgreSQL Service (Recommended)

1. Ensure PostgreSQL is running on `localhost:5432`.
2. Connect to PostgreSQL and create the application database:

```bash
# Windows / Linux / macOS (replace username if not postgres)
psql -U postgres -c "CREATE DATABASE b2b_recommendation_db;"
```

### Option B: Docker Compose (Alternative)

If you prefer containerized PostgreSQL and Redis:

```bash
# Starts PostgreSQL (pgvector) and Redis in the background
docker compose up -d db redis
```
*(Note: Docker compose maps port `5432` to the host with default database `rec_engine`).*

---

## 7. Step 6: Configure Environment Variables (`.env`)

Create a `.env` file in the root directory of the project:

```bash
# Copy example configuration
cp infrastructure/.env.example .env
```

Or manually create `.env` in the project root with the following content:

```ini
# =============================================================================
# Database Configuration
# =============================================================================
# Format: postgresql://[user]:[password]@[host]:[port]/[database_name]
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/b2b_recommendation_db

# =============================================================================
# Stage 1: Buyer Intelligence (LLM Extraction)
# =============================================================================
# Cloud LLM (Gemini Recommended):
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key_here
LLM_MODEL=gemini-1.5-flash
BUYER_INTELLIGENCE_TIMEOUT_SECONDS=15
LLM_FIRST_EXTRACTION=true

# Alternative: Local Offline LLM (Ollama)
# LLM_PROVIDER=ollama
# LLM_BASE_URL=http://localhost:11434
# LLM_MODEL=llama3.1

# =============================================================================
# Telemetry & Diagnostics
# =============================================================================
ENABLE_ENGINE_DIAGNOSTICS=true
LOG_LEVEL=INFO
```

> [!TIP]
> If you do not provide a `GEMINI_API_KEY`, the engine will automatically fall back to its internal deterministic rule-based NLP parser without crashing.

---

## 8. Step 7: Database Seeding & Data Ingestion

The engine requires active catalog titles, ColBERT multi-vector embeddings, commercial rights units, demand signals, and buyer profiles. Run these scripts in order:

```bash
# 1. Populate active titles & precompute ColBERT embeddings (426 titles)
python -m src.scripts.enrich_titles_with_real_data

# 2. Populate comprehensive rights matrix (8,520 rights units across 5 territories & 4 platforms)
python -m src.scripts.populate_comprehensive_rights

# 3. Ingest multi-source demand velocity signals (streaming ranks, box office, social metrics)
python -m src.scripts.ingest_real_demand

# 4. Seed buyer accounts & historical acquisition transactions
python -m src.scripts.seed_buyer_accounts
```

### Validation of Data Ingestion:
After running the scripts above, you should have:
- **426 Titles** in the `titles` table with precomputed 96-dim token embeddings.
- **8,520 Rights Units** in `rights_units` with matching `rights_availability` records.
- **Demand features** in `demand_features` for US, CA, GB, IN, and AE.
- **14 Buyer Accounts** and historical transactions in `buyer_accounts`.

---

## 9. Step 8: Start the Application

Open two terminal windows:

### Terminal 1: Start FastAPI Backend
```bash
# Ensure your virtual environment is active (.venv)
uvicorn src.api.main:app --reload --port 8000
```
- API Docs (Swagger UI): [http://localhost:8000/docs](http://localhost:8000/docs)
- API Health/Readiness: [http://localhost:8000/ready](http://localhost:8000/ready)

### Terminal 2: Start Next.js Frontend
```bash
cd ui
npm run dev
```
- Interactive Seller Dashboard: [http://localhost:3000](http://localhost:3000)

---

## 10. Step 9: Verify Everything Works

Run the test suite to verify end-to-end functionality:

```bash
# Run pipeline invariant tests
python -m pytest tests/test_pipeline.py tests/test_pipeline_invariants.py -v

# Run rights intelligence tests
python -m pytest tests/test_rights_intelligence.py tests/test_canonical_rights_type.py -v
```

---

## 11. Troubleshooting Common Installation Issues

### 1. `ModuleNotFoundError: No module named 'src'`
**Cause:** Python is run without the project root in `sys.path`.  
**Fix:** Always run scripts and tests as modules from the root folder:
```bash
python -m src.scripts.<script_name>
python -m pytest tests/
```

### 2. SentenceTransformers / HuggingFace Offline Warning
**Cause:** The application sets `HF_HUB_OFFLINE=1` in production to prevent unexpected model downloads during live recommendation requests.  
**Fix:** On the first run, ensure the ColBERT model (`answerdotai/answerai-colbert-small-v1` or `all-MiniLM-L6-v2`) is downloaded by running `enrich_titles_with_real_data.py`. If you need to download models online once:
```bash
# Temporarily allow online downloading for the first embedding generation
set HF_HUB_OFFLINE=0   # Windows
export HF_HUB_OFFLINE=0 # Linux / macOS
python -m src.scripts.enrich_titles_with_real_data
```

### 3. Database Connection Refused (`psycopg2.OperationalError: could not connect to server`)
**Cause:** PostgreSQL service is stopped or running on a different port.  
**Fix:** 
- Check if PostgreSQL service is running in Windows Services or `systemctl status postgresql` on Linux.
- Verify credentials in `.env` match your local PostgreSQL setup.

### 4. Next.js Port 3000 In Use
**Cause:** Another application is already using port 3000.  
**Fix:** Next.js will automatically ask to run on port 3001, or you can specify:
```bash
npm run dev -- -p 3005
```

---

## 12. Complete Documentation Reference

For deeper architectural, mathematical, and schema details, refer to the handover documentation:
- [Overview & Sitemap](file:///docs/handover/HANDOVER_README.md)
- [System Architecture](file:///docs/handover/SYSTEM_ARCHITECTURE.md)
- [Mathematical Algorithms & Scoring](file:///docs/handover/ENGINE_ALGORITHMS.md)
- [Database Schema & Data Lineage](file:///docs/handover/DATABASE_SCHEMA_AND_LINEAGE.md)
- [API & UI Contracts](file:///docs/handover/API_AND_UI.md)
- [Operations & Debugging Runbook](file:///docs/handover/OPERATIONS_AND_DEBUGGING.md)
