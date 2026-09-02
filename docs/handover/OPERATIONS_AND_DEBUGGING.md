# Operations, Deployment & Debugging Runbook

## 1. Local Environment Setup

### 1.1 Prerequisites
- **Python:** 3.11 or higher
- **Node.js:** 18.0+ & npm 9.0+
- **Database:** PostgreSQL 14+ running on `localhost:5432`

---

### 1.2 Environment Configuration (`.env`)

Create a `.env` file in the project root:

```ini
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/b2b_recommendation_db
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key_here
LLM_BASE_URL=http://localhost:11434
LLM_MODEL=gemini-1.5-flash
BUYER_INTELLIGENCE_TIMEOUT_SECONDS=15
ENABLE_ENGINE_DIAGNOSTICS=true
LLM_FIRST_EXTRACTION=true
```

---

### 1.3 Database Initialization

```powershell
# Create database in PostgreSQL
psql -U postgres -c "CREATE DATABASE b2b_recommendation_db;"

# Populate metadata, ColBERT embeddings, and full commercial rights matrix
python -m src.scripts.enrich_titles_with_real_data
python -m src.scripts.populate_comprehensive_rights
python -m src.scripts.ingest_real_demand
python -m src.scripts.seed_buyer_accounts
```

---

### 1.4 Starting the Servers

#### Terminal 1: FastAPI Backend
```powershell
cd c:\Users\shset\OneDrive\Desktop\MyProjects\recommendation_engine
uvicorn src.api.main:app --reload --port 8000
```

#### Terminal 2: Next.js Seller UI
```powershell
cd c:\Users\shset\OneDrive\Desktop\MyProjects\recommendation_engine\ui
npm run dev
```

---

## 2. Configuration Management

### 2.1 Scoring Weights (`src/config/scoring_weights.yaml`)
To adjust the importance of content vs. commercial signals:
- `tier_weights.relevance` (default: `0.65`): Controls how much weight is given to genre, synopsis semantics, and talent.
- `tier_weights.commercial` (default: `0.35`): Controls demand velocity, star power, and buyer history tie-breaking.
- `thresholds.semantic_match.min_score` (default: `0.20`): Floor score below which titles are discarded as irrelevant.

### 2.2 System Settings (`src/config/settings.py`)
- `llm_provider`: Options: `"gemini"`, `"ollama"`, `"omniroute"`, `"rule_based"`.
- `buyer_intelligence_timeout_seconds`: Timeout before falling back to rule-based NLP (default: `15`s).

---

## 3. Diagnostic & Troubleshooting Trees

### Issue 1: Engine Returns 0 Recommendations (`slate: []`)
**Troubleshooting Tree:**
1. Check `slate_empty_reason` in the API response JSON.
2. If reason is `"No titles passed rights clearance for territory=X, platform=Y"`:
   - Check if the requested territory is in the database (`US`, `CA`, `GB`, `IN`, `AE`).
   - Check if `exclusivity == EXCLUSIVE` was requested on non-exclusive inventory.
3. If reason is `"Candidates were scored but none met minimum score"`:
   - Check if `brief.genres` has zero overlap with catalog inventory.
   - Note: The engine now gracefully falls back if requested talent is not found. An empty slate is usually caused by an extremely low `budget_max` or conflicting constraints (e.g., impossible release year combinations).
   - Run `python -m src.scripts.populate_comprehensive_rights` to verify 8,520 rights units are present.

### Issue 2: LLM Provider Times Out / Returns 503
**Solution:**
The engine automatically triggers the emergency fallback (`rule_based_fallback`), ensuring recommendation requests complete in under 500ms without crashing. To use an external LLM, set `GEMINI_API_KEY` in `.env`.

### Issue 3: In-Memory Index Not Reflecting Database Updates
**Solution:**
Trigger an in-memory reload without restarting FastAPI:
```powershell
curl -X POST http://localhost:8000/api/v1/reload-catalog
```
