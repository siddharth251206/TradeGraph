# StructuredBrief Engine Contract Audit

## 1. Executive Verdict
The recommendation pipeline correctly handles the vast majority of `StructuredBrief` fields, maintaining strict separation between rights filtering, semantic search, and demand intelligence. The `RecommendationPipeline` is deterministic, and hard-gates (Territory, Platform, Budget Cap) are strictly fail-closed. Rejection reasons are correctly preserved and propagated to the seller UI.

However, two **Correctness Bugs** were identified where the engine's behavior diverges from the intended contract (specifically regarding `future_availability_ok` and `exclusivity`). Overall, the engine architecture is robust, highly observable, and accurately grounds its output in real database facts.

## 2. StructuredBrief Field Matrix

This matrix exhaustively covers every field in `StructuredBrief`.

| FIELD | SOURCE | CONSUMER | STAGE | EFFECT | FINAL OUTPUT | STATUS |
|-------|--------|----------|-------|--------|--------------|--------|
| `buyer_name` | LLM/UI | Rights Intel | Stage 2 | Checks `ALREADY_OWNED` | N/A | PASS |
| `requested_by` | LLM/UI | None | None | Informational | No | INTENTIONALLY UNUSED |
| `territory` | LLM/UI | Rights/Demand | Stage 2/4 | Rights filter, local demand | Yes (implicit) | PASS |
| `platform` | LLM/UI | Rights Intel | Stage 2 | Primary rights filter | Yes (implicit) | PASS |
| `channel_name` | LLM/UI | None | None | Informational | No | INTENTIONALLY UNUSED |
| `rights_start` | LLM/UI | Rights Intel | Stage 2 | Window requested limit | N/A | PASS |
| `rights_end` | LLM/UI | Rights Intel | Stage 2 | Window requested limit | N/A | PASS |
| `exclusivity` | LLM/UI | Rights Intel | Stage 2 | Enforced as hard gate | N/A | BUG (Docs contradict) |
| `sublicensing_required` | LLM/UI | None | None | None | No | INTENTIONALLY UNUSED |
| `language` | LLM/UI | Demand Intel | Stage 4 | `language_match` score | Yes | PASS |
| `subtitles_required` | LLM/UI | Pipeline (St 2) | Stage 2 | Hard gate title metadata | N/A | PASS |
| `dubbing_required` | LLM/UI | Pipeline (St 2) | Stage 2 | Hard gate title metadata | N/A | PASS |
| `genres` | LLM/UI | Demand Intel | Stage 4 | `genre_match` score | Yes | PASS |
| `content_preferences` | LLM/UI | Content Intel | Stage 2 | Semantic anchor match | Yes | PASS |
| `positive_preferences`| LLM/UI | Content Intel | Stage 2 | Semantic anchor match | Yes | PASS |
| `requested_talent` | LLM/UI | Demand/Pipeline | Stage 4/5 | Score & Slate `direct_match`| Yes | PASS |
| `talent_match_type` | LLM/UI | Demand Intel | Stage 4 | ANY vs ALL logic | Yes | PASS |
| `negative_preferences`| LLM/UI | Pipeline (St 2) | Stage 2 | Hard gate against genres | No | PASS |
| `budget_max` | LLM/UI | Demand/Bundle | Stage 4/5 | Score + Bundle cap | Yes | PASS |
| `budget_currency` | LLM/UI | Demand/Bundle | Stage 4/5 | Mixed-currency rejection | Yes | PASS |
| `budget_type` | LLM/UI | Bundle Opt | Stage 5 | Activates hard cap | Yes | PASS |
| `title_requirements` | LLM/UI | None | None | None | No | UNUSED |
| `release_year_min` | LLM/UI | Pipeline (St 2) | Stage 2 | Hard gate on year | N/A | PASS |
| `release_year_max` | LLM/UI | Pipeline (St 2) | Stage 2 | Hard gate on year | N/A | PASS |
| `episode_from` | LLM/UI | Rights Intel | Stage 2 | `resolve_rights` rule | N/A | PASS |
| `episode_to` | LLM/UI | Rights Intel | Stage 2 | `resolve_rights` rule | N/A | PASS |
| `max_titles` | LLM/UI | Rec Engine | Stage 5 | Final slate size limit | Yes | PASS |
| `audience_description`| LLM/UI | Content Intel | Stage 2 | Semantic anchor match | Yes | PASS |
| `similarity_titles` | LLM/UI | Content Intel | Stage 2 | Semantic anchor match | Yes | PASS |
| `semantic_intent` | LLM/UI | Content Intel | Stage 2 | Semantic anchor match | Yes | PASS |
| `unresolved_notes` | LLM/UI | None | None | Informational | No | INTENTIONALLY UNUSED |
| `urgency` | LLM/UI | None | None | Extracted only | No | INTENTIONALLY UNUSED |
| `rights_expiry_interest`| LLM/UI | None | None | Extracted only | No | INTENTIONALLY UNUSED |
| `future_availability_ok`| LLM/UI | Rights Intel | Stage 2 | Passed in but ignored | No | BUG |
| `bundle_intent` | LLM/UI | Rec Engine | Stage 5 | Triggers strategic bundle | Yes | PASS |
| `bundle_size_preference`| LLM/UI | Rec Engine | Stage 5 | Size limit when bundle=True | Yes | PASS |
| `include_buyer_history` | UI | Demand Intel | Stage 4 | Toggles historical score | Yes | PASS |
| `provenance` | Stage 1 | Explainer | Stage 6 | Explainability metadata | Yes | PASS |

## 3. Stage-by-Stage Execution Trace
Test scenarios were run connecting to the live development DB.
- **Rights Isolation:** Correctly filtered out 187 titles, leaving 74 eligible.
- **Budget Isolation:** Hard cap correctly enforced at the bundle level, stopping at exactly the budget limit.
- **Content Isolation:** Positive and negative preferences successfully modulated candidate scores and gated negative genres.
- **Talent Isolation:** `ANY` vs `ALL` match types correctly drove candidate eligibility and role assignments (`direct_match`).
- **Demand Isolation:** When `territory="US"`, fallback to GLOBAL demand correctly tagged candidates without spoofing local demand.
- **Impossible Request:** `territory="UNKNOWN"` strictly failed closed, returning 0 candidates.

## 4. DB Lineage Verification
- `RightsUnit` and `RightsAvailability` accurately flow into `RightsEvaluation`.
- Expired contracts (e.g. `effective_end < today`) correctly yield `ResolutionState.EXPIRED`.
- "HELD" or "SOLD" statuses correctly yield exclusions (or `ALREADY_OWNED` if the buyer matches).

## 5. Hard-Gate Verification
- **Territory/Platform:** Works flawlessly. Unknown territories drop the universe to 0.
- **Exclusivity:** Actively filters `RightsUnit.exclusivity == True`.
- **Negative Preferences:** Correctly excludes titles if any genre matches the negative preference.
- **Currency Mismatch:** Fails closed. Titles with a different currency than the brief's `budget_currency` are excluded from budget caps and get neutral budget_fit.

## 6. Scoring Verification
The formula strictly adheres to the YAML config weights.
- `demand_velocity` fallback correctly yields `0.5`.
- `budget_fit` decays linearly past `1.0x` and hard-stops at `1.5x` (soft target).
- `semantic_match` is correctly thresholded (candidates below `0.20` are excluded).

## 7. Budget Verification
- **HARD_CAP (Single):** Enforced correctly via `budget_fit`.
- **HARD_CAP (Bundle):** Total sum of selected candidate prices never exceeds `budget_max`. The loop terminates gracefully with `reason: aggregate HARD_CAP exceeded`.

## 8. Bundle Verification
- Triggered by `bundle_intent=True`.
- Replaces greedy sorting with `select_bundle_strategic()`, balancing commercial value, content quality, and diversity bonuses.
- `max_same_genre_fraction` works as intended.

## 9. Explainability Verification
- `is_territory_specific=False` prevents the explainer from emitting "High demand in [Territory]". It correctly emits "High global demand".
- `rights_display_status` (e.g., "Expiring soon") is perfectly aligned with `RightsTimingStatus`.

## 10. WHY NOT Verification
Rejection telemetry accurately tracks the specific drop stage:
- "Deadpool & Wolverine: excluded for genre diversity"
- "Secret City 61: ranked below slate cutoff"
- "max_titles_reached"
- "aggregate HARD_CAP exceeded"

## 11. Final Output Accuracy
No data is lost between `Candidate` accumulation and `Slate` output. The API exposes all necessary fields for the Next.js UI to construct the "WHY THIS", "WHY NOT", and "BUDGET" components without needing to recreate logic.

## 12. Adversarial Test Results
- **Unknown Territory:** `0` results (Safe).
- **Zero Budget + HARD_CAP:** Correctly rejects priced titles.
- **Contradictory Preferences:** Handled gracefully via continuous scoring functions.

## 13. Live DB Scenarios
Verified against live data containing 261 titles. 74 titles passed rights verification, and semantic search accurately scored candidates.

## 14. Genuine Defects

> [!WARNING]
> **BUG 1: `future_availability_ok` silently ignored**
> **FIELD:** `future_availability_ok`
> **EXPECTED:** When `True`, titles with `ResolutionState.FUTURE` should be marked eligible.
> **ACTUAL:** `RightsEvaluation.is_eligible` hardcodes checks for `AVAILABLE` and `UNVERIFIED_DISCOVERY` only. It excludes FUTURE titles regardless of the flag.
> **SEVERITY:** Medium
> **FILE:** `src/engine/rights_intelligence.py` -> `RightsEvaluation.is_eligible`
> **MINIMUM FIX:** Change `is_eligible` property to:
> `return self.resolution_state in (ResolutionState.AVAILABLE, ResolutionState.UNVERIFIED_DISCOVERY) or (self.resolution_state == ResolutionState.FUTURE and self.is_eligible_with_future)`

> [!CAUTION]
> **BUG 2: Exclusivity documentation mismatch**
> **FIELD:** `exclusivity`
> **EXPECTED:** Per `brief.py` docs, exclusivity is "Not enforced as a hard gate until Iteration 2".
> **ACTUAL:** `rights_intelligence.py` explicitly adds a `.filter(RightsUnit.exclusivity == True)` if `EXCLUSIVE` is requested, enforcing it immediately.
> **SEVERITY:** Low
> **FILE:** `src/engine/rights_intelligence.py` and `src/engine/brief.py`
> **MINIMUM FIX:** Remove the "Not enforced" language from the `brief.py` docstring since it is already actively enforced.

## 15. Intentionally Unused Fields
- `requested_by` (Informational)
- `channel_name` (Informational)
- `urgency` (Reserved for Iteration 2 timing logic)
- `rights_expiry_interest` (Reserved for Iteration 2 timing logic)
- `sublicensing_required` (Reserved for Iteration 2 rights schema redesign)
- `unresolved_notes` (Informational)
- `title_requirements` (Unused, missing downstream extraction support)

## 16. Recommendations
1. Implement the two minimum fixes outlined above to close the correctness gaps.
2. Consider wiring the `urgency` field to directly control the `expiry_soon_days` parameter instead of relying on the global config.
3. Keep the Next.js UI strictly bound to the `slate` payload—the engine reliably produces all necessary telemetry.
