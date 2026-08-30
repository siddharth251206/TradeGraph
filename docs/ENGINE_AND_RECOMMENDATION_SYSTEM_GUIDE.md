# ENGINE AND RECOMMENDATION SYSTEM GUIDE

## 1. EXECUTIVE OVERVIEW

**What happens when a seller asks the engine to recommend content for a buyer?**

The B2B Content Licensing Recommendation Engine deterministically transforms a buyer's conversational or structured intent into a commercially viable, legally eligible, and strategically optimized slate of titles.

The pipeline executes through six stages:

1. **Buyer Intelligence (Stage 1)**: 
   - *Input*: Natural language transcript or direct structured input.
   - *Output*: `StructuredBrief` (a rigid JSON contract).
   - *Purpose*: Translates fuzzy buyer intent into explicit constraints (territory, budget, genre, requested talent).

2. **Rights Intelligence (Stage 2)**:
   - *Input*: `StructuredBrief` + Initial Content Catalog.
   - *Output*: Universe of legally eligible candidates.
   - *Purpose*: Hard gate. Evaluates Postgres rights tables (`RightsUnit` + `RightsAvailability`) to eliminate titles that cannot be sold due to territory mismatch, platform blocks, or buyer ownership (`ALREADY_OWNED`).

3. **Content Intelligence (Stage 3)**:
   - *Input*: `StructuredBrief` + Eligible Candidates.
   - *Output*: Candidates enriched with semantic similarity.
   - *Purpose*: Uses `all-MiniLM-L6-v2` embeddings to mathematically blend the buyer's text intent (50%) with the embeddings of requested `similarity_titles` (50%), yielding a robust semantic search vector.

4. **Demand + Scoring (Stage 4)**:
   - *Input*: Semantic matches + Global/Territory Demand Data.
   - *Output*: Fully scored candidates.
   - *Purpose*: Applies deterministic YAML-configured weights (Semantic, Genre, Demand Velocity, Talent Match, Star Power, Asset Readiness, Budget, Buyer Fit) to yield a precise `final_score`.

5. **Slate / Bundle Optimization (Stage 5)**:
   - *Input*: Scored candidates.
   - *Output*: Final optimized Slate and Bundle.
   - *Purpose*: Applies business rules (max titles, genre diversity, ANY/ALL talent matching). If `bundle_intent=True`, uses a strategic knapsack optimizer maximizing a value function under the hard `budget_max` ceiling. Otherwise, falls back to greedy top-N.

6. **Explainability (Stage 6)**:
   - *Input*: The final Slate + Dropped candidates.
   - *Output*: `RecommendResponse` API JSON.
   - *Purpose*: Generates explicit, data-grounded text for the Seller UI (`WHY THIS`, `HOW TO PITCH`, `WHAT TO DISCLOSE`, `WHY NOT`), ensuring sales reps never pitch hallucinations.

---

## 2. TWO INPUT MODES

The engine gracefully handles both unstructured and structured inputs.

### A. Normal Buyer Transcript
```
Transcript -> LLM (Buyer Intelligence) -> StructuredBrief -> RecommendationPipeline
```
A buyer's conversational request is routed through a generative LLM strictly to extract constraints into a validated JSON schema.

### B. StructuredBrief Direct Input
```
StructuredBrief -> RecommendationPipeline
```
For API consumers, development, or UI-driven form modifications, the pipeline accepts a `StructuredBrief` directly, bypassing the LLM entirely.

*Example StructuredBrief:*
```json
{
  "territory": "IN",
  "platform": "SVOD",
  "budget_max": 200000.0,
  "budget_currency": "USD",
  "genres": ["Action", "Thriller"],
  "requested_talent": ["Shah Rukh Khan"],
  "similarity_titles": ["Pathaan"],
  "bundle_intent": true
}
```

---

## 3. STRUCTUREDBRIEF CONTRACT

| Field | Meaning | Source | Consumed By | Stage | Role | Effect | Visible? | Status |
|---|---|---|---|---|---|---|---|---|
| `territory` | Target market | Extracted/UI | `rights_intelligence` | 2 | Hard Gate | Drops non-licensed titles | Yes | Active |
| `platform` | SVOD, AVOD, etc. | Extracted/UI | `rights_intelligence` | 2 | Hard Gate | Drops invalid platforms | Yes | Active |
| `exclusivity` | Exclusive vs Non | Extracted/UI | `rights_intelligence` | 2 | Hard Gate | Drops conflicting rights | Yes | Active |
| `budget_max` | Maximum spend | Extracted/UI | `stage5`, `explainer` | 5, 6 | Hard Gate (Aggregate) | Caps bundle spend (`HARD_CAP`) | Yes | Active |
| `budget_currency` | Currency code | Extracted/UI | `stage5`, `explainer` | 5, 6 | Hard Gate | Excludes misaligned currencies | Yes | Active |
| `genres` | Desired genres | Extracted/UI | `stage4` | 4 | Soft Score | Increases `genre_match` score | Yes | Active |
| `negative_preferences` | Genres to avoid | Extracted/UI | `stage4` | 4 | Hard Gate | Explicitly drops candidates | Yes | Active |
| `requested_talent` | Required cast/crew | Extracted/UI | `stage4`, `stage5` | 4, 5 | Hard Gate | Drops candidates failing ANY/ALL | Yes | Active |
| `talent_match_type` | "ANY" or "ALL" | Extracted/UI | `stage5` | 5 | Ruleset | Defines strictness of talent gate | Yes | Active |
| `similarity_titles` | Reference titles | Extracted/UI | `stage3` | 3 | Semantic Blend | Shifts embedding search vector | Yes | Active |
| `semantic_intent` | Vibe / thematic text | Extracted/UI | `stage3` | 3 | Semantic Blend | Forms base embedding text | Yes | Active |
| `buyer_name` | Client name | Extracted/UI | `stage2`, `explainer` | 2, 6 | Hard Gate | Excludes `ALREADY_OWNED` titles | Yes | Active |
| `include_buyer_history` | Toggle buyer profile | UI (Seller only) | `stage4` | 4 | Soft Score | Toggles `buyer_fit` scoring | Yes | Active |
| `bundle_intent` | Requesting a slate | Extracted/UI | `stage5` | 5 | Ruleset | Toggles strategic knapsack mode | Yes | Active |
| `future_availability_ok` | Accept future dates | Extracted/UI | `stage2` | 2 | Ruleset | Softens active-rights window reqs | Yes | Active |
| `sublicensing_required` | B2B sub-license req | Extracted/UI | None | N/A | *Unused* | Intentionally deferred to Iteration 2 | No | Unwired |

---

## 4. STAGE 1: BUYER INTELLIGENCE

**The LLM interprets intent. The engine makes the commercial decision.**

Stage 1 uses an LLM exclusively for extraction, bounded by a strict Pydantic JSON schema.
- **What it does**: Parses fuzzy transcripts ("Looking for something like Pathaan for India SVOD with SRK") into deterministic parameters (`territory="IN"`, `platform="SVOD"`, `similarity_titles=["Pathaan"]`).
- **What it does NOT do**: It does not score titles, check rights, or query the database. It merely drafts the `StructuredBrief` contract.

---

## 5. STAGE 2: RIGHTS INTELLIGENCE

This is the ultimate **HARD GATE**. A title that fails Stage 2 cannot be saved by a perfect semantic or demand score.

**Canonical Runtime Tables**:
- `rights_units` (Defines the commercial unit: territory, platform, exclusivity, price)
- `rights_availability` (Defines timeframes: window start, window end, holdbacks)

**Exclusion Logic**:
- Checks `territory` and `platform`.
- Evaluates `valid_from` / `valid_to` against the current execution date.
- Factors in `future_availability_ok` to allow upcoming titles.
- Evaluates `buyer_name` against `buyer_licensee` / `reserved_for_deal_id` to enforce `ALREADY_OWNED` exclusions.

*Initial catalog -> rights evaluated -> excluded -> eligible universe.*

---

## 6. STAGE 3: CONTENT INTELLIGENCE

Enriches the eligible candidates mathematically using the `all-MiniLM-L6-v2` embedding model.

**Similarity Titles Algorithm (Exact Implementation):**
If a buyer asks for "high energy action" and provides `similarity_titles = ["Pathaan", "RRR"]`:
1. The engine retrieves the pre-computed DB embeddings for Pathaan and RRR.
2. It generates a text embedding for "high energy action".
3. The vectors are blended mathematically:
   `final_embedding = normalize(0.5 * text_embedding + 0.5 * average(reference_embeddings))`
4. This exact 50/50 semantic vector is dot-product compared against the catalog to produce the `semantic_match` score.

Unknown reference titles safely fall back to text-only embeddings without hallucination.

---

## 7. STAGE 4: DEMAND + SCORING

Candidates receive a `final_score` based on deterministic YAML weights (`v1.0`).

**Actual Formula Implemented:**
```math
final_score = 
    (0.15 * semantic_match)
  + (0.10 * genre_match)
  + (0.05 * language_match)
  + (0.20 * demand_velocity)
  + (0.10 * talent_match)
  + (0.15 * star_power)
  + (0.10 * asset_readiness)
  + (0.08 * buyer_fit)
  + (0.07 * budget_fit)
```

**Component Behavior:**
- **Demand Velocity**: Looks up exact `territory` demand in `demand_features`. If absent, gracefully falls back to `GLOBAL` demand, setting `demand_is_fallback=True`.
- **Talent Match**: Evaluates `requested_talent` against the candidate's `cast` and `directors`. Defaults to a neutral 0.5 if talent is not requested.

---

## 8. HARD GATES VS SOFT SCORING

- **HARD GATES (Elimination)**: Territory mismatch, platform mismatch, budget ceiling exceeded, negative preference collision, talent absence (when explicitly demanded), and ALREADY_OWNED rights collisions.
- **SOFT SIGNALS (Ranking)**: Semantic similarity, genre affinity, demand velocity, general star power.

*First determine what can legally/commercially be recommended (Hard Gates). Then rank the eligible content by relevance/value (Soft Scoring).*

---

## 9. BUDGET ALGORITHM

**Budget Handling (`budget_max`) is an aggregate HARD_CAP.**

The engine differentiates between "this movie fits the budget" and "this *package* fits the budget".

If `budget_max=300000` and `budget_currency=USD`:
- The optimizer tracks a running `total_price`.
- If a candidate costs 150,000 USD, it is added. 
- If the next candidate costs 200,000 USD, it is **Hard Rejected** because `150k + 200k > 300k`.
- Candidates with mismatched currencies (e.g., priced in EUR) are strictly excluded to fail closed.

---

## 10. STAGE 5: RANKING + SLATE CONSTRUCTION

Candidates are sorted by `final_score` descending (with urgency buckets) and mapped to the final slate.

**Roles:**
- `direct_match`: High semantic/genre overlap, or strictly passing explicit talent gates.
- `partial_match`: Moderate overlap.
- `filler`: Low relevance, appended only if the slate is empty.

A candidate can have a perfect score but still be rejected from the slate due to:
- `max_titles` limit (e.g., rank 11 out of 10 allowed).
- Budget exhaustion (aggregate cap hit).
- Genre diversity caps (max 50% from a single genre).

---

## 11. BUNDLE ALGORITHM

When `bundle_intent=True`, the engine abandons greedy top-N sorting and uses a strategic value-function knapsack optimizer.

**Value Function:**
```math
bundle_value = 
    (0.25 * commercial_value)
  + (0.40 * content_quality)
  + (0.15 * diversity_bonus)
  + (0.20 * efficiency)
```
*Diversity Bonus* ensures the bundle doesn't just grab 10 action movies, maximizing appeal while strictly respecting the aggregate budget cap and title count constraints.

---

## 12. STAGE 6: EXPLAINABILITY

Explanations are strictly telemetry-derived; the LLM does not hallucinate the pitch.

- **WHY THIS**: Rendered dynamically from `candidate.explanations` based on score thresholds (e.g., "High demand velocity in IN").
- **HOW TO PITCH & WHAT TO DISCLOSE**: Populates a `SellerPitch` object:
  - `why_this_title`: Core thematic relevance.
  - `selling_points`: Concrete facts (e.g., "Priced at 15,000 USD leaving 5,000 unused").
  - `caveats` (Disclosures): Critical engine warnings (e.g., "Demand signal is GLOBAL, not IN-specific", or "Rights are MOCK data").

---

## 13. WHY NOT

Sellers are armed with the exact reasons why prominent titles were rejected. 

Rejections are preserved in two locations:
1. `metadata.rights_exclusions`: Titles dropped in Stage 2 (e.g., "Expired 6 months ago").
2. `bundle.rejected_candidates`: Titles dropped in Stage 5 (e.g., "Adding this would exceed the budget cap of 300000 USD").

This guarantees zero candidate leakage and complete forensic accountability.

---

## 14. DATABASE GROUNDING / DATA LINEAGE

**Runtime Live Tables (Read Only):**
- `titles`
- `rights_units`
- `rights_availability`
- `rights_type_lookup`
- `demand_features`
- `content_profiles`
- `buyer_profiles`

**Deprecated / Offline Tables:**
- `rights_records`: (Used for ETL syncs only, entirely bypassed by the runtime engine).
- Redis `rights_filter`: (Code deleted, completely removed).

**Lineage Map:**
```
Title -> RightsUnit -> RightsAvailability -> RightsEvaluation -> Candidate -> Slate
```
*(Similarly, `DemandSignal -> DemandFeature -> Candidate scoring`)*

---

## 15. FINAL API OUTPUT

The API returns `RecommendResponse` conforming exactly to `src/api/schemas/recommend.py`.

*Abridged JSON payload:*
```json
{
  "request_id": "uuid",
  "buyer_account": { "profile_mode": "baseline", "history_used": false },
  "bundle": {
    "rationale": "A cohesive bundle of 2 strong-matching titles...",
    "total_price": 150000.0,
    "budget_cap": 300000.0,
    "currency": "USD",
    "rejected_candidates": [
      { "title_name": "Too Expensive Movie", "reason": "Adding this would exceed the budget cap" }
    ],
    "titles": [
      {
        "rank": 1,
        "title_id": 98,
        "title": "Adipurush",
        "slate_role": "direct_match",
        "final_score": 0.852,
        "price": 150000.0,
        "currency": "USD",
        "seller_pitch": {
          "why_this_title": "Matches thematic core.",
          "selling_points": ["Strong demand specifically in IN", "Priced exactly at budget"],
          "caveats": []
        }
      }
    ]
  },
  "metadata": {
    "rights_exclusions": [
      { "title_id": 105, "reason": "Already owned by buyer (ALREADY_OWNED)" }
    ]
  }
}
```

---

## 16. SELLER UI: WHAT THE HUMAN ACTUALLY SEES

The seller uses a React/Next.js dashboard (`ui/src/app`). 

1. **StructuredBrief Editor**: Inspects and overrides the LLM-extracted intent.
2. **Bundle Overview**: Sees total economics (spend vs cap).
3. **Recommendation Cards**:
   - Title, rank, and role badge (e.g., DIRECT_MATCH).
   - Availability badges (AVAILABLE NOW, EXPIRING SOON).
   - **Why This / How To Pitch**: Highlights the why_this_title rationale and maps selling_points as actionable bullet points.
   - **What To Disclose**: Renders critical business caveats (e.g., Mock data) from the structured seller_pitch.caveats.
   - **Caveats to Disclose (Telemetry)**: Separates developer/forensic warnings (semantic_fallback, demand_is_fallback) from the business pitch.
4. **Why Not Section** (`WhyNotSection.tsx`): Displays the 8 top Rights/Legal Constraints and 8 top Business/Bundle constraints, exposing engine rejection strings directly.

---

## 17. WHAT THE SELLER CAN SAY

*Example Scenario:*
- **Buyer**: "Looking for high energy action for SVOD IN."

*What the Seller Pitches:*
- "I'm recommending **Pathaan**." 
- "It is available **exclusively for SVOD IN immediately**."
- "It is priced at **$50,000**, which comfortably fits your budget."
- "It has **High** current commercial demand specifically in **India**."

*What the Seller Discloses (Caveat):*
- "Please note the rights status listed is currently development/mock data and requires commercial clearance."

*Why it won (Internal):*
- Perfect rights availability + 0.95 semantic match to base brief + localized demand surge.

*Why another title lost (Why Not):*
- **RRR** was excluded because "Adding this would exceed the budget cap of $200,000".

---

## 18. END-TO-END WORKED EXAMPLE

**Input**: Buyer asks for "SRK action movies for India SVOD under $300k".

1. **Buyer Intel**: LLM extracts `territory: IN`, `platform: SVOD`, `requested_talent: ["Shah Rukh Khan"]`, `budget_max: 300000.0`.
2. **Rights Intel**: Catalog filtered. "Jawan" is `AVAILABLE_NOW`. "Pathaan" is `ALREADY_OWNED` by this buyer (dropped).
3. **Content Intel**: Semantics evaluated. "Jawan" scores 0.85 semantic overlap.
4. **Demand + Scoring**: "Jawan" receives `demand_velocity` of 0.80 for IN. Final score calculates to 0.785.
5. **Optimizer**: "Jawan" costs $150k. Added to bundle. Total spend = $150k. Remaining budget = $150k.
6. **Explainability**: "Jawan" gets `slate_role="direct_match"` (passes ALL requested talent). 
7. **Seller UI**: Sales rep sees "Jawan" with Pitch: "Delivers requested talent: Shah Rukh Khan. Priced at 150,000 USD (leaves 150,000 USD unused)."

---

## 19. TRUST / SAFETY / FAIL-CLOSED DESIGN

The engine adheres to a rigorous "fail-closed" philosophy. Missing or contradictory information results in conservative behavior:

- **Missing Demand**: Gracefully falls back to global averages, setting `demand_is_fallback=True` so the UI warns the seller.
- **Unavailable/Expired Rights**: Hard drops the candidate.
- **Currency Mismatch**: Hard drops the candidate to avoid dangerous commercial misquotes.
- **Unknown Similarity Title**: Averages text only; does not hallucinate vectors.
- **ALREADY_OWNED**: Title is completely excluded to prevent selling rights they already hold.

---

## 20. CURRENT LIMITATIONS

1. **Sublicensing (`sublicensing_required`)**: Extracted from briefs but intentionally unwired from the Rights Intelligence filter pending Iteration 2.
2. **Exclusivity Strictness**: Handled gracefully but requires exact enumeration mapping inside `RightsType`.
3. **Data Sparsity**: If `all-MiniLM-L6-v2` embeddings are missing from Postgres, semantic scores default to a neutral `0.5`, throwing a `semantic_fallback` flag to the UI.

---

## 21. ONE-PAGE CEO SUMMARY

**What makes this recommendation engine different from simply asking an LLM which movies to recommend?**

An LLM can guess thematic similarity, but it routinely hallucinates licensing availability, invents prices, and ignores territorial demand realities. 

This engine solves that by relegating the LLM strictly to **intent translation**. Once the buyer's needs are parsed into a rigid `StructuredBrief`, the deterministic Python engine takes over. 

It cross-references real Postgres rights data (`RightsUnit`), mathematically blends dense vector representations of requested titles, scores against live `demand_features`, and runs a commercial knapsack optimizer to guarantee the final slate strictly obeys the buyer's exact budget cap. The final output is completely forensically auditable: the sales rep knows precisely *why* a title was recommended, *how* it fits the budget, and exactly *why* a famous competing title was commercially excluded.

---

### Documentation/Implementation Discrepancies

- **None identified.** The Next.js UI and the Recommendation Engine API are perfectly synchronized (including the structured SellerPitch rendering).

### Source of Truth
- `src/engine/brief.py`
- `src/engine/pipeline.py`
- `src/engine/rights_intelligence.py`
- `src/engine/stage3_content_intelligence.py`
- `src/engine/stage4_demand_intelligence.py`
- `src/engine/stage5_recommendation_engine.py`
- `src/engine/bundle_optimizer.py`
- `src/engine/explainer.py`
- `src/config/scoring_weights.yaml`
- `ui/src/components/RecommendationCard.tsx`
- `ui/src/components/WhyNotSection.tsx`
