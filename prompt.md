/goal

Perform a COMPLETE BLACK-BOX + WHITE-BOX CONTRACT AUDIT of the recommendation engine starting from StructuredBrief and ending at the seller-visible recommendation output.

This is NOT a general code review.

The objective is to prove that the recommendation engine actually uses the buyer's StructuredBrief correctly, that every pipeline stage performs its intended job, and that the final recommendations are accurate, explainable, deterministic, rights-safe, budget-safe, and grounded in the real database.

DO NOT modify production logic during the initial audit.

First inspect, trace, execute, and report.

Only after the audit is complete may you propose or implement fixes, and only for genuine correctness gaps.

==================================================
AUTHORITATIVE ARCHITECTURE
==================================================

StructuredBrief
→ RecommendationPipeline
→ Rights Intelligence
→ Content Intelligence
→ Demand Intelligence + Scoring
→ Slate / Bundle Optimization
→ Explainability
→ API response
→ Seller UI

The RecommendationPipeline is the single source of truth.

The database is the source of factual data.

The UI must never recreate recommendation logic.

==================================================
PHASE 1 — REPOSITORY / ARCHITECTURE DISCOVERY
==================================================

Inspect ONLY the files necessary to understand the current production path.

Start with:

@src/engine/brief.py
@src/engine/types.py
@src/engine/pipeline.py
@src/engine/rights_intelligence.py
@src/engine/rights_domain.py
@src/engine/stage3_content_intelligence.py
@src/engine/stage4_demand_intelligence.py
@src/engine/demand_features.py
@src/engine/stage5_recommendation_engine.py
@src/engine/bundle_optimizer.py
@src/engine/explainer.py
@src/api/routes/recommend.py
@src/api/schemas/recommend.py

Then inspect DB models only as required:

@src/db/models.py

Do NOT scan unrelated directories.

Do NOT inspect deprecated UI files unless necessary to prove they are not on the active path.

==================================================
PHASE 2 — STRUCTURED BRIEF FIELD CONTRACT AUDIT
==================================================

Enumerate EVERY field currently present in StructuredBrief.

For EACH field, determine:

1. Where is it defined?
2. Where is it populated?
3. Which pipeline stage consumes it?
4. Which exact function consumes it?
5. What decision/score/constraint does it influence?
6. Does it reach the final Candidate/Slate?
7. Is it visible in the final API response where appropriate?
8. Is it intentionally metadata-only?
9. Is it currently unused?
10. If unused, is that intentional and documented?

Create a field-level matrix:

FIELD
→ SOURCE
→ CONSUMER
→ STAGE
→ EFFECT
→ FINAL OUTPUT
→ STATUS

STATUS must be one of:

PASS
INTENTIONALLY UNUSED
PARTIAL
BUG

Do not mark something PASS merely because the field is copied through a dataclass.

It must actually influence the intended engine behavior where the architecture says it should.

Pay particular attention to:

buyer_name
requested_by
territory
platform
exclusivity
budget_max
budget_currency
budget_type
language/languages
genres
content_preferences
negative_preferences
positive_preferences
requested_talent
talent_match_type
target_demographic
release_year_min
release_year_max if present
max_titles
bundle_intent
bundle_size_preference
similarity_titles
semantic_intent
urgency
future_availability_ok if present
include_buyer_history
previous_request_id
rights_expiry_interest
provenance
any other current StructuredBrief fields

==================================================
PHASE 3 — STAGE-BY-STAGE EXECUTION TRACE
==================================================

Construct multiple realistic StructuredBriefs yourself.

Do NOT use only one happy-path brief.

Create briefs designed specifically to isolate individual fields.

At minimum test:

A. Rights isolation
territory + platform + exclusivity + language

B. Budget isolation
hard cap + currency

C. Content isolation
genres + positive preferences + negative preferences

D. Talent isolation
requested_talent + ANY

E. Semantic isolation
semantic_intent + similarity_titles

F. Demand isolation
territory + demand-driven request

G. Timing isolation
urgency + rights expiry

H. Bundle isolation
bundle_intent + budget + max_titles

I. Impossible request
constraints deliberately impossible

J. Mixed realistic commercial request
multiple simultaneous constraints

For EVERY scenario record the funnel:

active titles
→ rights evaluated
→ rights eligible
→ semantic candidates
→ scored candidates
→ final slate
→ bundle selection if applicable

Then explain every major drop.

==================================================
PHASE 4 — FIELD MUTATION TESTING
==================================================

This is critical.

For important StructuredBrief fields, perform controlled mutations.

Example:

Brief A:
platform = SVOD

Brief B:
platform = LINEAR

Run both against the same DB.

Determine whether the candidate universe changes as expected.

Repeat for:

territory
platform
exclusivity
language
budget
negative_preferences
genres
requested_talent
urgency
bundle_intent

For each mutation answer:

DID THE OUTPUT CHANGE?

If yes:
WHAT changed?

If no:
SHOULD it have changed?

This detects fields that are technically passed through the pipeline but functionally ignored.

==================================================
PHASE 5 — DATABASE GROUNDING
==================================================

For selected recommendations, trace:

Title
→ RightsUnit
→ RightsAvailability
→ RightsEvaluation
→ Candidate
→ Slate

Verify the actual DB values.

For each selected title verify:

territory
rights_type
platform
language
exclusivity
valid_from
valid_to
availability_from
availability_until
availability_status
price
currency
contract/source
data_type

Demand:

DemandSignal
→ DemandFeature
→ Candidate

Verify whether demand is:

territory-specific
OR
GLOBAL fallback

Never treat GLOBAL as local demand.

Content:

Title/content profile
→ embedding/content score
→ Candidate

Talent:

requested talent
→ actual title cast/talent data
→ matched talent
→ talent score

==================================================
PHASE 6 — SCORING VERIFICATION
==================================================

Trace the exact scoring formula used by production.

Do NOT recreate a separate formula.

Capture:

each sub-score
each weight
each contribution
final score
ranking

For several candidates manually verify:

sum(actual contributions) == actual final_score

within the engine's legitimate precision tolerance.

Then verify ranking:

candidate A ranked above B

ONLY if the actual final score/value/optimizer logic supports it.

Identify:

- score inflation
- ignored scores
- stale weights
- duplicated factors
- fallback scores incorrectly treated as real evidence
- fields that should affect scoring but don't

==================================================
PHASE 7 — HARD-GATE VERIFICATION
==================================================

Verify hard constraints are truly hard.

Test:

unknown territory
wrong platform
wrong exclusivity
wrong language
expired rights
unavailable rights
blocked availability
negative preference
talent constraint
hard budget
currency mismatch
semantic minimum if applicable

For every hard-gated candidate verify:

candidate excluded
AND
candidate cannot re-enter later through semantic search, scoring, or bundle optimization.

This must be fail-closed.

==================================================
PHASE 8 — AGGREGATE BUDGET VERIFICATION
==================================================

For HARD_CAP:

sum(selected title prices) <= budget_max

must ALWAYS hold.

Test both:

bundle_intent=false
bundle_intent=true

Also test:

multiple affordable titles
one expensive title
mixed prices
currency mismatch
exactly-at-cap
slightly-over-cap

Verify why unused budget remains.

Do not accept an explanation such as "optimizer chose not to spend it" unless actual optimizer evidence supports that.

==================================================
PHASE 9 — BUNDLE VERIFICATION
==================================================

When:

bundle_intent=true

verify:

strategic_value_function is actually invoked.

Verify:

- bundle value components
- selection order
- anchor/role assignment
- diversity behavior
- aggregate budget
- max_titles
- rejection reasons
- stop reason

Prove that strategic mode is materially different from simply sorting candidates by final_score.

If bundle_intent=false:

verify strategic optimizer is NOT accidentally activated.

==================================================
PHASE 10 — EXPLAINABILITY VERIFICATION
==================================================

For every selected candidate verify the seller-visible explanation is grounded in actual engine evidence.

WHY THIS must correspond to facts.

Examples:

"High global demand"
ONLY if actual demand provenance is GLOBAL and score supports it.

"High demand in India"
ONLY if actual IN demand exists.

"Rights expire in 47 days"
ONLY if actual RightsAvailability/RightsUnit timing supports it.

"Requested talent matched"
ONLY if actual talent match exists.

"Within budget"
ONLY if actual price/currency/aggregate budget supports it.

Verify:

WHY THIS
HOW TO PITCH
WHAT TO DISCLOSE

Do not accept generic explanations that are disconnected from the actual scoring/rights state.

==================================================
PHASE 11 — WHY NOT VERIFICATION
==================================================

For scored-but-not-selected candidates, trace the actual terminal reason.

Examples:

RIGHTS
CONTENT
BUDGET
BUNDLE OPTIMIZATION
MAX TITLES
DIVERSITY
LOW SCORE
SEMANTIC THRESHOLD

The UI must never invent rejection reasons.

Verify that rejection telemetry corresponds to the actual branch that rejected the candidate.

==================================================
PHASE 12 — FINAL OUTPUT ACCURACY
==================================================

For several complete scenarios compare:

StructuredBrief
VS
actual engine decisions
VS
API response
VS
seller-visible output

Check for information loss between:

StructuredBrief
→ Candidate
→ Slate
→ API schema
→ UI

Every seller-visible claim must be traceable back to engine state.

==================================================
PHASE 13 — ADVERSARIAL TESTING
==================================================

Create adversarial briefs designed to expose bugs.

Examples:

- exclusive + non-exclusive conflict
- unknown platform
- unknown territory
- budget currency mismatch
- budget exactly equal to title price
- budget smaller than every title
- negative preference matching a genre
- requested talent that doesn't exist
- requested talent ANY
- requested talent ALL if supported
- expired rights
- future rights
- no semantic model
- no demand data
- bundle with impossible budget
- bundle with one obvious anchor
- max_titles = 1
- max_titles smaller than strategic bundle preference
- contradictory preferences

Verify the engine fails safely rather than guessing.

==================================================
PHASE 14 — REAL LIVE-DB TEST
==================================================

Use the LIVE development DB.

Do NOT modify DB data.

Generate at least 10 realistic StructuredBrief scenarios based on the actual DB coverage.

Choose scenarios where the DB contains meaningful matching data.

Run them through RecommendationPipeline directly.

Record actual outputs.

Then independently inspect the underlying records for the top recommendations.

The purpose is to verify that recommendations are actually grounded in current DB data rather than assumptions from documentation.

==================================================
PHASE 15 — FINAL AUDIT REPORT
==================================================

Produce a markdown report:

docs/structured_brief_engine_contract_audit.md

Include:

1. Executive verdict
2. StructuredBrief field matrix
3. Stage-by-stage pipeline verification
4. DB lineage verification
5. Hard-gate verification
6. Scoring verification
7. Budget verification
8. Bundle verification
9. Explainability verification
10. WHY NOT verification
11. Final output verification
12. Adversarial test results
13. Live DB scenarios
14. Genuine defects
15. Intentionally unused fields
16. Recommendations

For every defect provide:

FIELD / COMPONENT
EXPECTED BEHAVIOR
ACTUAL BEHAVIOR
REPRODUCTION
SEVERITY
EXACT FILE/FUNCTION
MINIMUM FIX

==================================================
IMPORTANT RULES
==================================================

DO NOT modify recommendation logic during the audit.

DO NOT modify DB data.

DO NOT weaken tests.

DO NOT change scoring merely because a recommendation "looks wrong".

DO NOT judge accuracy by intuition alone.

Use actual DB evidence + actual pipeline behavior.

DO NOT trust stale CLAUDE.md counts.

DO NOT resurrect deprecated rights_records logic.

DO NOT modify the old HTML UI.

Do not spend tokens scanning unrelated files.

Do not create speculative abstractions.

Do not fix things that are merely optimization preferences.

Distinguish:

CORRECTNESS BUG
from
DATA COVERAGE LIMITATION
from
OPTIMIZATION OPPORTUNITY
from
INTENTIONALLY UNUSED FIELD

Most importantly:

DO NOT declare success merely because tests pass.

A test can pass while a StructuredBrief field is silently ignored.

The central question is:

"Does every buyer requirement represented in StructuredBrief reach the correct stage, influence the intended decision, survive into the final recommendation where appropriate, and produce a truthful seller-visible explanation?"

Prove it with code tracing + controlled mutations + live DB execution.

Do not stop after finding the first issue.

Continue until the complete field/stage/output contract has been audited.