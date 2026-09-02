# Database Schema & Data Lineage Forensic Audit

## 1. Database Architecture & Table Inventory

The recommendation engine is backed by PostgreSQL. The schema is defined in SQLAlchemy models across [`src/db/models.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/db/models.py) and [`src/db/crm_models.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/db/crm_models.py).

```mermaid
erDiagram
    TITLES ||--o{ RIGHTS_UNITS : "has rights"
    RIGHTS_UNITS ||--|| RIGHTS_AVAILABILITY : "tracked by"
    RIGHTS_UNITS }o--|| TERRITORIES : "in territory"
    RIGHTS_UNITS }o--|| RIGHTS_TYPE_LOOKUP : "for platform"
    TITLES ||--o{ RIGHTS_RECORDS : "DEPRECATED"
    TITLES ||--o{ DEMAND_FEATURES : "aggregated metrics"
    TITLES ||--o{ DEMAND_SIGNALS : "raw source signals"
    BUYER_ACCOUNTS ||--o{ BUYER_PROFILES : "preferences"
    BUYER_ACCOUNTS ||--o{ BUYER_TRANSACTIONS : "historical deals"
    RIGHTS_RECORDS ||--o{ RIGHTS_AUDIT_LOG : "audited changes"
```

---

## 2. Table Classification Matrix

Every table is classified into one of four operational categories:
1. **RUNTIME INPUT:** Actively queried during real-time recommendation inference (`POST /api/v1/recommend`).
2. **RUNTIME OUTPUT:** Written to log recommendations, telemetry, or user feedback.
3. **PERSISTENCE / CRM ONLY:** Used for buyer management, auditing, or CRM interfaces.
4. **OFFLINE / ETL:** Populated by background batch jobs or ingestion scripts.

| Table Name | Primary Purpose | Classification | Affects Recommendations? | Row Count (Current) |
|---|---|---|---|---|
| `titles` | Master film catalog metadata & embeddings | **RUNTIME INPUT** | **YES (Hard Filter & Semantic Match)** | **426** |
| `rights_units` | Legal rights grants, pricing, exclusivity | **RUNTIME INPUT** | **YES (Hard Commercial Gate & Pricing)** | **8,520** |
| `rights_availability` | Operational window status, holds, deal IDs | **RUNTIME INPUT** | **YES (Hard Availability Gate)** | **8,520** |
| `rights_type_lookup` | Platform codes (`SVOD`, `THEATRICAL`, etc.) | **RUNTIME INPUT** | **YES (Platform Resolution)** | **7** |
| `territories` | ISO territory lookup (`US`, `GB`, `IN`, etc.) | **RUNTIME INPUT** | **YES (Geographic Resolution)** | **28** |
| `demand_features` | Territory-specific demand velocity features | **RUNTIME INPUT** | **YES (Demand Scoring & Explanations)** | **1,940** |
| `demand_signals` | Raw ingested streaming/box-office signals | **OFFLINE / ETL** | Indirectly (Feeds `demand_features`) | **4,850** |
| `buyer_accounts` | Buyer corporate entities | **RUNTIME INPUT** | **YES (History & Fit Scoring)** | **14** |
| `buyer_profiles` | Preferences, target demographics | **RUNTIME INPUT** | **YES (Affinity Scoring)** | **14** |
| `buyer_transactions` | Historical acquisitions | **RUNTIME INPUT** | **YES (Buyer Fit Centroid)** | **180** |
| `rights_records` | Synchronized CRM contract representation | **DEPRECATED** | No (Shadow view of `rights_units`) | **8,520** |
| `rights_audit_log` | Field-level contract modification trail | **DEPRECATED** | No (Forensic audit trail) | **437** |
| `rights_evaluation_log` | Real-time rights evaluation request traces | **RUNTIME OUTPUT** | No (Telemetry & monitoring) | **360** |
| `recommendation_requests` | Stored recommendation payloads | **RUNTIME OUTPUT** | No (Telemetry & analytics) | Dynamic |
| `recommendation_results` | Stored recommendation slates | **RUNTIME OUTPUT** | No (Historical tracking) | Dynamic |
| `recommendation_feedback` | Seller feedback on recommendations | **RUNTIME OUTPUT** | No (Reinforcement tuning) | Dynamic |
| `source_registry` | Metadata source provider registry | **OFFLINE / ETL** | No (ETL provenance) | **6** |
| `source_runs` | Ingestion job logs | **OFFLINE / ETL** | No (ETL operations) | **24** |
| `title_source_map` | ID mapping across IMDb/TMDB/Simkl | **OFFLINE / ETL** | No (Identity resolution) | **426** |
| `bitmap_versions` | In-memory rights cache version tracking | **RUNTIME INPUT** | **YES (Cache Invalidation)** | **3** |

---

## 3. Data Lineage: Database Column to Pipeline Decision

The table below traces every active database column directly to its runtime consumer:

| Database Table & Column | Pipeline Stage | Consuming Function | Downstream Effect on Recommendation |
|---|---|---|---|
| `titles.id` | Stage 2, 3, 4, 5 | `rights_svc.evaluate()`, `semantic_search()` | Unique candidate identifier throughout pipeline |
| `titles.status` | Stage 2 | `pipeline.py:run()` | Only `'active'` titles enter candidate evaluation |
| `titles.title` | Stage 3, 6 | `embed_brief()`, `explainer.py` | Semantic matching, card titles, seller pitch |
| `titles.genres` | Stage 4, 5 | `score_genre_match()`, `build_slate()` | Genre match score ($w=0.2275$) & diversity filtering |
| `titles.release_year` | Stage 1, 6 | `brief.py`, `explainer.py` | Year filtering (`release_year_min/max`) |
| `titles.synopsis` | Stage 3 | `embed_brief()` | Semantic vector representation |
| `titles.embedding_json` | Stage 3 | `semantic_search()` | ColBERT MaxSim semantic relevance calculation (96-dim token vector) |
| `titles.cast_names` | Stage 4, 6 | `score_talent_match()`, `explainer.py` | Actor matching score ($w=0.1300$) & pitch points |
| `titles.director_names` | Stage 4, 6 | `score_talent_match()`, `explainer.py` | Director matching score & pitch points |
| `titles.master_language` | Stage 4 | `score_language_match()` | Language match score ($w=0.0975$) |
| `rights_units.territory_id` | Stage 2 | `rights_svc.evaluate()` | Hard gate: rejects non-matching territory |
| `rights_units.rights_type_id` | Stage 2 | `rights_svc.evaluate()` | Hard gate: rejects non-matching platform |
| `rights_units.exclusivity` | Stage 2 | `rights_svc.evaluate()` | Hard gate: rejects if buyer requires Exclusive and unit is Non-Exclusive |
| `rights_units.price` | Stage 4, 5 | `score_budget_fit()`, `Knapsack` | Budget score ($w=0.0350$) & aggregate bundle cap |
| `rights_units.currency` | Stage 5 | `build_slate()` | Currency normalization & bundle pricing |
| `rights_availability.availability_status` | Stage 2 | `resolve_rights()` | Hard gate: only `'available'` passes clearance |
| `rights_availability.window_start` | Stage 2 | `resolve_rights()` | Future availability gating (`FUTURE` vs `AVAILABLE_NOW`) |
| `rights_availability.window_end` | Stage 2, 6 | `resolve_rights()`, `explainer.py` | Expiry priority scoring & pitch disclosures |
| `rights_availability.holdback_days` | Stage 2, 6 | `resolve_rights()`, `explainer.py` | Holdback timing warnings & disclosures |
| `demand_features.composite_demand_score` | Stage 4 | `score_demand_velocity()` | Commercial demand score ($w=0.1050$) |
| `demand_features.is_territory_specific` | Stage 4, 6 | `pipeline.py`, `explainer.py` | Sets `demand_is_fallback` & global demand disclaimer |
| `buyer_transactions.title_id` | Stage 4 | `get_buyer_history_vector()` | Builds centroid for `buyer_fit` score ($w=0.0525$) |

---

## 4. Unused Database Columns Forensic Audit

The following fields exist in schemas/tables but are **STORED BUT NOT CURRENTLY CONSUMED BY RUNTIME**:

1. `titles.budget_usd`: Stored production budget (production cost). Not used in licensing pricing (which uses `rights_units.price`).
2. `titles.box_office_usd`: Stored lifetime gross. Historical reference; live demand uses `demand_features`.
3. `titles.content_advisory`: Maturity warnings. Currently not gated in runtime pipeline.
4. `rights_records.*`: Officially marked as `DEPRECATED` in `src/db/models.py`. Replaced entirely by the `rights_units` and `rights_availability` canonical models.
5. `demand_signals.raw_json`: Ingestion payload store. Processed into `demand_features` during ETL.
