# B2B Content Licensing Recommendation Engine — Claude Context

## What This Is

A backend recommendation engine for B2B content licensing deals. Sellers use it to recommend films/series to buyers based on rights availability, budget, demand, and content preferences. No frontend (React UI exists separately in `ui/`).

## Stack

- **Python 3.11+**, FastAPI, SQLAlchemy 2.x (sync), PostgreSQL (pgvector), Redis
- **DB**: `postgresql://rec_user:changeme@localhost:5432/rec_engine` (Docker: `docker-compose up db redis`)
- **Run API**: `uvicorn src.api.main:app --reload` (port 8000)
- **Tests**: `python -m pytest tests/ -v` — tests are slow (~50s), they hit the live DB
- **Migrations**: `alembic upgrade head`

## Pipeline Architecture (Stages 2–6)

```
StructuredBrief (Stage 1: LLM extraction)
  → [Stage 2] RightsIntelligenceService  → EligibleUniverse (title_ids)
  → [Stage 3] ContentProfile / embeddings → semantic_match scores
  → [Stage 4] Scoring                    → Candidate list (all sub-scores)
  → [Stage 5] Slate construction         → ranked Slate
  → [Stage 6] Explainer                  → per-candidate explanations
```

**Canonical data types** (do not mix):
- `StructuredBrief` (`src/engine/brief.py`) — single source of truth for a buyer request
- `Candidate` (`src/engine/types.py`) — accumulates scores through stages 3–5
- `RightsUnit` + `RightsAvailability` — canonical rights tables (NOT `rights_records`, which is deprecated)
- `DemandSignal` → `DemandFeature` → `DemandFeatureRow` — demand lineage

## Key Source Files

| Concern | File |
|---|---|
| Pipeline orchestration | `src/engine/pipeline.py` |
| Rights resolution logic | `src/engine/rights_intelligence.py` |
| Rights timing (pure fn) | `src/engine/rights_domain.py` |
| Scoring functions | `src/engine/stage4_demand_intelligence.py` |
| Demand loading | `src/engine/demand_features.py` |
| Explainability | `src/engine/explainer.py` |
| DB models | `src/db/models.py` |
| Ingest scripts | `src/scripts/ingest_*.py` |
| Config/weights | `src/config/scoring_weights.yaml` |

## Audit Status (authoritative: `data_lineage_audit.md`)

**Closed (correctness / truthfulness / hard-gate — verified in code):**
- **P0-1 Price/Budget** ✅ — currency-safe budget_fit; fail-closed on currency mismatch.
- **P0-2 Demand** ✅ — GLOBAL demand never presented as territory-specific (`explainer.py` gates on `is_territory_specific` in both `generate_explanations` and `generate_headline`).
- **P0-3 Exclusivity** ✅ — `brief.exclusivity == EXCLUSIVE` filters `RightsUnit.exclusivity == True` in `rights_intelligence.py::evaluate`.
- **P0-4 Platform/rights_type** ✅ — `brief.platform` → `RightsTypeLookup`; unknown ⇒ `WRONG_PLATFORM` fail-close; else filters `RightsUnit.rights_type_id`.
- **P0-5 Semantic fallback** ✅ — matrix-empty-but-model-loaded now routes to fallback (`_semantic_fallback=True`); never labelled a real match.
- **P1-1 BuyerBrief** ✅ — lossy `BuyerBrief` removed; Stage 5 consumes `StructuredBrief` directly (no field drop).
- **P1-2 Holdback** ✅ — provenance-only; does not affect eligibility.
- **P2-5 Rights language provenance** ✅ — `RightsUnit.language` carried through `RightsProxy → RightsEvaluation.rights_language → Candidate.rights_language` (additive; no hard language filter).
- **P3-3 Scoring weights drift** ✅ — API fallback uses `ScoringConfig(yaml_path=None)` whose built-in defaults mirror `scoring_weights.yaml` exactly (no missing keys, no crash).
- **P3-4 Rights-timing magic strings** ✅ — producer + all consumers use `RightsTimingStatus.*.value` (single source of truth).
- **P3-5 Dead code** ✅ — broken/unused `stage4::score_candidates()` deleted (scoring is inline in `pipeline.py`).

**Deferred — optimization/future-iteration only, NOT correctness or truthfulness gaps (do not touch unless asked):**
- P2-1/P2-3/P2-4/P2-6/P2-7, P1-4, P4-1..P4-5: scoring-signal enrichment / ranking tuning — unverifiable without the live DB and out of the fail-closed scope.
- P3-2 (physical drop of deprecated `rights_records`): needs an ops migration + schema drop; deferred to avoid risky irreversible change.

## Hard Rules

1. **Fail closed**: unknown/ambiguous rights → exclude title, record reason. Never assume available.
2. No `git checkout/revert`. No silent schema changes.
3. `rights_records` is deprecated — do not add logic to it. Use `rights_units` + `rights_availability`.
4. **Demand territory is strict** — never assign a demand signal to the wrong title; unresolved titles must be skipped and logged.
5. **Currency mismatch = fail closed** — do not compare prices in different currencies.
6. `RightsProxy` is an inner class inside `RightsIntelligenceService.evaluate()`. Any new `RightsUnit` column must be added to `RightsProxy.__init__` first.
7. Tests hit a live DB — run `docker-compose up db redis -d` before running the test suite.

## Common Gotchas

- `holdback_days` is a **provenance/metadata field only** — does NOT override `valid_from`/`valid_to` for eligibility.
- `demand_velocity` neutral fallback is `0.5` (not 0). `demand_is_fallback=True` when no real data.
- `Candidate.price` comes from `RightsEvaluation.price` → `RightsUnit.price`. `ContentProfile.price` is always None (Title has no price column).
- Scoring runs **inline in `pipeline.py`** (Stage 4 helpers in `stage4_demand_intelligence.py` are pure per-factor functions called from the pipeline; there is no batch `score_candidates()` — it was dead code and has been removed).
- Stage 5 (`build_slate`) consumes `StructuredBrief` directly — the old lossy `BuyerBrief` copy is gone. New `StructuredBrief` fields flow through without a manual copy step.

## Live DB State

- 255 active titles (200 with embeddings, 55 without)
- 632 rights_units, 630 rights_availability rows
- 626 demand_signals, 194 demand_features (real data, 28/30 titles covered)
- 46 buyer_accounts / buyer_profiles

# FINAL UI RULES

The old HTML UIs are deprecated.

CURRENT UI:
Next.js seller application.

DO NOT EDIT:
seller_panel.html
verification_panel.html
legacy UI templates
unless explicitly required for backend/API compatibility.

RecommendationPipeline is the single source of truth.

UI renders backend evidence.
UI does not implement recommendation logic.

Current input modes:
1. Transcript → Stage 1 → StructuredBrief → Pipeline
2. StructuredBrief → Pipeline (development/testing bypass)

CEO priority:
Seller needs to understand:
WHY THIS
WHY NOT
HOW TO PITCH IT
WHAT TO DISCLOSE

Forensic evidence must be available without cluttering the seller experience.

CEO-provided data is authoritative.
Never modify DB data to improve UI results.


CURRENT CANONICAL RUNTIME ARCHITECTURE

Input
├── Transcript
│      ↓
│   Stage 1 LLM extraction
│      ↓
│   StructuredBrief
│
└── StructuredBrief directly
       ↓
       └── Stage 1 bypass (dev/testing)

StructuredBrief
      ↓
Stage 2 — Rights Intelligence
      │
      ├── territories
      ├── platforms
      ├── rights_type_lookup
      ├── rights_units          ← CANONICAL
      └── rights_availability   ← CANONICAL
      ↓
EligibleUniverse / RightsEvaluation
      ↓
Stage 3 — Content Intelligence
      │
      └── titles
           ├── genres
           ├── release_year
           ├── synopsis
           ├── cast
           ├── localization
           └── embeddings
      ↓
Candidate
      ↓
Stage 4 — Demand / Constraint Scoring
      │
      ├── demand_features
      ├── buyer profile/history (when enabled)
      ├── semantic score
      ├── talent
      ├── language
      ├── genre
      └── budget
      ↓
Stage 5 — Slate / Bundle
      │
      ├── max_titles
      ├── HARD_CAP
      ├── bundle strategy
      ├── diversity
      └── slate roles
      ↓
Stage 6 — Explainability
      │
      ├── WHY THIS
      ├── WHY NOT / rejection telemetry
      ├── HOW TO PITCH
      └── WHAT TO DISCLOSE
      ↓
API Response
      ↓
Seller Next.js UI

IMPORTANT LEGACY / UNWIRED COMPONENTS

rights_records
    → DEPRECATED. Never use for runtime inference.

Redis rights bitmaps / RightsFilter
    → EXISTS but currently NOT on runtime RecommendationPipeline path.

RightsEvaluationLog
    → AUDIT INFRASTRUCTURE EXISTS but currently UNWIRED
      from RecommendationPipeline.

rights_audit_log
    → ETL/change-history infrastructure, not recommendation inference.

demand_signals
    → RAW signal ingestion source; not queried directly by inference.

RecommendationRequest / RecommendationResult
    → persistence/API layer, not the core inference calculation.

RecommendationFeedback
    → downstream feedback capture; does not alter current recommendation
      during inference.