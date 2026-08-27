# CEO CURRENT REQUIREMENTS — VERIFICATION ONLY

This file is a verification checklist, not an implementation plan.

The repository has already undergone substantial repairs after the original
System-Wide Data Lineage & Stage-Contract Audit dated 2026-08-23.

IMPORTANT:
- The original audit describes an older repository state.
- Current code is the source of truth for implementation status.
- Do NOT blindly reimplement findings from the old audit.
- Do NOT undo or replace already-fixed canonical architecture.

## CEO REQUIREMENTS TO VERIFY

### 1. Explainability
Verify that recommendations explain:
- actual evaluated scoring factors
- exact rights status
- rights timing / expiry where relevant
- commercial/budget reasoning where available
- demand evidence and whether it is fallback/missing
- buyer-history reasoning only when explicitly enabled
- provenance where available
- seller-friendly reasoning
- "why not" / exclusion reasoning where applicable

Never claim evidence that was not actually evaluated.

### 2. Exact Rights
Verify that the recommendation engine uses the canonical rights path:
StructuredBrief
→ RightsTypeLookup
→ RightsUnit
→ RightsAvailability
→ RightsEvaluation
→ Candidate / recommendation

Verify:
- territory
- rights type
- availability status
- valid_from / valid_to
- exclusivity
- holdback
- contract/source identity
- price + currency
- selected rights-unit identity

Legacy RightsRecord / Platform / platform_id must not be the canonical runtime
eligibility source.

### 3. 100-Movie Rights Coverage
Verify whether the intended recommendation inventory has rights data for
100 movies/titles.

Do not count rows blindly:
- verify distinct titles
- verify canonical RightsUnit coverage
- verify RightsAvailability where required
- verify that those titles can actually survive the production rights stage

Report actual coverage:
X / 100 titles with usable canonical rights.

### 4. Demand Data
Verify:
- CEO demand data is actually ingested
- DemandSignal rows exist
- DemandFeature rows exist
- title identity resolution works
- territory/global fallback is explicit
- demand actually reaches scoring
- changing demand can affect ranking
- missing demand never becomes positive evidence

Report actual DB counts and coverage.

### 5. Transcript Input
Verify that seller/buyer conversation/transcript text can enter the
production recommendation path.

Required conceptual path:
Transcript / conversation text
→ Buyer Intelligence
→ StructuredBrief
→ provenance
→ downstream recommendation stages

Verify:
- multi-turn transcript input is accepted
- extraction does not depend on one transcript implementation
- arbitrary valid StructuredBrief remains supported
- transcript-derived facts are distinguishable from explicit facts where
  provenance supports this
- production API and CLI/demo do not use divergent recommendation logic

### 6. New Rights Schema
Verify the current DB/model/runtime implementation against this CEO schema:

rights_units:
- id
- title_id
- contract_id
- territory
- rights_type → rights_type_lookup
- window_type
- valid_from
- valid_to
- exclusivity
- language
- duration_years
- holdback_days
- licensee_type
- licensee_company_id
- price
- data_type
- status
- created_by / timestamps
- version

rights_type_lookup:
- id
- category
- code
- description

rights_availability:
- id
- rights_id
- availability_status
- reserved_for_deal_id
- booked_for_deal_id
- hold_expiry
- available_from
- available_until
- blocked_reason
- last_checked_at

Verify the architectural rule:
rights_availability is the inventory availability/claiming layer.

Verify the deduplication/versioning rule:
(title_id, territory, rights_type, language, window_type, contract_id)

Do NOT add fields merely because they are absent.
Determine whether the current architecture intentionally represents the
same semantics under different names.

### 7. Strategic Bundles / Value Function
Verify the current recommendation objective.

CEO requirement:
The engine should eventually create strategic bundles, not merely similar
content groups.

The objective should be expressible as a value function, potentially
including:
- revenue/value maximization
- total value/budget caps
- portfolio/bundle constraints
- diversity
- buyer fit
- demand
- rights/commercial constraints

Verify whether the current engine:
- is still greedy top-N
- has a true bundle concept
- has a bundle-level objective/value function
- uses commercial value in slate construction
- has bundle-level explanations

Also verify whether multi-armed bandit / transformer ideas are merely future
algorithm options or are already implemented.

DO NOT implement ML/bandit/transformer systems during this verification.

### 8. System-Wide Audit
Verify the current implementation against the original
System-Wide Data Lineage & Stage-Contract Audit.

Trace:
INPUT
→ Buyer Intelligence
→ StructuredBrief
→ Rights
→ Content
→ Demand
→ Recommendation
→ Slate
→ Explainability
→ OUTPUT

Specifically check:
- silent defaults
- misleading fallbacks
- swallowed errors
- incorrect stage boundaries
- information loss
- hidden assumptions
- hardcoded demo behavior
- inconsistent schemas
- inconsistent terminology
- duplicate logic
- dead/unreachable code
- inconsistent scoring semantics
- DB fields that exist but are silently unused
- stage contracts that are producer/consumer mismatches

The original audit is a requirement baseline only. Reconcile it against the
CURRENT code before declaring anything missing.

## REQUIRED OUTPUT

Do NOT write a long forensic report.

Produce ONLY this matrix:

| Requirement | Status | Evidence | Current files | Gap |
|---|---|---|---|---|
| Explainability | COMPLETE/PARTIAL/MISSING | ... | ... | ... |
| Exact rights | ... | ... | ... | ... |
| 100-title rights coverage | ... | ... | ... | ... |
| Demand data | ... | ... | ... | ... |
| Transcript input | ... | ... | ... | ... |
| New rights schema | ... | ... | ... | ... |
| Strategic bundles/value function | ... | ... | ... | ... |
| System-wide audit | ... | ... | ... | ... |

Then provide:

### Actual DB coverage
- titles:
- canonical rights units:
- rights availability:
- titles with usable rights:
- demand signals:
- demand features:
- titles with demand:
- titles with embeddings:

### Highest-priority gaps
Maximum 5 bullets.

### Important
Do NOT modify production code.
Do NOT modify tests.
Do NOT create implementation plans.
Do NOT refactor.
Do NOT inspect unrelated files unless a dependency requires it.

This is a verification pass only.