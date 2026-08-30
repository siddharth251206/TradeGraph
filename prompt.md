/goal

Bring the current Recommendation Engine to the intended CEO contract by FIXING every genuine runtime architecture/correctness gap that prevents the engine from actually behaving as designed.

This is NOT another audit-only task.

The audit findings, runtime traces, StructuredBrief contract, DB lineage findings, and CEO requirements are the specification.

Your job is:

DISCOVER → VERIFY → IMPLEMENT → TEST → RE-VERIFY → FIX REMAINING GAPS → FREEZE

Do not stop after producing a report.

==================================================
PRIMARY OBJECTIVE
==================================================

The Recommendation Engine must behave as a deterministic, evidence-grounded B2B licensing recommendation brain.

Every buyer requirement entering StructuredBrief must either:

1. materially influence the appropriate engine stage,
2. be explicitly defined as provenance-only,
3. be explicitly defined as intentionally unused by product contract,

and never silently disappear.

Every final recommendation must be traceable:

StructuredBrief
→ stage decisions
→ DB records
→ Candidate
→ score contributions
→ ranking
→ optimizer decision
→ seller-visible explanation.

The engine remains the SINGLE SOURCE OF TRUTH.

==================================================
NON-NEGOTIABLE CEO CONTRACT
==================================================

1. HARD CONSTRAINTS MUST BE HARD

Unknown or ambiguous rights:
→ fail closed.

Territory:
→ exact rights territory.

Platform:
→ exact rights type.

Exclusivity:
→ enforce when requested.

Availability:
→ respect valid_from / valid_to.

Future availability:
→ respect future_availability_ok.

Expired / held / sold / blocked:
→ never leak into eligible candidates.

Budget currency mismatch:
→ fail closed.

HARD_CAP:
→ aggregate cost of the ENTIRE recommended slate must never exceed budget_max.

Talent constraints:
→ ANY and ALL semantics must be deterministic.

Negative preferences:
→ hard-gate currently supported negative dimensions.

Release year:
→ hard gate.

Subtitles / dubbing:
→ enforce according to the existing contract.

No candidate may bypass a hard gate later in the pipeline.

==================================================
2. STRUCTUREDBRIEF CONTRACT
==================================================

Trace EVERY StructuredBrief field through the actual runtime.

For each field determine:

source
→ consumer
→ stage
→ DB dependency
→ behavior
→ candidate effect
→ final output/provenance

If a field is intended to affect recommendations but currently does not:

FIX IT.

If a field is intentionally unused:

document it explicitly and do not fake implementation.

Do NOT silently classify broken behavior as "intentionally unused" merely to make the audit green.

Pay particular attention to:

- buyer_name
- territory
- platform
- exclusivity
- sublicensing_required
- language
- subtitles_required
- dubbing_required
- genres
- content_preferences
- positive_preferences
- requested_talent
- talent_match_type
- negative_preferences
- budget_max
- budget_currency
- budget_type
- release_year_min
- release_year_max
- max_titles
- similarity_titles
- semantic_intent
- urgency
- rights_expiry_interest
- future_availability_ok
- bundle_intent
- include_buyer_history

==================================================
3. RIGHTS ARCHITECTURE
==================================================

Canonical runtime rights source must be:

RightsUnit
+
RightsAvailability
+
RightsTypeLookup
+
Territory

Do NOT reintroduce rights_records.

If Redis RightsFilter / bitmap infrastructure is part of the intended architecture but is currently bypassed, determine whether it is actually required by the intended production contract.

If it is required for correctness/performance/architecture, wire it correctly.

If it is explicitly out of scope for the current production version, document that truthfully.

Do not leave two competing rights implementations that developers may assume are both active.

Ensure every evaluated title has a deterministic rights outcome.

Preserve:

- rights_unit_id
- rights_availability_id
- territory
- platform
- exclusivity
- availability status
- timing state
- price
- currency
- provenance

through the Candidate where applicable.

==================================================
4. CONTENT / SEMANTIC ENGINE
==================================================

Verify that the semantic stage actually consumes:

- semantic_intent
- content_preferences
- positive_preferences
- similarity_titles, IF this field is contractually intended to influence matching.

Do not claim semantic matching if the system is merely returning neutral fallback scores.

Fallback must be explicit:

semantic_fallback=true

and must never be presented as genuine semantic evidence.

If embeddings are unavailable:

fail safely according to the existing contract.

Do not invent similarity.

==================================================
5. DEMAND ENGINE
==================================================

Demand must follow:

Title
→ DemandFeature
→ territory-specific demand when available
→ GLOBAL fallback when unavailable
→ explicit provenance flag.

Never claim:

"High demand in India"

when the actual source is:

GLOBAL.

Expose:

demand_source
demand_territory
is_territory_specific
demand_is_fallback

where appropriate.

==================================================
6. TALENT ENGINE
==================================================

Implement and verify:

ANY:
candidate matches at least one requested talent.

ALL:
candidate matches every requested talent.

Preserve:

requested_talent
matched_talent
missing_talent
talent_match_type
talent_score

into the final candidate evidence.

The seller must be able to understand exactly why a title matched or failed talent requirements.

==================================================
7. SCORING
==================================================

Recommendation score must remain deterministic.

Use the existing configured weights.

Verify:

final_score =
semantic contribution
+
genre contribution
+
demand contribution
+
talent contribution
+
budget contribution
+
buyer-fit contribution
+ any other legitimately configured components.

Do not duplicate scoring logic in UI.

Do not invent new weights.

Do not alter weights merely to make benchmark results look better.

Expose exact raw components and weighted contributions for verification.

Ranking must be derived from actual engine score.

==================================================
8. BUDGET
==================================================

HARD_CAP means:

SUM(all selected title prices)
<= budget_max

for BOTH:

bundle_intent=true
bundle_intent=false

and regardless of whether selection is strategic or greedy.

Currency mismatch:
→ fail closed.

Soft target:
→ may exceed the target according to existing scoring semantics.

Expose:

budget_max
budget_currency
budget_type
selected_total
remaining_budget
selected_title_prices
rejected_due_to_budget

The engine must explain unused budget.

==================================================
9. BUNDLE OPTIMIZER
==================================================

When bundle_intent=true:

actually use the strategic optimizer.

Verify:

- value function
- diversity
- genre balancing
- anchor/direct-match roles
- aggregate budget
- max_titles
- rejected candidates
- rejection reasons
- stop reason.

Do not allow the optimizer to silently drop candidates without a reason.

==================================================
10. COMPLETE CANDIDATE ACCOUNTING
==================================================

This is CRITICAL.

For every recommendation run, construct a reconciliation:

INITIAL UNIVERSE
        ↓
RIGHTS EXCLUDED
        ↓
CONTENT / SEMANTIC EXCLUDED
        ↓
HARD CONSTRAINT EXCLUDED
        ↓
SCORED
        ↓
RANKED
        ↓
SELECTED
        ↓
SCORED BUT NOT SELECTED

Every candidate entering a stage must have a deterministic terminal outcome.

For candidates that are not selected, expose the strongest applicable reason.

Examples:

WRONG_TERRITORY
WRONG_PLATFORM
EXPIRED
HELD
SOLD
BLOCKED
FUTURE_NOT_ALLOWED
NEGATIVE_GENRE
LANGUAGE_MISMATCH
DUBBING_REQUIRED
SUBTITLE_REQUIRED
RELEASE_YEAR_MISMATCH
TALENT_MISMATCH
SEMANTIC_BELOW_THRESHOLD
CURRENCY_MISMATCH
AGGREGATE_BUDGET_EXCEEDED
MAX_TITLES_REACHED
LOWER_SCORE_THAN_SELECTED
GENRE_DIVERSITY_CONSTRAINT

No unexplained disappearance.

==================================================
11. WHY THIS / WHY NOT
==================================================

The backend must produce factual evidence for seller explainability.

WHY THIS must be generated from actual engine state:

- matched buyer requirements
- talent match
- genre match
- semantic relevance
- demand
- rights timing
- price
- commercial value
- bundle role.

WHY NOT must be generated from actual rejection telemetry.

Never generate explanations from assumptions.

Never let the UI invent reasons.

==================================================
12. SELLER PITCH
==================================================

Seller-facing explanations should answer:

WHY SHOULD I PITCH THIS TITLE?

HOW SHOULD I POSITION IT TO THE BUYER?

WHAT IS THE COMMERCIAL HOOK?

WHAT MUST I DISCLOSE?

WHAT MAKES THIS TITLE DIFFERENT FROM THE OTHER OPTIONS?

For bundles:

WHY THIS PACKAGE?

WHAT IS THE PACKAGE ECONOMICALLY?

WHAT BUDGET REMAINS?

WHY WERE OTHER TITLES NOT INCLUDED?

WHAT IS THE STRONGEST SALES ANGLE?

These are presentation layers over engine evidence.

Do not alter recommendation logic to create a nicer pitch.

==================================================
13. PROVENANCE
==================================================

Every seller-visible commercial claim must have backend evidence.

Expose lineage such as:

Title ID
RightsUnit ID
RightsAvailability ID
DemandFeature source
Demand territory
Demand fallback state
Price
Currency
Rights timing
Semantic fallback
Buyer-fit fallback
Score breakdown
Scoring weights/version

MOCK / DEVELOPMENT DATA must remain explicitly labelled where applicable.

==================================================
14. DATABASE TRUTH
==================================================

Use the live development PostgreSQL database to verify representative recommendations.

For selected titles independently query the DB and prove:

Title
→ RightsUnit
→ RightsAvailability
→ DemandFeature
→ Candidate
→ final slate.

Never modify DB data to manufacture passing scenarios.

==================================================
15. TESTING
==================================================

Create regression tests for every genuine defect fixed.

Tests must prove behavior, not implementation details.

Include adversarial tests for:

- unknown territory
- unknown platform
- exclusive vs non-exclusive
- future availability true/false
- expired rights
- held/sold rights
- negative preferences
- ANY talent
- ALL talent
- budget currency mismatch
- zero budget
- aggregate HARD_CAP
- soft budget target
- semantic fallback
- demand fallback
- release year
- localization
- bundle selection
- optimizer rejection reasons.

Run:

focused tests
→ engine tests
→ full pytest suite.

Never weaken a test simply to obtain green.

If an existing test is wrong, prove production behavior first and document the correction.

==================================================
16. PERFORMANCE
==================================================

Do not redesign the architecture solely to chase latency during this task.

Measure current warm/cold behavior.

Document realistic latency.

Do not claim <200ms guaranteed unless actually demonstrated.

==================================================
17. IMPLEMENTATION RULES
==================================================

MINIMUM REQUIRED CHANGES ONLY.

Do not:

- redesign the engine
- change scoring weights
- change ranking semantics
- alter DB data
- introduce UI business logic
- duplicate pipeline calculations
- modify legacy UI
- revive deprecated rights_records
- weaken tests
- refactor unrelated code.

But DO fix genuine contract violations.

If a component is genuinely required by the intended architecture and currently bypassed, fix the wiring rather than merely documenting the bypass.

==================================================
18. COMPLETION CRITERIA
==================================================

You are NOT done when the audit report says PASS.

You are done only when:

[ ] Every material StructuredBrief field has a verified contract.

[ ] Every hard constraint is fail-closed.

[ ] Future availability behaves correctly.

[ ] Rights lineage is preserved.

[ ] Demand provenance is truthful.

[ ] Talent ANY/ALL is correct.

[ ] Semantic signals actually behave according to contract.

[ ] Score math reconciles exactly.

[ ] Ranking follows actual scores.

[ ] Aggregate HARD_CAP works in every selection mode.

[ ] Bundle optimizer is accountable.

[ ] Every meaningful candidate rejection has a reason.

[ ] WHY THIS is evidence-backed.

[ ] WHY NOT is evidence-backed.

[ ] Seller pitch/disclosure evidence comes from engine state.

[ ] DB lineage can be independently verified.

[ ] API payload preserves required evidence.

[ ] No UI-side recommendation logic exists.

[ ] Regression tests cover every genuine fix.

[ ] Full test suite passes.

[ ] Final runtime scenarios confirm behavior against live DB.

==================================================
FINAL DELIVERABLE
==================================================

Produce:

docs/FINAL_ENGINE_READINESS.md

It must contain:

1. What was broken.
2. What was fixed.
3. Why each fix was necessary.
4. Exact files changed.
5. StructuredBrief field matrix.
6. Stage-by-stage runtime flow.
7. DB lineage.
8. Candidate accounting.
9. Scoring verification.
10. Budget verification.
11. Bundle verification.
12. WHY THIS / WHY NOT verification.
13. Seller explainability verification.
14. Adversarial tests.
15. Full test results.
16. Remaining intentional limitations.
17. Final verdict.

FINAL VERDICT MUST BE ONE OF:

READY
READY WITH DOCUMENTED LIMITATIONS
NOT READY

Do not call it READY merely because tests pass.

The implementation itself must satisfy the contract.

Continue until all genuine correctness gaps are fixed or explicitly proven to be outside the current product contract.