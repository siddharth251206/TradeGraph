# Recommendation Engine System Architecture

## 1. Architectural Philosophy & Principles

The B2B Content Licensing Recommendation Engine is engineered around three foundational axioms:

1. **Deterministic Commercial Enforcement:** Commercial decisions (legal rights clearance, window timing, exclusivity, and budget caps) are hard mathematical and logical gates. An LLM never makes commercial clearance or ranking decisions.
2. **Grounded Explainability:** Every statement presented to the salesperson (Why This, Why Not, How To Pitch, and Disclosures) is synthesized directly from verified database records and scoring telemetry. No synthetic hallucinations or unverified marketing claims are permitted.
3. **Graceful Degradation:** When optional signals (e.g., local territory demand, buyer historical transactions, or actor requests) are absent or sparse, the engine automatically falls back to global demand signals or core content-similarity algorithms, accompanied by explicit provenance disclosures.

---

## 2. End-to-End Architecture Flow

```mermaid
flowchart TD
    subgraph Input ["Input Layer"]
        A1[Raw Buyer Transcript]
        A2[Direct StructuredBrief]
    end

    subgraph Stage1 ["Stage 1: Buyer Intelligence"]
        B1[Omniroute / Gemini / Ollama LLM]
        B2[Rule-Based NLP Regex Fallback]
        B3[StructuredBrief Normalizer & Provenance Tracker]
    end

    subgraph Stage2 ["Stage 2: Rights Intelligence"]
        C1[RightsUnit & RightsAvailability Filter]
        C2[Window Timing & Holdback Evaluation]
        C3[Exclusivity & Territory Gating]
        C4[Eligible Universe (Candidate IDs)]
    end

    subgraph Stage3 ["Stage 3: Content Intelligence"]
        D1[ColBERT Token Embedding Index]
        D2[Brief Intent Vector Blending]
        D3[Cosine & MaxSim Relevance Scoring]
        D4[Semantic Candidates Pool]
    end

    subgraph Stage4 ["Stage 4: Demand Intelligence & Scoring"]
        E1[Multi-Source Demand Aggregation]
        E2[Geographic Fallback & Decay Engine]
        E3[Talent & Language Matchers]
        E4[Buyer Affinity & Budget Fit]
        E5[Multi-Factor Weighted Ranking]
    end

    subgraph Stage5 ["Stage 5: Slate & Bundle Optimizer"]
        F1[Candidate Role Classifier]
        F2[Knapsack Budget Cap Solver]
        F3[Genre Diversity & Duplicate Purger]
        F4[Final Slate & Strategic Bundle]
    end

    subgraph Stage6 ["Stage 6: Grounded Explainability"]
        G1[Factor Explanation Generator]
        G2[Seller Pitch & Disclosure Synthesizer]
        G3[Why Not / Heartbreaker Telemetry]
    end

    subgraph Output ["Presentation Layer"]
        H1[FastAPI JSON RecommendationResponse]
        H2[Next.js Interactive Seller Dashboard]
    end

    A1 --> B1
    B1 -.->|On Failure / Offline| B2
    B1 --> B3
    B2 --> B3
    A2 --> B3
    B3 --> C1
    C1 --> C2 --> C3 --> C4
    C4 --> D1 --> D2 --> D3 --> D4
    D4 --> E1 --> E2 --> E3 --> E4 --> E5
    E5 --> F1 --> F2 --> F3 --> F4
    F4 --> G1 --> G2 --> G3
    G1 --> H1 --> H2
    G2 --> H1 --> H2
    G3 --> H1 --> H2
```

---

## 3. Two Input Pathways

The engine supports two distinct execution paths:

### Mode A: Conversational Buyer Transcript
- **Path:** Client $\to$ `POST /api/v1/recommend` (with `brief_text` field).
- **Execution:** Invokes Stage 1 (`BuyerIntelligenceExtractor`), converting unstructured dialogue into a typed `StructuredBrief`.
- **Primary Use:** Live sales negotiations, meeting notes, customer emails, chat transcripts.

### Mode B: Direct StructuredBrief
- **Path:** Client $\to$ `POST /api/v1/recommend` (with `structured_brief` JSON payload).
- **Execution:** Bypasses Stage 1 entirely and feeds directly into Stage 2 Rights Intelligence.
- **Primary Use:** Automated programmatic workflows, CRM integrations, regression testing, backtesting.

---

## 4. Stage-by-Stage Forensic Breakdown

### Stage 1: Buyer Intelligence
- **Source Files:** [`src/engine/buyer_intelligence.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/buyer_intelligence.py), [`src/engine/brief.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/brief.py), [`src/engine/talent_matching.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/talent_matching.py).
- **Purpose:** Extracts commercial constraints and semantic preferences from unstructured dialogue into an immutable, validated `StructuredBrief`.
- **Primary Model:** Omniroute / OpenAI-compatible API / Gemini (`gemini-1.5-flash`) / Ollama (`llama3.1`).
- **Emergency Fallback:** Regex and keyword rule-based extractor (`_extract_rule_based`).
- **Key Operations:**
  1. Identifies commercial parameters: `territory` (ISO-3166 alpha-2), `platform` (`RightsType`: SVOD, THEATRICAL, AVOD, LINEAR), `exclusivity`, `budget_max`, `budget_currency`.
  2. Identifies content parameters: `genres`, `positive_preferences`, `negative_preferences`, `requested_talent`, `similarity_titles`, `semantic_intent`.
  3. Identifies timing parameters: `rights_start`, `rights_end`, `release_year_min`, `release_year_max`, `future_availability_ok`.
  4. Tracks provenance for every extracted field (`BriefFieldSource`: `EXPLICIT`, `INFERRED`, `UNKNOWN`).

---

### Stage 2: Rights Intelligence
- **Source Files:** [`src/engine/rights_intelligence.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/rights_intelligence.py), [`src/engine/rights_domain.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/rights_domain.py).
- **Database Tables Accessed:** `rights_units`, `rights_availability`, `rights_type_lookup`, `territories`, `buyer_profiles`.
- **Purpose:** Enforces legal clearance and window availability. Eliminates titles that cannot legally or commercially be licensed to the buyer.
- **Filtering Logic (Hard Commercial Gate):**
  1. **Territory Clearance:** `RightsUnit.territory_id == requested_territory_id`.
  2. **Platform Clearance:** `RightsUnit.rights_type_id == requested_rights_type_id`.
  3. **Exclusivity Enforcement:** If `brief.exclusivity == EXCLUSIVE`, requires `RightsUnit.exclusivity == True`.
  4. **Availability Status:** Requires `RightsAvailability.availability_status == 'available'`. Rejects `booked` (sold), `on_hold` (theatrical holdback), or `reserved`.
  5. **Window Timing:**
     - `valid_from <= today <= valid_to` $\implies$ `AVAILABLE_NOW` (Eligible).
     - `valid_from > today` $\implies$ `FUTURE` (Eligible only if `brief.future_availability_ok == True`).
     - `valid_to < today` $\implies$ `EXPIRED` (Excluded).
  6. **Buyer Ownership Check:** Excludes titles already owned by the buyer (`ALREADY_OWNED`).
- **Output:** `eligible_universe: set[int]` (List of eligible `title_id`s surviving clearance).

---

### Stage 3: Content Intelligence
- **Source Files:** [`src/engine/stage3_content_intelligence.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/stage3_content_intelligence.py), [`src/engine/content_profile.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/content_profile.py).
- **In-Memory Models & Indexes:** `answerdotai/answerai-colbert-small-v1` multi-vector embeddings (96-dim per token) with fallback to sentence-transformers / BM25.
- **Database Tables Accessed:** `titles` (`colbert_embedding`, `genres`, `synopsis`, `cast_names`, `director_names`).
- **Purpose:** Evaluates thematic match, narrative alignment, and similarity to reference titles.
- **Key Operations:**
  1. **Brief Query Synthesis:** Compiles `brief.semantic_intent`, `content_preferences`, `genres`, and `positive_preferences` into a structured semantic query.
  2. **Similarity Vector Blending:** If `similarity_titles` are provided, fetches embeddings for known reference titles and computes a blended query vector:
     $$\mathbf{v}_{\text{query}} = \text{normalize}\left(\alpha \mathbf{v}_{\text{brief}} + \beta \frac{1}{K}\sum_{k=1}^K \mathbf{v}_{\text{ref}, k}\right)$$
     *(where $\alpha = 0.5$, $\beta = 0.5$)*.
  3. **Relevance Computation:** Computes cosine similarity between $\mathbf{v}_{\text{query}}$ and each candidate's synopsis/metadata embedding.
  4. **Candidate Generation:** Retains all candidates above `min_score` threshold (default: 0.20).

---

### Stage 4: Demand Intelligence & Multi-Factor Scoring
- **Source Files:** [`src/engine/stage4_demand_intelligence.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/stage4_demand_intelligence.py), [`src/engine/demand_features.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/demand_features.py), [`src/engine/talent_matching.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/talent_matching.py), [`src/engine/buyer_history.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/buyer_history.py).
- **Configuration:** [`src/config/scoring_weights.yaml`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/config/scoring_weights.yaml).
- **Database Tables Accessed:** `demand_features`, `demand_signals`, `buyer_transactions`.
- **Purpose:** Combines content relevance, commercial market demand velocity, talent affinity, buyer historical acquisition preferences, and pricing fit into a single composite score $\in [0.0, 1.0]$.
- **Scoring Signals (Tiered Relevance-First Model v2.0):**
  - **Relevance Tier (65%):**
    1. `genre_match` ($w = 0.35$): Overlap between brief genres and title genres.
    2. `semantic_match` ($w = 0.30$): ColBERT semantic alignment.
    3. `talent_match` ($w = 0.20$): Exact match against requested actors/directors.
    4. `language_match` ($w = 0.15$): Exact match on master/dubbing/subtitle language.
  - **Commercial Tier (35%):**
    1. `demand_velocity` ($w = 0.30$): Multi-source aggregated demand rank in territory.
    2. `star_power` ($w = 0.25$): TMDB actor popularity score.
    3. `asset_readiness` ($w = 0.20$): Subtitle and dubbing availability.
    4. `buyer_fit` ($w = 0.15$): Cosine affinity to buyer's historical acquisitions.
    5. `budget_fit` ($w = 0.10$): Financial viability relative to `budget_max`.
- **Weighted Formula:**
  $$\text{FinalScore} = 0.65 \cdot S_{\text{relevance}} + 0.35 \cdot S_{\text{commercial}}$$

---

### Stage 5: Slate & Strategic Bundle Optimizer
- **Source Files:** [`src/engine/stage5_recommendation_engine.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/stage5_recommendation_engine.py), [`src/engine/bundle_optimizer.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/bundle_optimizer.py), [`src/engine/hard_constraints.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/hard_constraints.py).
- **Purpose:** Selects a diverse, high-value slate and constructs an optimal multi-title acquisition package under budget constraints.
- **Optimization Strategy:**
  1. **Role Assignment:** Classifies top titles into `DIRECT_MATCH`, `PARTIAL_MATCH`, and `FILLER` based on score thresholds.
  2. **Strategic Bundle Roles:** Identifies **Anchor Titles** (high demand velocity/star power) and **Volume Fillers** (cost-effective catalog depth).
  3. **Knapsack Budget Enforcement:**
     - **HARD_CAP:** Rejects titles that would cause the aggregate bundle cost to exceed `budget_max`.
     - **SOFT_TARGET:** Allows flexible packaging around budget targets with value maximization.
  4. **Genre Diversity Gate:** Prevents single-genre over-concentration by capping titles per primary genre.
  5. **Deduplication:** Enforces unique `title_id` filtering and near-duplicate storyline elimination (Cosine $> 0.95$).
  6. **Talent Graceful Fallback:** If zero titles match a requested talent constraint with cleared rights, gracefully falls back to core scoring to avoid returning an empty slate.

---

### Stage 6: Grounded Explainability
- **Source Files:** [`src/engine/explainer.py`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/engine/explainer.py).
- **Purpose:** Generates transparent, auditable evidence for the sales team.
- **Output Components:**
  1. **WHY THIS (Factor Explanations):** Detailed factor breakdown (e.g. *"Strong Fit (0.76) — matches supernatural horror brief"*).
  2. **HOW TO PITCH (Seller Pitch):** 3–5 commercial talking points grounded in demand ranks, window timing, and festival/box office velocity.
  3. **WHAT TO DISCLOSE:** Strict disclosure warnings (e.g. *"Demand signal is global; local territory demand is sparse"* or *"Theatrical holdback active for 45 days"*).
  4. **WHY NOT (Heartbreaker Telemetry):** Explicit reasons why high-profile excluded titles were rejected (e.g. *"Missing rights clearance in territory US"*, *"Ranked below slate cutoff score"*).
