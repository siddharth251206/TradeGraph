# Fallback Recommendation Behavior

## Old Behavior
When a requested intent had insufficient matching inventory (e.g., asking for "True Crime" when the catalog only contained Action/Comedy blockbusters), the engine silently assigned the FILLER role to the most popular available titles to fulfill the requested slate size. The UI rendered this generic role, but there was no explicit communication to the buyer that these titles were merely commercial substitutes rather than actual direct matches for their requested genre/intent.

## New Behavior
The engine now explicitly segregates commercially attractive fallbacks from direct matches.
When a title is appended to the slate purely because of demand or star power (having failed semantic and genre matching thresholds), it is assigned the COMMERCIAL_ALTERNATIVE role.
The WHY THIS rationale has been updated to explicitly state the pivot reason:
*"No direct True Crime + Documentary inventory was available. This alternative is surfaced because of strong commercial demand."*

## Direct-Match Definition
A DIRECT MATCH is a candidate that satisfies the buyer's requested content. It achieves this by meeting strong semantic match thresholds (>= 0.60) AND strong structured genre overlap (>= 0.80), or by explicitly satisfying a hard "must-have" talent requirement.

## Fallback Definition
A COMMERCIAL ALTERNATIVE is a candidate that fails the moderate semantic (>= 0.40) or partial genre (>= 0.01) thresholds but is included in the slate because it is legally eligible and possesses enough raw demand velocity / star power to warrant pitching as an alternative revenue driver.

## WHY THIS Behavior
For COMMERCIAL_ALTERNATIVE candidates, the explanation engine drops the generic "Eligible recommendation" text and explicitly pivots the conversation:
*"No direct [Requested Genres] inventory was available. This alternative is surfaced because of strong commercial demand."*

## WHY NOT Behavior
The rejection telemetry (WHY NOT) was inspected and verified to be entirely truthful. It accurately reports when titles are excluded due to rights blockage, budget constraints, or ranking below the commercial slate cutoff. It does not hallucinate false matches.

## API/UI Representation
The Candidate role assignment was updated from "filler" to "commercial_alternative".
The API natively exposes this as slate_role.
The Next.js frontend UI (RecommendationCard.tsx) natively ingests this slate_role, safely falling back to a neutral gray pill displaying "Role: COMMERCIAL ALTERNATIVE". No frontend deployment is required to support this semantic change.

## Regression Test Results
A new test suite (	ests/test_fallback_behavior.py) was implemented, verifying:
- **A. Direct matches:** Correctly identified as direct_match or partial_match.
- **B. No direct inventory:** Appropriately categorized as commercial_alternative with explicit pivot rationale.
- **C. Rights-ineligible titles:** Properly excluded from the slate.
- **D. Negative preferences:** Remain strictly excluded.
- **E. Bundle limits:** Maintained within budget and max-title constraints.
- **F. WHY THIS:** Successfully differentiates direct recommendations from commercial fallbacks.
*All tests (including the full legacy test suite) passed successfully.*

## Exact Files Changed
1. src/engine/stage5_recommendation_engine.py (Assigned commercial_alternative role instead of iller).
2. src/engine/explainer.py (Updated generate_seller_pitch to intercept the commercial_alternative role and inject the explicit fallback rationale string).
3. 	ests/test_fallback_behavior.py (Added focused regression tests).
