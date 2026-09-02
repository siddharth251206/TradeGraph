You are preparing the FINAL ENGINEERING HANDOVER DOCUMENTATION for the Recommendation Engine.

This documentation will be handed over to another developer/team who may need to:
1. Understand the complete architecture
2. Run the system locally
3. Maintain/debug it
4. Modify individual stages safely
5. Understand exactly how recommendations are produced
6. Understand the database/schema and data lineage
7. Reproduce the scoring and filtering mathematically
8. Understand what is implemented vs what is intentionally not implemented
9. Continue development without depending on the original developer

THIS IS A CODEBASE DOCUMENTATION / FORENSIC TASK.

==================================================
CORE RULE — DOCUMENT THE ACTUAL SYSTEM
==================================================

DO NOT write an idealized architecture.

DO NOT assume that something is implemented just because:
- it exists in a schema
- it exists in a model
- it exists in documentation
- it exists in YAML
- it sounds architecturally correct
- it was discussed in meetings

The source of truth is the CURRENT RUNTIME CODE + CURRENT DATABASE + CURRENT CONFIGURATION.

For every important claim, trace it through the actual implementation.

If something exists in the database/schema but is NOT consumed by the runtime pipeline, explicitly label it:

"STORED BUT NOT CURRENTLY USED BY RUNTIME"

If something is parsed but does not affect recommendation results, explicitly say so.

If something is deprecated/dead code, explicitly document it.

If documentation and implementation disagree, document the IMPLEMENTATION as authoritative and flag the documentation discrepancy.

NEVER INVENT formulas, thresholds, weights, defaults, data sources, or behavior.

==================================================
PHASE 1 — FORENSICALLY MAP THE REPOSITORY
==================================================

First inspect the entire repository structure.

Identify:

- application entrypoints
- API routes
- pipeline/orchestrator
- all recommendation stages
- database models
- database migrations/schema
- repositories/data-access layer
- configuration files
- YAML/JSON configuration
- scoring configuration
- embedding/vector-search implementation
- LLM integration
- prompts
- tests
- scripts
- ETL/data ingestion
- seed data
- demand ingestion
- rights ingestion
- frontend/UI
- environment/configuration requirements
- Docker/deployment configuration if present
- deprecated/unused modules

Create a dependency/runtime map.

Do not start writing the final documentation until you understand how a request actually travels through the system.

==================================================
PHASE 2 — TRACE ONE REQUEST END-TO-END
==================================================

Trace an actual recommendation request from:

Buyer Transcript
    ↓
Stage 1 Buyer Intelligence
    ↓
StructuredBrief
    ↓
Stage 2 Rights Intelligence
    ↓
Eligible Universe
    ↓
Stage 3 Content Intelligence
    ↓
Semantic Candidates
    ↓
Stage 4 Demand + Scoring
    ↓
Scored Candidates
    ↓
Stage 5 Slate / Bundle Optimizer
    ↓
Stage 6 Explainability
    ↓
Seller Output

For EVERY stage document:

- purpose
- input
- exact input schema
- processing logic
- output schema
- database tables accessed
- configuration accessed
- external services accessed
- algorithms
- formulas
- thresholds
- filters
- fallbacks
- failure behavior
- ordering/ranking behavior
- what information is passed to the next stage
- what information is discarded
- tests covering the behavior

Also identify the exact source files/functions/classes responsible for each operation.

==================================================
PHASE 3 — STAGE 1: BUYER INTELLIGENCE
==================================================

Document exactly how the transcript becomes StructuredBrief.

Include:

- LLM/model used
- prompt location
- prompt behavior/rules
- StructuredBrief schema
- every field
- field meaning
- extraction rules
- normalization rules
- defaults
- handling of unknown information
- handling of contradictions
- handling of replacements/corrections in conversation
- handling of seller suggestions
- handling of negative preferences
- handling of talent
- handling of similarity/reference titles
- handling of genres
- handling of territory
- handling of platforms
- handling of exclusivity
- handling of language/localization
- handling of availability window
- handling of future availability
- handling of buyer ownership
- handling of budget
- handling of currency
- handling of unresolved/ambiguous information

IMPORTANT:

Explicitly explain which fields are:
- requirements
- preferences
- optional signals
- unresolved information

Explain exactly how unknown differs from false/zero/empty.

Document the exact StructuredBrief JSON/schema.

==================================================
PHASE 4 — STAGE 2: RIGHTS INTELLIGENCE
==================================================

Document the complete rights eligibility process.

Explain:

- RightsUnit
- RightsAvailability
- RightsTypeLookup
- Territory
- platform
- exclusivity
- availability status
- availability windows
- future availability
- buyer ownership
- reserved/deal ownership
- rights provenance

Document the exact eligibility algorithm.

For every condition, show:

INPUT → CONDITION → RESULT

Example format:

territory mismatch
→ excluded

platform mismatch
→ excluded

exclusive requirement + non-exclusive rights
→ excluded

future availability + future_availability_ok=false
→ excluded

future availability + future_availability_ok=true
→ eligible

Do NOT use the example above unless verified in code.

Document:
- all statuses
- all eligibility flags
- all exclusion reasons
- date comparisons
- future availability behavior
- ownership behavior
- exclusivity behavior
- unknown/unverified behavior
- rights price source
- provenance

Explain exactly which DB rows are used.

Also identify any rights-related tables that exist but are NOT used by runtime.

==================================================
PHASE 5 — STAGE 3: CONTENT INTELLIGENCE
==================================================

Document:

- embedding model
- embedding generation
- embedding storage
- vector index
- similarity search
- semantic intent generation
- positive preferences
- similarity/reference titles
- genres
- negative preferences
- localization
- talent
- candidate generation
- candidate filtering

MOST IMPORTANT:

Trace exactly how `similarity_titles` affect the embedding.

If the implementation combines:
- semantic text embedding
- reference-title embeddings

document the EXACT mathematical formula.

For example, if applicable:

final_embedding =
normalize(
    α * text_embedding
    +
    β * reference_embedding
)

But ONLY write this if confirmed from code.

Document:
- alpha/beta values
- reference embedding aggregation
- unknown reference behavior
- empty reference behavior
- normalization
- cosine similarity/distance
- top-K behavior
- candidate limits

Document how negative preferences are used.

Document exactly how genre matching is calculated.

Document talent matching.

Document localization matching.

==================================================
PHASE 6 — STAGE 4: DEMAND + SCORING
==================================================

This section MUST be extremely detailed.

Document every signal contributing to the score.

For every signal explain:

- source
- database table
- column
- transformation
- normalization
- freshness
- fallback
- final value
- weight
- interaction with other signals

Document Demand Velocity completely.

If implemented, document:

1. raw DemandSignal ingestion
2. rank normalization
3. popularity normalization
4. source aggregation
5. geographic resolution
6. GLOBAL fallback
7. neutral fallback
8. freshness decay
9. final demand velocity

Include the EXACT formulas from the implementation.

Example structure:

Rank normalization:
...

Popularity normalization:
...

Multi-source aggregation:
...

Freshness weighting:
...

Final Demand Velocity:
...

Then document the FINAL recommendation score formula.

DO NOT infer it.

Find the exact current scoring configuration/code and document:

Score =
w1 × semantic
+ w2 × genre
+ w3 × demand
+ ...

Include:
- every weight
- every component
- normalization range
- missing-data behavior
- fallback behavior
- hard filters
- soft scoring
- tie-breaking
- ranking

If there are multiple scoring tiers/formulas/configurations, explain exactly when each one is used.

==================================================
PHASE 7 — COMMERCIAL ALTERNATIVES / FALLBACKS
==================================================

Document the exact fallback behavior.

Explain:

- when direct matches are unavailable
- semantic thresholds
- genre thresholds
- demand thresholds
- commercial alternative classification
- whether alternatives are ranked differently
- whether alternatives can enter the final slate
- rationale generation
- how the UI distinguishes direct matches from alternatives

Do not call something a "fallback" unless the code actually behaves as a fallback.

Document the exact classification/rationale logic.

==================================================
PHASE 8 — STAGE 5: SLATE / BUNDLE OPTIMIZER
==================================================

Document:

- max titles
- bundle size
- budget constraint
- currency handling
- HARD_CAP
- diversity
- genre diversity
- ranking inputs
- optimization algorithm
- constraint ordering
- rejection reasons
- how titles are added/removed
- deterministic behavior
- tie-breaking

Give mathematical representation of the optimization/constraints where applicable.

Explain the difference between:

HARD CONSTRAINTS
vs
SOFT PREFERENCES

Document the exact order in which constraints are applied.

==================================================
PHASE 9 — STAGE 6: EXPLAINABILITY
==================================================

Document how the system generates:

- WHY THIS
- WHY NOT
- HOW TO PITCH
- WHAT TO DISCLOSE

Determine whether explanations are:

- deterministic
- LLM-generated
- template-generated
- hybrid

Do not assume.

Document the exact SellerPitch schema.

For each explanation field explain:

- source data
- generation logic
- allowed information
- caveats
- provenance
- whether hallucination is possible
- whether recommendation logic is re-created by the UI

IMPORTANT:

The UI must NOT independently recreate recommendation logic.

Document exactly what comes from the engine and what the frontend merely displays.

==================================================
PHASE 10 — DATABASE ARCHITECTURE
==================================================

Create a complete database documentation section.

For EVERY relevant table document:

TABLE NAME
Purpose
Primary Key
Foreign Keys
Important Columns
Column Meaning
Indexes
Relationships
Who writes to it
Who reads from it
When it is read
Whether it affects recommendations

At minimum investigate:

- Title
- RightsUnit
- RightsAvailability
- RightsTypeLookup
- Territory
- DemandFeature
- DemandSignal
- BuyerAccount
- BuyerProfile
- RecommendationRequest
- RecommendationResult
- Conversation
- RecommendationFeedback
- BitmapVersion
- RightsEvaluationLog
- rights_audit_log
- SourceRegistry
- SourceRun
- TitleSourceMap
- rights_records

BUT DO NOT ASSUME ALL OF THESE ARE CURRENTLY ACTIVE.

For each one classify:

RUNTIME INPUT
RUNTIME OUTPUT
API/PERSISTENCE ONLY
OFFLINE/ETL
DEPRECATED/UNUSED

Create an actual data lineage diagram:

DB TABLE
   ↓
Repository/query
   ↓
Pipeline stage
   ↓
Field/signal
   ↓
Recommendation decision

This is critical.

==================================================
PHASE 11 — DATABASE → ENGINE LINEAGE AUDIT
==================================================

Create a dedicated section answering:

"Is the data in the database actually being used correctly?"

For every important DB field:

TABLE.COLUMN
→ consumed by which function?
→ consumed at which stage?
→ transformed how?
→ affects which output?
→ directly affects ranking/filtering/explanation?
→ not used?

Explicitly identify:

1. DB fields that affect eligibility
2. DB fields that affect semantic search
3. DB fields that affect scoring
4. DB fields that affect optimization
5. DB fields that affect explainability
6. DB fields that are stored but unused
7. fields parsed but never consumed
8. deprecated data paths

Do not hide unused fields.

==================================================
PHASE 12 — CONFIGURATION
==================================================

Document every configuration that affects recommendation behavior.

Especially:

- scoring_weights.yaml
- thresholds
- limits
- feature flags
- environment variables
- model configuration
- embedding configuration
- database configuration
- API configuration

For each configuration:

NAME
Location
Purpose
Default
Allowed values
Runtime consumer
What happens if changed

Clearly identify FROZEN/LOCKED logic vs configurable logic.

==================================================
PHASE 13 — API CONTRACTS
==================================================

Document all important API endpoints.

For each:

METHOD
PATH
Purpose
Request schema
Response schema
Errors
Authentication if applicable
Pipeline stages invoked
DB writes
DB reads

Include a full example request and response.

Ensure the examples match the CURRENT code.

==================================================
PHASE 14 — FRONTEND / SELLER UI
==================================================

Document:

- frontend architecture
- important components
- API integration
- recommendation card
- SellerPitch rendering
- WHY THIS
- WHY NOT
- HOW TO PITCH
- WHAT TO DISCLOSE
- evidence/provenance display
- bundle economics

Identify any mismatch between frontend types and current backend schemas.

Especially verify whether structured SellerPitch is correctly consumed by the UI.

==================================================
PHASE 15 — DATA INGESTION / ETL
==================================================

Document how data gets into the database.

For:

- titles
- rights
- demand
- sources

Explain:

source
→ ingestion
→ normalization
→ DB table
→ engine consumption

Document:
- source registry
- source runs
- freshness
- deduplication
- normalization
- geographic handling
- missing data
- stale data

==================================================
PHASE 16 — TESTING
==================================================

Document the test architecture.

List important test files and what they validate.

Create a table:

Behavior | Test | What it protects

Include tests for:

- rights eligibility
- future availability
- exclusivity
- buyer ownership
- semantic matching
- similarity_titles
- multiple reference titles
- unknown reference titles
- negative preferences
- genre matching
- demand velocity
- geographic fallback
- freshness
- scoring
- commercial alternatives
- bundle constraints
- explainability
- API integration
- transcript → StructuredBrief

IMPORTANT:

Do NOT simply report "all tests pass."

Explain what is actually covered and what is NOT covered.

Identify architectural holes/gaps.

==================================================
PHASE 17 — KNOWN LIMITATIONS
==================================================

Create an explicit section:

KNOWN LIMITATIONS / NOT IMPLEMENTED

Include anything discovered such as:

- fields parsed but not used
- DB tables not connected to runtime
- sparse demand data
- GLOBAL demand fallback
- disabled/unused signals
- latency limitations
- missing automation
- intentionally deferred features
- UI limitations
- data quality limitations

DO NOT PRESENT LIMITATIONS AS BUGS unless they actually are bugs.

Distinguish:

BUG
vs
KNOWN LIMITATION
vs
INTENTIONAL DESIGN
vs
FUTURE WORK

==================================================
PHASE 18 — PERFORMANCE
==================================================

Document actual measured performance if tests/logs exist.

Include:

- end-to-end latency
- stage latency
- cold-start behavior
- embedding/vector search latency
- DB query latency
- LLM latency
- memory considerations
- bottlenecks

Do NOT claim SLA compliance unless actually measured.

==================================================
PHASE 19 — LOCAL SETUP
==================================================

Create a complete "How to Run" guide.

Another developer should be able to follow it from a clean machine.

Include:

1. prerequisites
2. environment setup
3. dependencies
4. environment variables
5. database setup
6. migrations
7. seed data
8. demand data
9. rights data
10. embedding/index setup
11. LLM setup
12. backend startup
13. frontend startup
14. test commands
15. example API call
16. expected result

Document Windows-specific commands if the project currently requires them.

==================================================
PHASE 20 — DEBUGGING GUIDE
==================================================

Create a troubleshooting section.

Examples:

"If no recommendations are returned"

→ check buyer brief
→ check rights eligibility
→ check territory
→ check platform
→ check availability
→ check semantic candidates
→ check scoring
→ check optimizer

"If recommendations look commercially strong but semantically weak"

→ inspect genre inventory
→ inspect semantic score
→ inspect commercial alternative classification
→ inspect demand/star-power signals

"If future titles don't appear"

→ inspect future_availability_ok
→ inspect RightsAvailability
→ inspect date logic

etc.

Every troubleshooting path must reference actual implementation.

==================================================
PHASE 21 — CHANGE SAFETY GUIDE
==================================================

Create a section:

"HOW TO MODIFY THE ENGINE SAFELY"

Explain what happens if a developer changes:

- Stage 1 prompt
- StructuredBrief schema
- rights rules
- scoring weights
- thresholds
- embeddings
- candidate count
- demand formula
- optimizer constraints
- explanation templates
- database schema

For each change explain:

Potential impact
Tests that MUST be run
Possible downstream effects

Especially explain the dependency:

StructuredBrief
→ Rights
→ Content
→ Scoring
→ Optimization
→ Explainability

==================================================
PHASE 22 — ARCHITECTURE DIAGRAMS
==================================================

Include clean Mermaid diagrams where useful.

At minimum create:

1. High-level system architecture
2. End-to-end recommendation pipeline
3. Database ER/data relationship diagram
4. DB → pipeline lineage
5. Stage dependency diagram
6. Demand Velocity calculation flow
7. Recommendation scoring flow
8. Seller output/explainability flow

Use Mermaid syntax so the diagrams remain editable.

==================================================
PHASE 23 — GLOSSARY
==================================================

Create a glossary for project-specific terminology.

Examples:

StructuredBrief
Eligible Universe
Semantic Candidates
Demand Velocity
Asset Readiness
Buyer Fit
Budget Fit
Commercial Alternative
HARD_CAP
RightsUnit
RightsAvailability
SellerPitch

Only include terms actually used by the implementation.

==================================================
PHASE 24 — FINAL TRUTH TABLE
==================================================

At the end create a very important table:

Feature | Exists in DB | Parsed | Used by Runtime | Affects Recommendation | Affects Explanation | Status

This should expose architectural gaps clearly.

==================================================
PHASE 25 — FINAL HANDOVER CHECKLIST
==================================================

Create a checklist covering:

[ ] Architecture documented
[ ] Pipeline documented
[ ] Stage 1 documented
[ ] StructuredBrief documented
[ ] Rights documented
[ ] Content intelligence documented
[ ] Embeddings documented
[ ] Demand documented
[ ] Scoring formulas documented
[ ] Optimizer documented
[ ] Explainability documented
[ ] DB schema documented
[ ] DB lineage documented
[ ] API documented
[ ] UI documented
[ ] ETL documented
[ ] Tests documented
[ ] Limitations documented
[ ] Configuration documented
[ ] Local setup documented
[ ] Debugging documented
[ ] Change safety documented
[ ] Deprecated systems documented

==================================================
DOCUMENT STRUCTURE
==================================================

Produce these files:

1. HANDOVER_README.md
   - Executive overview
   - What the system does
   - How to run it
   - Architecture summary
   - Links to other documents

2. SYSTEM_ARCHITECTURE.md
   - Complete architecture
   - Stage-by-stage pipeline
   - diagrams
   - dependencies

3. ENGINE_ALGORITHMS.md
   - ALL mathematical formulas
   - normalization
   - embeddings
   - semantic similarity
   - rights eligibility
   - demand velocity
   - scoring
   - optimization
   - thresholds
   - ranking

4. DATABASE_SCHEMA_AND_LINEAGE.md
   - complete schema
   - relationships
   - DB → engine lineage
   - active vs unused tables/fields

5. API_AND_UI.md
   - API contracts
   - request/response examples
   - frontend architecture
   - SellerPitch
   - UI/backend contract

6. DATA_PIPELINES.md
   - ingestion
   - ETL
   - demand
   - rights
   - source provenance

7. TESTING_AND_VALIDATION.md
   - test architecture
   - coverage
   - important invariants
   - integration tests
   - known gaps

8. OPERATIONS_AND_DEBUGGING.md
   - setup
   - deployment/runbook
   - troubleshooting
   - performance
   - configuration
   - environment variables

9. CHANGELOG_AND_KNOWN_LIMITATIONS.md
   - implemented changes
   - deprecated systems
   - intentional limitations
   - future work
   - known discrepancies

10. ENGINE_HANDOVER.md
   - FINAL MASTER DOCUMENT
   - concise but complete technical handover
   - links/references to all detailed documents

==================================================
QUALITY REQUIREMENTS
==================================================

The documentation must be useful to a developer who has NEVER seen this project.

A developer reading it should be able to answer:

1. What happens when a buyer submits a transcript?
2. What exactly becomes the StructuredBrief?
3. How are rights checked?
4. Which titles survive rights filtering?
5. How are semantic candidates generated?
6. How do similarity titles work mathematically?
7. How is demand calculated?
8. How does geographic fallback work?
9. How is freshness handled?
10. What exact formula produces the recommendation score?
11. What are the weights?
12. What are the thresholds?
13. What happens when requested inventory doesn't exist?
14. How are commercial alternatives identified?
15. How does the bundle optimizer work?
16. How are WHY THIS / WHY NOT / HOW TO PITCH / WHAT TO DISCLOSE generated?
17. Which database fields actually affect recommendations?
18. Which database fields are unused?
19. Which systems are deprecated?
20. How do I run the project?
21. How do I debug it?
22. What can I safely change?
23. What is NOT implemented?

==================================================
ANTI-HALLUCINATION REQUIREMENTS
==================================================

Before writing any formula or behavior:

SEARCH THE CODE.

Before claiming a DB field is used:

FIND THE QUERY/REPOSITORY/CALL SITE.

Before claiming a threshold:

FIND THE CONFIGURATION OR CONSTANT.

Before claiming a stage uses a signal:

TRACE THE SIGNAL INTO THE STAGE.

Before claiming a test validates behavior:

OPEN THE TEST.

If evidence cannot be found, write:

"NOT VERIFIED IN CURRENT IMPLEMENTATION"

instead of guessing.

Do not silently reconcile contradictory documentation.

==================================================
FINAL FORENSIC REPORT
==================================================

Before finishing, produce a short internal audit section in ENGINE_HANDOVER.md:

"IMPLEMENTATION VS DOCUMENTATION AUDIT"

Include:

- documented behavior confirmed by code
- documented behavior not found
- DB fields not consumed
- dead/deprecated components
- formulas verified from code
- formulas that were only described but not implemented
- potential architectural risks
- potential maintenance risks

Then run the relevant tests.

Do not modify production logic merely to make documentation easier.

Do not weaken tests.

Do not change scoring, rights, ranking, thresholds, prompts, schemas, or business logic unless absolutely required to correct documentation artifacts.

The purpose of this task is DOCUMENTATION + FORENSIC TRACEABILITY, NOT REFACTORING.

At the end, report:

1. Files created
2. Existing files modified
3. Exact commands/tests run
4. Test results
5. Important discoveries
6. Unused/deprecated components found
7. Any contradictions discovered
8. Any areas that could NOT be verified

Make the documentation precise enough that another engineer can take ownership of the engine without needing the original developer.