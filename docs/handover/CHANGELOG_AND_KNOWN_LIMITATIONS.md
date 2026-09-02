# Changelog, Known Limitations & Architectural Boundaries

## 1. System Changelog & Version History

### Version 2.1 (Recent Forensic Fixes)
- **Talent Matching Graceful Fallback:** Fixed an issue in Stage 5 where an explicit actor/director request with zero catalog overlap would incorrectly purge all candidates, returning an empty slate. The engine now gracefully falls back to core semantic/demand scoring and appends a warning disclaimer to the output.
- **Bare Preposition NLP Collision:** Hardened the rule-based talent extractor to ignore conversational bare prepositions (`"with"`, `"by"`) which previously caused false-positive person matches.
- **SVOD Exclusivity Inversion:** Corrected the comprehensive rights generator (`populate_comprehensive_rights.py`) to properly flag Pay-1 SVOD rights as `is_exclusive = True`, ensuring they pass strict exclusivity briefs.
- **Territory Regex Hardening:** Hardened `_TERRITORY_PATTERNS` so the country code `IN` (India) no longer collides with the lowercase English preposition `"in"`.

### Version 2.0 (Production Baseline)
- **LLM-First Extraction Architecture:** Stage 1 `BuyerIntelligenceExtractor` now uses the LLM as the primary semantic interpreter for all unstructured transcripts, with the regex Rule-Based extractor serving purely as a sub-500ms emergency offline fallback. (Replaces the legacy Rule-Based-First "Hybrid" escalation model).
- **Relevance-First Tiered Scoring:** Deployed the 65% Relevance / 35% Commercial scoring architecture, preventing commercial blockbusters from overriding exact thematic/genre briefs.
- **ColBERT Multi-Vector Semantic Search:** Integrated `answerdotai/answerai-colbert-small-v1` 96-dim token vector MaxSim search over 426 active feature films.
- **8,520-Row Rights Matrix:** Full 5-territory (US, CA, GB, IN, AE) $\times$ 4-platform (THEATRICAL, SVOD, AVOD, LINEAR) commercial rights population with realistic market pricing, holdbacks, and CRM synchronization.
- **Strategic Knapsack Bundle Optimizer:** Implemented hard/soft budget cap optimization with anchor/volume role assignment and genre concentration limits.
- **Grounded Salesperson Explainability:** Deployed deterministic "WHY THIS", "WHY NOT", "HOW TO PITCH", and "WHAT TO DISCLOSE" engines with 0% LLM hallucination risk.
- **Next.js 14 Seller Dashboard:** Full interactive UI with real-time pipeline telemetry, candidate factor explainability bars, and heartbreaker candidate inspection.

---

## 2. Deprecated & Legacy Components

The table below documents components that exist in historical scripts or documentation but are **OFFLINE / DEPRECATED**:

| Component | Status | Replacement | Notes |
|---|---|---|---|
| `ui/legacy/index.html` | **DEPRECATED** | `ui/src/app/page.tsx` (Next.js 14) | Legacy static HTML prototype replaced by modern React application. |
| Flat Scoring Weights (v1.0) | **DEPRECATED** | Tiered Relevance-First Model (v2.0) | Flat linear weights allowed high-demand titles to override genre briefs. |
| Hardcoded Mock Rights | **DEPRECATED** | `rights_units` / `rights_availability` | 30 dummy Indian titles replaced by 8,520 realistic commercial licensing records. |
| `src/scripts/seed_mock_rights.py` | **LEGACY** | `populate_comprehensive_rights.py` | Initial prototype script superseded by comprehensive rights generator. |
| Hybrid LLM Escalation | **DEPRECATED** | LLM-First Extraction | The engine no longer attempts to parse complex transcripts with regex before calling the LLM; it calls the LLM first. |

---

## 3. Genuine Known Limitations

These items represent deliberate architectural boundaries and dataset constraints, not bugs:

1. **Territory Demand Granularity:**
   - Deep localized streaming and box office demand signals are currently tracked for Tier-1 markets (US, CA, GB, IN, AE).
   - Inquiries for smaller secondary territories automatically fall back to Global Demand with an explicit `demand_is_fallback = True` badge and UI disclosure.
2. **Knapsack Computational Boundary:**
   - The strategic bundle optimizer uses a greedy knapsack heuristic combined with diversity filtering, which runs in $<5\text{ms}$ for $N \le 50$ candidates. Exact integer linear programming (ILP) is deferred for catalogs exceeding 10,000 titles.
3. **Linear Broadcast Programming Grids:**
   - The engine models commercial licensing windows, holdbacks, and pricing for Linear Free TV rights, but does not solve hour-by-hour broadcast scheduling grid optimization.
4. **ColBERT Offline Fallback:**
   - If the multi-vector PyTorch model is unavailable, the engine falls back to dense SentenceTransformers or TF-IDF BM25 without blocking recommendation responses.
5. **Complex Boolean Logic in Rule-Based Fallback:**
   - If the LLM is offline, the Rule-Based fallback extractor struggles with nested negative constraints (e.g. *"I want action BUT NOT if it has Tom Cruise unless it's Mission Impossible"*). It will likely misclassify this intent.
6. **Active Catalog Size:**
   - The engine is currently operating on a curated snapshot of 426 premium feature films. While realistic, the slate diversity constraints (e.g., maximum 50% of the slate from one genre) occasionally force the `FILLER` slots to remain empty if the requested budget cap is extremely high but relevant inventory is exhausted.
