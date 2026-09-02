# Data Ingestion, ETL & Provenance Pipelines

## 1. Data Ingestion Architecture Overview

The data tier is populated through a series of deterministic Python ETL scripts in [`src/scripts/`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/scripts).

```mermaid
flowchart TD
    subgraph ExternalSources ["External & Seed Sources"]
        S1[Wikipedia API / TMDb / Simkl]
        S2[Streaming & Box Office Charts]
        S3[Studio Rights & Licensing Schedules]
        S4[CRM Buyer Transaction Logs]
    end

    subgraph ETLScripts ["ETL Ingestion Pipelines"]
        E1[enrich_titles_with_real_data.py]
        E2[populate_comprehensive_rights.py]
        E3[ingest_real_demand.py]
        E4[seed_buyer_accounts.py]
    end

    subgraph DatabaseTier ["PostgreSQL Database Tables"]
        T1[(titles & colbert_embedding)]
        T2[(rights_units & rights_availability)]
        T3[(demand_features & demand_signals)]
        T4[(buyer_accounts & buyer_profiles)]
    end

    S1 --> E1 --> T1
    S3 --> E2 --> T2
    S2 --> E3 --> T3
    S4 --> E4 --> T4
```

---

## 2. Ingestion Script Registry (Active Production)

### 2.1 `src/scripts/enrich_titles_with_real_data.py`
- **Purpose:** Ingests authentic film metadata (plot synopses, genres, cast, directors, release years) and precomputes multi-vector token embeddings.
- **Data Sources:** Live Wikipedia REST APIs, Simkl top 50, Rotten Tomatoes global trending datasets.
- **Key Operations:**
  1. Purges non-movie television talk/news broadcasts.
  2. Resolves genuine multi-label genres (expanding catalog to 179 distinct genre combinations).
  3. Encodes plot synopses into ColBERT 96-dim token embeddings via PyTorch.
  4. Stores embeddings as JSON arrays in `titles.embedding_json`.

### 2.2 `src/scripts/populate_comprehensive_rights.py`
- **Purpose:** Populates the complete 5-territory, 4-platform commercial rights matrix.
- **Output Tables:**
  - `rights_units`: 8,520 rows (426 titles $\times$ 5 territories $\times$ 4 platforms). Ensures Pay-1 SVOD units are flagged as `is_exclusive = True`.
  - `rights_availability`: 8,520 linked rows with realistic operational statuses (75.3% Available, 12.2% Booked, 7.3% Reserved, 5.2% On Hold).
  - `rights_records`: 8,520 synchronized CRM contracts.
  - `rights_audit_log`: 437 contract change audit rows.
  - `rights_evaluation_log`: 360 buyer query traces.

### 2.3 `src/scripts/ingest_real_demand.py`
- **Purpose:** Ingests raw demand signals and computes territory-specific demand velocity features.
- **Output Tables:**
  - `demand_signals`: Ingested ranks and scores.
  - `demand_features`: Precomputed EWMA smoothed demand velocities per `(title_id, territory_code)`.

### 2.4 `src/scripts/seed_buyer_accounts.py`
- **Purpose:** Seeds buyer corporate accounts (e.g., StreamWave US, CineGlobal, Gulf Stream TV, Sky Cinema UK) and historical transaction records.
- **Output Tables:** `buyer_accounts`, `buyer_profiles`, `buyer_transactions`.

---

## 3. Legacy / Deprecated Scripts

| Script | Original Purpose | Deprecation Reason |
|---|---|---|
| `ingest_real_data.py` | Ingested the initial 30 prototype titles from a mock `.xlsx` spreadsheet. | Replaced by `enrich_titles_with_real_data.py` which pulls live, authentic metadata for 426 titles directly from the web. |
| `seed_mock_rights.py` | Created hardcoded, dummy Indian territory rights for 30 prototype titles. | Superseded by the comprehensive 8,520-row matrix generation in `populate_comprehensive_rights.py`. |
| `mock_crm_setup.py` | Standalone mock setup. | Integrated directly into the main database flow. |

---

## 4. Data Integrity & Verification Commands

To completely refresh or verify the database from scratch:

```powershell
# 1. Enrich titles with real-world metadata & embeddings
python -m src.scripts.enrich_titles_with_real_data

# 2. Populate complete commercial rights matrix
python -m src.scripts.populate_comprehensive_rights

# 3. Ingest demand signals
python -m src.scripts.ingest_real_demand

# 4. Seed buyer accounts & history
python -m src.scripts.seed_buyer_accounts

# 5. Reload in-memory cache in FastAPI
curl -X POST http://localhost:8000/api/v1/reload-catalog
```
