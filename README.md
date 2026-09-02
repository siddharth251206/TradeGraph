# B2B Content Licensing Recommendation Engine

An enterprise-grade, deterministic content discovery and package optimization platform for global film licensing. The engine converts unstructured buyer acquisition briefs into legally cleared, commercially priced, and revenue-optimized multi-title film slates.

---

## 🚀 Quick Links & Documentation

- 📦 **[New Machine Installation Guide](INSTALLATION_GUIDE.md)** — Step-by-step setup for fresh environments (PostgreSQL, Python, Node.js, data seeding).
- 📚 **[Engineering Handover Documentation Suite](docs/handover/HANDOVER_README.md)** — Exhaustive 10-document technical specifications, mathematical scoring models, DB schema lineage, and runbooks.
- 🏗️ **[System Architecture](docs/handover/SYSTEM_ARCHITECTURE.md)** — Stage-by-stage pipeline breakdown and data flow.
- 📐 **[Engine Algorithms](docs/handover/ENGINE_ALGORITHMS.md)** — Mathematical formulations for ColBERT MaxSim, scoring weights, and knapsack optimization.
- 🗄️ **[Database Schema & Lineage](docs/handover/DATABASE_SCHEMA_AND_LINEAGE.md)** — Complete 20+ table relational mapping and column-level decision lineage.

---

## ⚡ Quick Start

### 1. Prerequisites
- Python 3.11+
- Node.js 18+ & npm
- PostgreSQL 14+ running on `localhost:5432` with database `b2b_recommendation_db`

### 2. Backend Setup
```bash
# Create & activate virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp infrastructure/.env.example .env

# Seed catalog, ColBERT embeddings, 8,520 rights units, demand, and buyers
python -m src.scripts.enrich_titles_with_real_data
python -m src.scripts.populate_comprehensive_rights
python -m src.scripts.ingest_real_demand
python -m src.scripts.seed_buyer_accounts

# Start FastAPI server
uvicorn src.api.main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd ui
npm install
npm run dev
```

### 4. Access Points
- **Seller Dashboard UI:** [http://localhost:3000](http://localhost:3000)
- **FastAPI Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **API Readiness Check:** [http://localhost:8000/ready](http://localhost:8000/ready)

---

## 🧪 Running Tests

```bash
# Run core test suite
python -m pytest tests/test_pipeline.py -v
```

For complete instructions, refer to **[INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md)**.