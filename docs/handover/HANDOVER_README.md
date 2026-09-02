# B2B Content Licensing Recommendation Engine — Engineering Handover

## 1. Executive Summary

The **B2B Content Licensing Recommendation Engine** is an enterprise-grade, deterministic decision-support platform designed for international film sales agents and distributors. When an international buyer (e.g., streaming service, broadcaster, or theatrical exhibitor) submits an acquisition brief or conversational transcript, the engine automatically:

1. **Extracts Structured Commercial Intent** via LLM-First NLP (with rule-based fallback) into a strictly typed `StructuredBrief`.
2. **Enforces Hard Commercial Rights Clearance** against a live 5-territory, 4-platform legal rights inventory (excluding sold, held back, or non-matching rights).
3. **Performs Multi-Vector Semantic Content Intelligence** using ColBERT token embeddings and cosine similarity to match content themes, subgenres, and reference titles.
4. **Calculates Multi-Source Demand Velocity** combining box office, streaming charts, social signals, and geographic fallbacks.
5. **Computes Deterministic Recommendation Scores** based on configurable multi-factor weights.
6. **Constructs Budget-Optimized Slates & Bundles** maximizing commercial value within hard or soft financial caps.
7. **Generates Evidence-Grounded Seller Pitches & Disclosures** providing salespeople with auditable "WHY THIS", "WHY NOT", and "HOW TO PITCH" bullet points without LLM hallucinations.

---

## 2. System Quick Reference

| Attribute | Value |
|---|---|
| **Active Catalog Size** | 426 Feature Films & Premier Productions |
| **Rights Database Inventory** | 8,520 Rights Units across 5 Territories (US, CA, GB, IN, AE) & 4 Platforms (Theatrical, SVOD, AVOD, Linear) |
| **Backend Framework** | FastAPI (Python 3.11+), SQLAlchemy 2.0, PostgreSQL |
| **Frontend Framework** | Next.js 16 (React 19, TypeScript, TailwindCSS v4) |
| **Semantic Embedding Engine** | `answerdotai/answerai-colbert-small-v1` (ColBERT MaxSim 96-dim token vectors) with Fallback |
| **Primary API Endpoint** | `POST /api/v1/recommend` |
| **Engine Response Time** | ~400ms – 1,200ms end-to-end |

---

## 3. High-Level Architecture Flow

```mermaid
flowchart TD
    A[Buyer Transcript / Text Brief] --> B[Stage 1: Buyer Intelligence]
    B --> C[StructuredBrief Contract]
    C --> D[Stage 2: Rights Intelligence]
    D --> E[Eligible Universe (Rights Cleared)]
    E --> F[Stage 3: Content Intelligence]
    F --> G[Semantic Candidates (ColBERT + Cosine)]
    G --> H[Stage 4: Demand Intelligence & Multi-Factor Scoring]
    H --> I[Scored & Ranked Candidates]
    I --> J[Stage 5: Slate & Bundle Optimizer]
    J --> K[Stage 6: Grounded Explainability Engine]
    K --> L[Seller Output & Interactive UI]
```

---

## 4. Documentation Suite Index

All 10 handover documentation files are located in this dedicated folder:

1. [HANDOVER_README.md](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/docs/handover/HANDOVER_README.md) — System overview, executive summary, quick reference, and index.
2. [SYSTEM_ARCHITECTURE.md](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/docs/handover/SYSTEM_ARCHITECTURE.md) — Deep-dive into all 6 stages of the recommendation pipeline with Mermaid architecture diagrams.
3. [ENGINE_ALGORITHMS.md](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/docs/handover/ENGINE_ALGORITHMS.md) — Exact mathematical formulas for embeddings, demand normalization, multi-factor scoring weights, and bundle optimization.
4. [DATABASE_SCHEMA_AND_LINEAGE.md](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/docs/handover/DATABASE_SCHEMA_AND_LINEAGE.md) — Complete 20+ table relational schema, data lineage mapping DB columns to pipeline consumers, and active vs. unused classification.
5. [API_AND_UI.md](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/docs/handover/API_AND_UI.md) — OpenAPI contracts, request/response JSON schemas, Next.js UI component tree, and SellerPitch rendering contracts.
6. [DATA_PIPELINES.md](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/docs/handover/DATA_PIPELINES.md) — Catalog ingestion, rights matrix generation, demand signals ETL, and data provenance.
7. [TESTING_AND_VALIDATION.md](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/docs/handover/TESTING_AND_VALIDATION.md) — Test architecture, 60+ pipeline invariant tests, adversarial scenarios, and known test gaps.
8. [OPERATIONS_AND_DEBUGGING.md](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/docs/handover/OPERATIONS_AND_DEBUGGING.md) — Local setup guide, environment configuration, runbooks, and troubleshooting trees.
9. [CHANGELOG_AND_KNOWN_LIMITATIONS.md](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/docs/handover/CHANGELOG_AND_KNOWN_LIMITATIONS.md) — Genuine system limitations, deprecated modules, and intentional architectural boundaries.
10. [ENGINE_HANDOVER.md](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/docs/handover/ENGINE_HANDOVER.md) — Master Handover Document containing the forensic implementation audit, truth table, and sign-off checklist.

---

## 5. Quick Start for New Developers

### Prerequisites
- Python 3.11+
- Node.js 18+ & npm
- PostgreSQL 14+ running on `localhost:5432` with database `b2b_recommendation_db`

### Step 1: Start Backend API Server
```powershell
cd c:\Users\shset\OneDrive\Desktop\MyProjects\recommendation_engine
uvicorn src.api.main:app --reload --port 8000
```

### Step 2: Start Frontend Application
```powershell
cd c:\Users\shset\OneDrive\Desktop\MyProjects\recommendation_engine\ui
npm run dev
```

### Step 3: Verify Health
- API Health: `http://localhost:8000/ready`
- Seller UI: `http://localhost:3000`
