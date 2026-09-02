# Testing, Invariants & Validation Framework

## 1. Test Architecture Overview

The recommendation engine is protected by a comprehensive automated test suite in [`tests/`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/tests) containing over 35 test files and 150+ unit/integration tests.

All tests can be executed via `pytest`:
```powershell
python -m pytest tests/ -v
```

---

## 2. Core Test Invariants Matrix

The table below documents the critical behavioral invariants enforced across the pipeline:

| Behavioral Dimension | Test File | Protected Invariant |
|---|---|---|
| **Hard Rights Clearance** | `test_rights_intelligence.py` | Excluded/sold titles NEVER appear in recommendation output regardless of demand score. |
| **Exclusivity Gating** | `test_canonical_rights_type.py` | Exclusive brief requirement strictly rejects non-exclusive rights units. |
| **Future Availability** | `test_future_availability_regression.py` | Future rights are excluded unless `future_availability_ok == True`. |
| **Rights Matrix Integrity** | `test_mock_rights_integrity.py` | Verifies exclusivity inversion (e.g., Pay-1 SVOD defaults to strictly EXCLUSIVE). |
| **Buyer Ownership** | `test_rights_behavior.py` | Titles already owned by the buyer account are 100% excluded (`ALREADY_OWNED`). |
| **Demand Fallback** | `test_demand_territory_awareness.py` | When local territory demand is missing, engine flags `demand_is_fallback=True` and outputs global caveat. |
| **Relevance-First Ranking** | `test_pipeline_invariants.py` | Exact genre/semantic match with average demand strictly outranks irrelevant blockbusters. |
| **Talent Matching** | `test_talent_extraction.py` | Robust to NLP preposition collisions (e.g. 'with', 'by'). Graceful fallback when inventory has no talent matches. |
| **Aggregate Budget Cap** | `test_aggregate_budget_cap.py` | Bundle total license price NEVER exceeds `budget_max` when `budget_type == HARD_CAP`. |
| **LLM-First Extraction** | `test_stage1_llm_contract.py` | Validates that Stage 1 correctly routes through the LLM prompt and outputs a strictly typed Pydantic brief. |
| **Adversarial Resilience** | `test_adversarial_recommendations.py` | Contradictory inputs, extreme budgets, and unmapped territories fail closed gracefully with clear telemetry. |
| **Explainability Truthfulness** | `test_seller_explainability.py` | Explanations ONLY mention signals that possess non-fallback computed values. |

---

## 3. High-Priority Test Suites

### 3.1 `tests/test_pipeline_invariants.py`
Contains 60+ property-based tests verifying the end-to-end mathematical guarantees of the pipeline:
- Invariant 1: Rights clearance is a strict prerequisite for scoring.
- Invariant 2: Candidate final score is strictly monotonic with respect to factor score increases.
- Invariant 3: Zero-score candidates never enter the final slate.
- Invariant 4: Explanations never state a local territory demand claim when `is_territory_specific == False`.
- Invariant 5: Deduplication guarantees distinct `title_id`s in every slate.

### 3.2 `tests/test_adversarial_recommendations.py`
Validates engine resilience against adversarial and malformed requests:
- Contradictory territories (e.g. asking for "US and UAE exclusive rights in a single unit").
- Zero budget briefs.
- Extremely narrow genres with zero inventory.
- Verification that the engine returns `slate_empty_reason` rather than fabricating recommendations.

---

## 4. Running Targeted Test Suites

```powershell
# Run all pipeline invariant tests
python -m pytest tests/test_pipeline_invariants.py -v

# Run rights clearance tests
python -m pytest tests/test_rights_intelligence.py tests/test_canonical_rights_type.py -v

# Run demand & fallback tests
python -m pytest tests/test_demand_territory_awareness.py tests/test_demand_lineage.py -v

# Run strategic bundle tests
python -m pytest tests/test_strategic_bundle.py tests/test_aggregate_budget_cap.py -v
```
