# Runtime Data-Lineage Audit

This is an authoritative, observed runtime audit of the Recommendation Engine pipeline. It distinguishes between tables merely defined in the ORM schema vs. those actively queried or mutated during a live request.

## Lineage Trace Results (Live DB Evidence)

A direct manual pipeline execution (pipeline.recommend_now(...)) across three independent StructuredBrief variations (SVOD/IN, AVOD/US, LINEAR/GB) generated the following trace:

### Pipeline End-to-End Traces
*   **Recommendation 1 (SVOD / India)**
    *   **Brief**: 300k USD Hard Cap, Action/Period Action
    *   **Rights Filter (Postgres Path)**: 261 total -> 74 eligible (187 excluded)
    *   **Demand Features**: Found 25, fallback/missing 49
    *   **Final Slate**: 4 candidates (e.g., ID: 332, Score: 0.53, Price: 148k USD, Unit: 7707; ID: 107, Score: 0.65, Price: 125k USD)
*   **Recommendation 2 (AVOD / US)**
    *   **Rights Filter**: 261 -> 38 eligible (223 excluded)
    *   **Final Slate**: 10 candidates (e.g., ID: 104, Score: 0.52, Unit: 5186)
*   **Recommendation 3 (LINEAR / GB)**
    *   **Rights Filter**: 261 -> 68 eligible
    *   **Final Slate**: 0 candidates (due to 0 top scores after constraints)

*(Note: Target latency is sub-200ms. Observed local latency varied between 61ms and 220ms per run depending on semantic load/cache).*

---

## 1. READ BY RUNTIME PIPELINE

The engine's 
ecommend_now() loop strictly queries these tables to build the slate:

*   **Title**
    *   **Source**: src/engine/rights_intelligence.py & src/engine/pipeline.py
    *   **Fields Consumed**: id, crm_title_name, 	itle, genres, 
elease_year, price, currency. (Note: embedding_json is loaded once into memory via stage3_content_intelligence.py, not queried per-request).
    *   **Behavioral Effect**: Determines semantic match scores and UI display names.
*   **RightsUnit** & **RightsAvailability**
    *   **Source**: src/engine/rights_intelligence.py (def evaluate(...))
    *   **Query**: db.query(RightsUnit, RightsAvailability).outerjoin(...)
    *   **Fields Consumed**: alid_from, alid_to, exclusivity, vailability_status, locked_reason, price, uyer_licensee, holdback_days, language.
    *   **Behavioral Effect**: Deterministic clearing of rights. Non-available permutations instantly drop the title from the EligibleUniverse. *This is the canonical rights source.*
*   **RightsTypeLookup** & **Territory**
    *   **Source**: src/engine/rights_intelligence.py
    *   **Behavioral Effect**: Validates brief parameters against the internal taxonomy.
*   **DemandFeature**
    *   **Source**: src/engine/demand_features.py (def load_demand_features(...))
    *   **Fields Consumed**: composite_demand_score, search_velocity_7d, youtube_velocity_7d.
    *   **Behavioral Effect**: directly shifts rank ordering in stage4_demand_intelligence.py.
*   **BuyerAccount** & **BuyerProfile**
    *   **Source**: src/engine/demand_features.py
    *   **Fields Consumed**: preference_vector_json, vg_deal_price.
    *   **Behavioral Effect**: Drives pivot detection and personalized weighting (if buyer history toggle is enabled).
*   **BitmapVersion**
    *   **Source**: src/engine/pipeline.py
    *   **Fields Consumed**: ersion
    *   **Behavioral Effect**: Read strictly to append the version string to the audit metadata (
esult.rights_data_version = bv.version). *The actual redis bitmaps are NOT used for filtering (see Unwired).*

---

## 2. USED ONLY BY API/PERSISTENCE LAYER

These tables are actively written to, but *only* by the API routing layer (src/api/routes/recommend.py) calling pipeline.save_audit_record(), not the inference engine itself.

*   **RecommendationRequest** & **RecommendationResult**
    *   **Source**: src/engine/pipeline.py (def save_audit_record(...))
    *   **Evidence**: DB row counts remain flat (203 / 734) during headless 
ecommend_now() runs because the commit is strictly managed externally by the API persistence wrapper.
*   **Conversation**
    *   **Source**: src/api/routes/buyer_intelligence.py
    *   **Evidence**: Captures Stage 1 LLM extraction outputs.
*   **RecommendationFeedback**
    *   **Source**: src/api/routes/feedback.py (Asynchronous UI button clicks).

---

## 3. USED ONLY BY OFFLINE/ETL

*   **DemandSignal**: (Proven: Found entirely in src/scripts/ ingestion jobs, never imported in src/engine/).
*   **
ights_audit_log**
*   **SourceRegistry, SourceRun, TitleSourceMap**

---

## 4. SCHEMA-ONLY / UNWIRED / DEPRECATED

These structures exist in the ORM or codebase but are definitively **dead or bypassed** during live recommendations:

*   **RightsEvaluationLog (UNWIRED)**
    *   **Evidence**: While write_audit_log() exists in RightsIntelligenceService, it is *never* invoked by pipeline.py. Pre/post row counts during live traces remained perfectly flat (5000 -> 5000).
*   **Redis Bitmaps / RightsFilter (UNWIRED)**
    *   **Evidence**: stage2_rights_filter.py defines RightsFilter which reads Roaring Bitmaps. However, pipeline.py directly instantiates RightsIntelligenceService(self._db) utilizing PostgreSQL RightsUnit outer joins. The bitmap code is bypassed for real-time recommendations.
*   **
ights_records (DEPRECATED)**
    *   **Evidence**: Not queried by RightsIntelligenceService. The engine relies exclusively on 
ights_units and 
ights_availability.

## Verdict
*   **Genuinely Used (Inference)**: Title, RightsUnit, RightsAvailability, DemandFeature, BuyerProfile, Territory, RightsTypeLookup.
*   **Merely Stored (API Wrappers)**: RecommendationRequest, RecommendationResult, Conversation.
*   **Deprecated/Unwired**: RightsEvaluationLog (bypassed), Redis Bitmaps (bypassed), 
ights_records (deprecated).
