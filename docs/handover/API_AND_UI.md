# API Contracts & Frontend User Interface Architecture

## 1. API Architecture Overview

The recommendation engine exposes a REST API via FastAPI at `http://localhost:8000`.

All endpoints are strictly validated using Pydantic v2 schemas located in [`src/api/schemas/recommend.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/api/schemas/recommend.py) and [`src/api/schemas/buyer_intelligence.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/api/schemas/buyer_intelligence.py).

---

## 2. Core API Endpoints

### 2.1 `POST /api/v1/recommend`
The primary inference endpoint for real-time buyer recommendation.

#### Request Body (`RecommendRequest`)
```json
{
  "brief_text": "We need exclusive SVOD horror and sci-fi thrillers for the US market from 2024-2026 with a $25M USD budget.",
  "buyer_account_id": 1,
  "include_buyer_history": true,
  "strict_territory_demand": false,
  "structured_brief_override": null,
  "territory": "US",
  "platform": "SVOD",
  "budget_max": 25000000.0,
  "budget_currency": "USD",
  "budget_type": "hard_budget_cap",
  "bundle_intent": true,
  "release_year_min": 2024,
  "release_year_max": 2026,
  "genres": ["Horror", "Sci-Fi", "Thriller"],
  "max_titles": 10,
  "include_exploration": true,
  "language": "en",
  "requested_talent": [],
  "positive_preferences": [],
  "negative_preferences": [],
  "content_preferences": "exclusive SVOD horror and sci-fi thrillers"
}
```

#### Response Body (`RecommendResponse`)
```json
{
  "request_id": "c7698efa-116a-4573-9149-225c6772053b",
  "buyer_account": {
    "id": 1,
    "name": "StreamWave US",
    "profile_mode": "STANDARD",
    "history_used": true
  },
  "bundle": {
    "rationale": "High-impact supernatural horror & sci-fi package anchored by Backrooms and Disclosure Day",
    "selection_mode": "VALUE_MAXIMIZED",
    "total_price": 24850000.0,
    "currency": "USD",
    "budget_cap": 25000000.0,
    "bundle_pitch": [
      "Top domestic demand velocity in the US territory",
      "Clean 24-month streaming window post-theatrical",
      "Direct thematic alignment with subscriber retention targets"
    ],
    "titles": [ ... ],
    "rejected_candidates": [ ... ]
  },
  "slate": [
    {
      "rank": 1,
      "title_id": 4566,
      "title": "Backrooms",
      "release_year": 2026,
      "genres": ["Horror", "Sci-Fi", "Mystery"],
      "slate_role": "ANCHOR",
      "final_score": 0.812,
      "score_breakdown": {
        "relevance_score": 0.835,
        "commercial_score": 0.770,
        "semantic_match": 0.84,
        "genre_match": 1.0,
        "demand_velocity": 0.78,
        "talent_match": 0.90,
        "star_power": 0.65,
        "asset_readiness": 1.0,
        "buyer_fit": 0.72,
        "budget_fit": 0.95,
        "language_match": 1.0
      },
      "price": 2474801.0,
      "currency": "USD",
      "rights_display_status": "Available now",
      "rights_exclusivity": true,
      "rights_territory": "US",
      "seller_pitch": {
        "why_this_title": "Prime supernatural horror anchor with massive viral domestic velocity.",
        "selling_points": [
          "Ranked in top 5% streaming demand in the United States.",
          "Directed by Kane Parsons with clean 24-month SVOD exclusivity.",
          "Ideal fit for late autumn Halloween campaign."
        ],
        "caveats": [
          "Theatrical release window closes 45 days prior to digital streaming date."
        ]
      },
      "factor_explanations": [
        {
          "factor": "Content Match",
          "score": 0.84,
          "label": "Strong Fit",
          "reason": "Direct thematic match to viral claustrophobic horror brief.",
          "details": {}
        }
      ]
    }
  ],
  "metadata": {
    "titles_after_rights_filter": 396,
    "titles_after_semantic_search": 50,
    "latency_ms": 782,
    "latency_breakdown": {
        "stage1_ms": 140,
        "stage2_ms": 110,
        "stage3_ms": 95,
        "stage4_ms": 320,
        "stage5_ms": 117
    },
    "rights_exclusions": [],
    "content_exclusions": [],
    "extraction_mode": "llm_first"
  },
  "warnings": [],
  "slate_empty_reason": null,
  "slate_fallback_warning": null
}
```

---

### 2.2 Other Endpoints

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/buyer-intelligence/extract` | Test Stage 1 extraction in isolation without running recommendation pipeline |
| `POST` | `/api/v1/recommend/auto` | Process automated recommendation triggers |
| `POST` | `/api/v1/reload-catalog` | Reloads in-memory ColBERT token embeddings and metadata from PostgreSQL |
| `GET` | `/api/v1/buyers` | Returns list of registered buyer accounts and historical acquisition summaries |
| `POST` | `/api/v1/feedback` | Ingests seller thumbs-up/down feedback on recommended titles |
| `GET` | `/health` | Liveness check (DB connection status) |
| `GET` | `/ready` | Readiness check (validates in-memory embedding model and index) |

---

## 3. Frontend Architecture (Next.js 14)

The seller user interface is built in React 18, Next.js 14, and TypeScript in the [`ui/`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/ui) directory.

```mermaid
graph TD
    Page[ui/src/app/page.tsx] --> InputPanel[BuyerRequestSummary.tsx]
    Page --> BriefEditor[StructuredBriefEditor.tsx]
    Page --> VerifyForm[HitLVerificationForm.tsx]
    Page --> BundleSec[BundleSection.tsx]
    BundleSec --> RecCard[RecommendationCard.tsx]
    Page --> WhyNotSec[WhyNotSection.tsx]
```

### 3.1 Key Components

1. **`BuyerRequestSummary.tsx`:**
   - Displays the initial parsed unstructured transcript summary and active territory/platform filters.
2. **`StructuredBriefEditor.tsx`:**
   - Visual representation of the Stage 1 output. Allows salespeople to override parsed parameters (`genres`, `budget_max`, `exclusivity`, `requested_talent`) before finalizing the query.
3. **`RecommendationCard.tsx`:**
   - Displays rank, title, release year, genres, badges (`ANCHOR`, `DIRECT_MATCH`, `FILLER`).
   - Renders formatted license pricing and rights clearance tags.
   - Shows factor explainability meters (Content Match, Market Demand, Talent Match, Budget Fit) driven by the `ScoreBreakdown` schema (`relevance_score`, `commercial_score`).
   - Renders the `SellerPitch` bullet points ("Why This Title", "Selling Points", "Caveats").
4. **`BundleSection.tsx`:**
   - Visualizes the aggregated slate commercial logic. Displays the total bundle pricing, budget caps, and strategic rationale generated by the Knapsack Optimizer.
5. **`WhyNotSection.tsx` (Heartbreakers):**
   - Displays close-miss candidates that were eliminated due to budget caps, rights holds, or score cutoffs (`rejected_candidates`). Answers the salesperson's *"Why didn't you recommend X?"* question.
6. **`HitLVerificationForm.tsx`:**
   - Human-in-the-Loop verification form for telemetry tracking and engine tuning feedback.
