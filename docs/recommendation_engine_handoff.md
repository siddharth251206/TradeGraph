# Recommendation Engine Handoff

==================================================
## 1. EXECUTIVE SUMMARY
==================================================

The recommendation engine is a 5-stage deterministic pipeline designed to process B2B content licensing briefs and return a ranked slate of titles.

**Key capabilities:**
- Consumes a `StructuredBrief` defining buyer intent (territory, platform, genres, budget, temporal constraints, talent, and exclusions).
- Strictly enforces rights availability based on real-world territorial and platform licensing windows.
- Resolves complex semantic intent (e.g. "movies similar to Pathaan") via SentenceTransformer embeddings.
- Ranks titles by combining semantic relevance, talent matching (supporting both AND/OR requirements), and dynamic geographic demand signals.
- Pre-emptively eliminates titles violating hard constraints (like explicit negative preferences or release year bounds).

This system operates independently of any generative LLM during the core recommendation algorithm. Buyer intelligence (converting raw text to a `StructuredBrief`) relies on a separate boundary that can optionally use an LLM for complex NLP.

==================================================
## 2. PIPELINE ARCHITECTURE (STAGES 1-5)
==================================================

The pipeline executes sequentially. Each stage strictly narrows or scores the candidate pool:

### Stage 1: Buyer Intelligence Extractor
Converts natural language ("Hindi crime thrillers after 2018") into a strongly typed `StructuredBrief`. 
*Note:* This happens *before* the recommendation engine runs. The `StructuredBrief` is the immutable contract passed into the engine.

### Stage 2: Rights Intelligence (Hard Gate)
Filters the global database of content down to only titles legally available for the requested `territory` and `platform` within the requested rights window.
**Rule:** Fail-closed. If rights data is missing for a territory, the title is excluded.

### Stage 3: Content Intelligence (Semantic Retrieval)
Retrieves semantic embeddings for the remaining eligible titles and calculates cosine similarity against the text generated from the `StructuredBrief`.
**Rule:** Generates `semantic_match` scores (0.0 to 1.0).

### Stage 4: Demand Intelligence (Scoring)
Applies real-world demand signals (based on `buyer_account_id` geographic location) and calculates the `talent_match` based on requested actors/directors.
**Rule:** Output is a multi-factor score.

### Stage 5: Pre-scoring / Hard Constraints
Validates candidates against hard budget caps, temporal constraints (`release_year_min/max`), and strict negative preference exclusions.
**Rule:** Any violation results in an immediate final score of `0.0`.

### Final Ranking
The engine sorts candidates by `final_score` and returns a `RecommendationSlate` containing `Candidate` objects with detailed explanations.

==================================================
## 3. INTEGRATION CONTRACTS
==================================================

### Input: `StructuredBrief`
The engine expects a `StructuredBrief`. Key fields:
- `territory` (str): ISO-3166 alpha-2 code (e.g. "IN", "US")
- `platform` (RightsType): SVOD, AVOD, LINEAR, etc.
- `genres` (list[str]): Hard taxonomy categories.
- `content_preferences` (str): Free-text semantic intent ("similar to X", "feels patriotic").
- `requested_talent` (list[str]): Names of requested actors/directors.
- `talent_match_type` (str): "ALL" (AND logic) or "ANY" (OR logic).
- `negative_preferences` (list[str]): Things to strictly avoid.
- `release_year_min` / `release_year_max` (int): Temporal constraints.

### Output: `RecommendationSlate`
A sorted list of recommendations. Each recommendation includes:
- `title_id`
- `final_score`
- `explanations` (list of human-readable reasons why this title was recommended or penalized).

==================================================
## 4. DEPLOYMENT & MAINTENANCE
==================================================

- **Database:** SQLAlchemy connecting to an SQLite (or Postgres) instance.
- **Embeddings:** HuggingFace `SentenceTransformer` ("all-MiniLM-L6-v2"). Embeddings should be pre-computed and stored in `data/title_embeddings.npy` using `scripts/generate_embeddings.py`.
- **Testing:** The test suite (`pytest`) contains over 250 tests covering invariants, rights gating, demand overrides, and semantic boundaries.
