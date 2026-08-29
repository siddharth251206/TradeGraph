# FINAL SELLER UI REFINEMENT — SALES INTELLIGENCE WORKSPACE

We already have a working Next.js seller-facing UI in `ui/`.

DO NOT rebuild the UI from scratch.
DO NOT create another frontend.
DO NOT modify or revive the deprecated HTML UIs.
DO NOT edit `seller_panel.html`, `verification_panel.html`, or build on `local_ui.py`.
DO NOT change recommendation-engine business logic, scoring, ranking, rights logic, demand logic, bundle logic, or database data.

The existing RecommendationPipeline is the SINGLE SOURCE OF TRUTH.

Your job is to refine the EXISTING Next.js seller UI so that a real B2B content salesperson can understand, defend, and pitch every recommendation produced by the engine.

The UI must answer five questions:

1. WHY THIS?
2. HOW DO I PITCH IT?
3. WHAT DO I NEED TO DISCLOSE?
4. WHY NOT THE OTHER TITLES?
5. WHY IS THIS BUNDLE COMMERCIALLY GOOD?

The UI must expose evidence from the actual backend payload. It must NEVER recreate recommendation logic in React/TypeScript.

--------------------------------------------------
PHASE 0 — ORIENTATION / DO NOT TOUCH CODE YET
--------------------------------------------------

First inspect the repository and identify:

- current Next.js app
- current seller-facing page
- current components
- current API client
- current API response types
- current RecommendationPipeline
- current Slate / Candidate / RecommendationMetadata schemas
- existing seller explainability implementation
- existing verification/forensic telemetry
- deprecated HTML UIs

Explicitly establish the canonical UI entry point before editing anything.

The FINAL seller UI is the Next.js application under `ui/`.

Legacy UI files are reference/deprecated only.

Do not edit them.

Before implementation, produce a short internal map:

Next.js page
→ API call
→ RecommendResponse
→ Slate
→ candidate/title fields
→ explainability fields
→ bundle telemetry
→ verification/evidence fields

Only after this is understood should implementation begin.

--------------------------------------------------
PHASE 1 — SELLER EXPERIENCE
--------------------------------------------------

The seller workflow should feel like:

BUYER REQUEST
    ↓
UNDERSTOOD REQUIREMENTS
    ↓
RECOMMENDED CONTENT
    ↓
WHY THIS
    ↓
HOW TO PITCH
    ↓
WHAT TO DISCLOSE
    ↓
WHY NOT
    ↓
BUNDLE ECONOMICS
    ↓
EVIDENCE / PROOF

The seller should not need to understand Python, SQL, embeddings, or internal pipeline implementation.

Technical evidence should exist behind expandable sections.

The default view should be clean and commercial.

--------------------------------------------------
1. BUYER REQUEST SUMMARY
--------------------------------------------------

At the top of the results page show a concise buyer-request summary.

Example:

MBC Group
UAE · SVOD · Exclusive
Budget: $200K
Genres: Action · Thriller
Talent: Salman Khan
Max titles: 5

Also show important constraints when present:

- language
- negative preferences
- requested talent
- exclusivity
- budget type
- urgency
- future availability
- bundle intent

Do not infer or invent fields.

Render exactly what came from the StructuredBrief/API.

If the request came from a transcript, optionally show:

"AI understood the buyer as..."

This should expose the resulting StructuredBrief so the seller can verify what the system understood.

--------------------------------------------------
2. RECOMMENDATION CARDS — WHY THIS
--------------------------------------------------

Each recommendation card should answer:

"Why did the engine choose this title?"

Do NOT simply display generic text such as:

"High demand."

Instead create a concise evidence-backed explanation.

Example:

WHY THIS

• Matches the requested Action genre
• Requested talent: Salman Khan
• Exclusive AE SVOD rights are eligible
• Rights expire in 61 days
• Strong demand signal
• Price: $52K against a $200K soft target

Only display claims supported by actual backend fields.

Never manufacture reasons.

If a signal is fallback data, explicitly label it.

Example:

"Demand: Global fallback — no territory-specific AE demand record."

Never say:

"High demand in UAE"

unless the backend explicitly says the demand is territory-specific.

--------------------------------------------------
3. HOW TO PITCH
--------------------------------------------------

This is a major seller-facing feature.

The salesperson should receive a short, useful pitch based ONLY on actual engine evidence.

Example:

HOW TO PITCH

"Position this as a strong commercial action title for the UAE SVOD window. It directly matches the buyer's requested talent and genre, while the upcoming rights expiry gives you a timely reason to discuss the opportunity."

Then show:

SELLING POINTS

• Requested talent match
• Genre alignment
• Rights timing
• Demand
• Price/value
• Bundle role

CRITICAL RULE:

The pitch must NEVER invent:
- audience numbers
- revenue projections
- ratings
- box-office figures
- exclusivity claims
- local demand
- awards
- performance metrics
- commercial guarantees

unless those facts exist in the backend payload.

The pitch is a transformation of engine evidence into salesperson language, NOT a second recommendation model.

--------------------------------------------------
4. WHAT TO DISCLOSE
--------------------------------------------------

Create a highly visible but non-alarming disclosure section.

Separate:

IMPORTANT DISCLOSURES

Examples:

⚠ Rights are MOCK/DEVELOPMENT DATA and are not commercially confirmed.

⚠ Demand is based on GLOBAL data; territory-specific demand is unavailable.

⚠ Semantic similarity is using fallback scoring.

⚠ Buyer-history fit is unavailable/fallback.

Only show disclosures that are actually present in the backend state.

Do not overwhelm the seller with technical warnings.

Translate technical fallback states into clear commercial language.

Example:

Instead of:

semantic_fallback=true

show:

"Content similarity could not be fully evaluated; recommendation confidence is reduced."

But provide the technical flag inside Evidence.

--------------------------------------------------
5. WHY NOT
--------------------------------------------------

This is mandatory.

The seller needs to understand why attractive-looking titles did NOT make the final slate.

Create a "Why Not" section.

Group rejected titles by actual terminal reason.

Examples:

RIGHTS
12 titles excluded
- Territory rights unavailable
- Wrong platform
- Exclusive rights unavailable
- Expired rights

CONTENT
7 titles excluded
- Negative preference
- Semantic score below threshold
- Release-year constraint

COMMERCIAL
5 titles excluded
- Aggregate HARD_CAP exceeded
- Currency mismatch
- Budget constraint

BUNDLE OPTIMIZATION
4 titles considered but not selected
- Lower strategic value
- Genre diversity constraint
- Aggregate budget constraint
- max_titles reached

Every reason must come from backend telemetry.

Do NOT reconstruct the rejection logic in the UI.

If a title was rejected because:

aggregate HARD_CAP exceeded

display exactly that concept.

Do not write a guessed explanation like:

"Too expensive."

--------------------------------------------------
6. BUNDLE ECONOMICS
--------------------------------------------------

When `bundle_intent=true`, make the bundle commercially understandable.

Show:

PACKAGE VALUE

Selected titles: X
Total price: $X
Budget ceiling: $X
Unused budget: $X

Then:

BUNDLE STRATEGY

Anchor:
Title A

Volume / Supporting:
Title B
Title C
Title D

Show relevant bundle characteristics available from backend telemetry:

- commercial value
- content quality
- diversity
- efficiency
- price
- genre distribution
- strategic role
- rights timing

Explain unused budget.

Example:

"$12K remains unused because adding the next eligible title would exceed the aggregate HARD_CAP."

Only make this statement if the backend optimizer actually records that rejection reason.

Never imply the optimizer failed to spend the budget.

The goal is to show that unused budget can be intentional.

--------------------------------------------------
7. EVIDENCE DRAWER
--------------------------------------------------

Create a polished expandable "Evidence" / "Show proof" drawer for each recommendation.

The seller sees the commercial explanation by default.

The evidence drawer exposes the forensic truth.

Include where available:

DATA LINEAGE

Title
Title ID
RightsUnit ID
RightsAvailability ID
Rights data type
Territory
Platform
Exclusivity
Language
Availability start
Availability end
Rights timing status

DEMAND

Demand score
Demand source
Territory-specific vs GLOBAL
Fallback state

CONTENT

Semantic score
Semantic fallback
Genre match
Requested talent
Matched talent
Talent match type

SCORING

For every score component exposed by the backend:

component
raw value
weight
weighted contribution

Show the actual final-score calculation.

Example:

Semantic:
0.71 × 0.25 = 0.1775

Demand:
0.94 × 0.30 = 0.2820

Genre:
1.00 × 0.15 = 0.1500

...

Final:
0.6785

Then:

Score integrity: VERIFIED

IMPORTANT:

The UI must render the backend's scoring telemetry.

Do NOT reimplement the scoring formula in TypeScript.

If the backend does not expose something necessary, identify the missing backend field instead of recreating the calculation in the frontend.

--------------------------------------------------
8. TALENT EXPLANATION
--------------------------------------------------

For requested talent, make the semantics crystal clear.

Example:

REQUESTED TALENT

Salman Khan

MATCHED TALENT

Salman Khan

MATCH TYPE

ANY

RESULT

✓ Direct talent match

For multiple talents:

Requested:
Shah Rukh Khan
Salman Khan

Match type:
ANY

Matched:
Shah Rukh Khan

Explain:

"ANY means at least one requested talent matched."

For ALL:

"ALL requires every requested talent to match."

Never allow the UI to imply an ALL match when only one person matched.

--------------------------------------------------
9. RIGHTS EXPLANATION
--------------------------------------------------

Rights are one of the most important parts of this B2B product.

Make the rights status commercially readable.

Examples:

✓ Available now

⚠ Expiring soon — 47 days remaining

📅 Available from Sep 15

✕ Not available

Then expose the underlying evidence in the drawer:

RightsUnit ID
Availability ID
Territory
Platform
Exclusivity
Validity window
Resolution state
Rights data type

Mock/development rights must be clearly marked.

--------------------------------------------------
10. RANKING EXPLANATION
--------------------------------------------------

The seller should be able to understand why:

Title A is #1
Title B is #2
Title C is #3

Show:

Rank #1
Score 0.678

Nearest competitor:
0.621

Score advantage:
+0.057

Only if these values are provided by the backend.

Do not independently rank candidates in the frontend.

--------------------------------------------------
11. EMPTY RESULT EXPERIENCE
--------------------------------------------------

An empty slate should NOT simply say:

"No recommendations."

Instead show:

NO ELIGIBLE RECOMMENDATIONS

Then explain the actual funnel:

261 titles evaluated
↓
74 passed rights
↓
12 passed content
↓
0 passed final constraints

Then show the actual dominant rejection reasons.

Example:

Why nothing was recommended:

• 74 titles lacked matching rights
• 12 failed semantic requirements
• 5 exceeded the hard budget
• 3 failed requested talent

Only show numbers supplied by backend telemetry.

If no telemetry exists for a particular stage, do not invent numbers.

--------------------------------------------------
12. CONFIDENCE / DATA QUALITY
--------------------------------------------------

Create a simple recommendation confidence indicator based on backend fallback state.

Do NOT invent a new confidence formula.

Use existing engine signals.

Example:

HIGH CONFIDENCE
All major dimensions backed by actual data.

MEDIUM CONFIDENCE
One major signal uses fallback data.

LOW CONFIDENCE
Multiple core dimensions use fallback data.

The exact classification must either come from the backend or be explicitly derived from existing backend-provided confidence state.

Do not create a new scoring system.

--------------------------------------------------
13. DESIGN
--------------------------------------------------

The UI should look like a serious B2B sales application.

Not:
- developer dashboard
- debug console
- generic AI chatbot
- admin panel
- toy recommendation app

Prioritize:

- clean hierarchy
- excellent typography
- restrained color usage
- clear status indicators
- strong whitespace
- compact but information-dense cards
- obvious actions
- expandable evidence
- seller-friendly language

The primary screen should emphasize:

RECOMMEND
WHY THIS
HOW TO PITCH
WHAT TO DISCLOSE
WHY NOT

Technical evidence should be one interaction away.

--------------------------------------------------
14. INPUT MODES
--------------------------------------------------

Preserve the existing two input modes.

MODE A — TRANSCRIPT

Seller pastes buyer conversation/transcript.

Pipeline:

Transcript
→ Stage 1
→ StructuredBrief
→ RecommendationPipeline
→ Slate

MODE B — STRUCTURED BRIEF

Seller/developer pastes StructuredBrief JSON.

Pipeline:

StructuredBrief
→ RecommendationPipeline
→ Slate

The StructuredBrief mode is a development/testing bypass.

Do not remove it.

Make it easy to switch between the two.

--------------------------------------------------
15. API / ARCHITECTURE RULES
--------------------------------------------------

CRITICAL:

RecommendationPipeline remains the single source of truth.

The Next.js UI must NOT:

- calculate recommendation scores
- calculate eligibility
- filter titles
- determine rights
- determine demand
- decide talent matches
- decide bundle membership
- calculate ranking
- invent rejection reasons
- infer missing DB values

The UI may:

- format
- group
- visualize
- summarize
- explain
- display
- expand/collapse
- translate technical telemetry into seller-friendly language

If required evidence does not exist in the API:

STOP and identify the missing API telemetry.

Do not fake it in the UI.

--------------------------------------------------
16. BACKEND CHANGES
--------------------------------------------------

Prefer ZERO backend changes.

If the UI requires a piece of evidence that genuinely exists in the engine but is not exposed by the API:

1. Identify the exact source field.
2. Add the smallest possible API serialization change.
3. Do not alter engine behavior.
4. Add a focused API test.
5. Verify the value matches the engine exactly.

Do not add duplicated calculations.

--------------------------------------------------
17. TESTING
--------------------------------------------------

Create/extend UI tests for:

1. Why This renders actual engine evidence.
2. Seller pitch contains only supported claims.
3. Fallback disclosures are shown correctly.
4. Global demand is never displayed as territory-specific.
5. Why Not renders actual rejection reasons.
6. Aggregate HARD_CAP and unused budget are displayed correctly.
7. Talent ANY/ALL semantics are correctly represented.
8. Rights lineage is displayed correctly.
9. Score integrity is represented using backend telemetry.
10. Empty slate explains the actual funnel.
11. StructuredBrief input works.
12. Transcript input works.
13. UI does not duplicate recommendation logic.

Run:

- UI tests
- backend/API tests if API serialization changes
- relevant existing engine tests
- full test suite if practical

Do not weaken or delete existing tests.

--------------------------------------------------
18. FINAL ACCEPTANCE CRITERIA
--------------------------------------------------

Do not declare completion until a real StructuredBrief has been run through the actual API and rendered in the Next.js UI.

Verify at least these scenarios:

A. Broad commercial request
B. Exact talent request
C. Hard budget request
D. Exclusive rights request
E. Negative preferences
F. Strategic bundle
G. Future availability
H. Missing/Global demand fallback
I. No-result request

For each scenario verify:

StructuredBrief
→ actual pipeline
→ actual API response
→ actual UI

The seller-facing screen must allow me to answer:

WHY THIS TITLE?

WHY THIS BUNDLE?

HOW DO I PITCH IT?

WHAT SHOULD I DISCLOSE?

WHY DIDN'T THIS OTHER TITLE MAKE IT?

HOW MUCH OF THE BUDGET WAS USED?

WHY IS ANY BUDGET LEFT?

CAN I PROVE WHERE THIS RECOMMENDATION CAME FROM?

If any answer cannot be proven from backend telemetry, report the exact missing evidence rather than inventing it.

--------------------------------------------------
FINAL RULE
--------------------------------------------------

DO NOT optimize for "looks good".

Optimize for:

SELLER USEFULNESS
+
TRUTHFUL EXPLAINABILITY
+
EVIDENCE
+
COMMERCIAL ACTIONABILITY

The finished product should make a salesperson feel:

"I understand why the engine chose this.
I know how to sell it.
I know what caveats to disclose.
And if someone challenges the recommendation, I can show them the evidence."

First inspect the existing Next.js implementation.
Then implement the minimum necessary refinements.
Then test against the real API.
Then report exactly what was changed and what evidence is now visible.