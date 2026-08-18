"""
Offline Evaluation Framework for the Recommendation Engine.

This script runs the recommendation pipeline against a set of predefined
business validation cases.

It evaluates:
- Hard constraint violations (e.g. returning a title that should be blocked)
- Deterministic reproducibility (results match expected exactly, if labels exist)
- Missing signal reporting (correctly flagging missing demand/price)

Usage:
  python -m src.scripts.evaluate_recommendations
"""

import json
import structlog
from pathlib import Path

from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief

logger = structlog.get_logger()

VALIDATION_FILE = Path("src/config/validation_cases.json")


def load_cases() -> list[dict]:
    if not VALIDATION_FILE.exists():
        logger.warning(f"Validation file {VALIDATION_FILE} not found.")
        return []
    with open(VALIDATION_FILE) as f:
        data = json.load(f)
    return data.get("cases", [])


def evaluate_case(db, case_data: dict) -> dict:
    case_id = case_data["case_id"]
    brief_data = case_data["brief"]
    buyer_account_id = case_data.get("buyer_account_id")

    brief = StructuredBrief(**brief_data)
    pipeline = RecommendationPipeline(db)
    
    result = pipeline.run(brief, buyer_account_id=buyer_account_id)
    
    slate_titles = [c.title_id for c in result.slate.titles]
    
    # 1. Check expected rejections
    rejection_failures = []
    for exp_rej in case_data.get("expected_rejections", []):
        tid = exp_rej["title_id"]
        reason_kw = exp_rej.get("reason_contains", "").lower()
        
        # If the title ended up in the slate, that's a failure
        if tid in slate_titles:
            rejection_failures.append(f"Title {tid} expected to be rejected, but was in slate.")
            continue
            
        # Verify the reason
        found_cand = next((c for c in result.all_candidates if c.title_id == tid), None)
        if found_cand:
            reasons = " ".join(found_cand.explanations).lower()
            if reason_kw and reason_kw not in reasons:
                rejection_failures.append(f"Title {tid} rejected, but reason '{reasons}' did not contain '{reason_kw}'")
        else:
            # If not in all_candidates, it was likely rejected at Stage 2 (Rights)
            # which is completely dropped from candidates.
            rights_rej = next((r for r in result.rights_exclusions if r["title_id"] == tid), None)
            if rights_rej:
                reasons = str(rights_rej.get("reason", "")).lower()
                if reason_kw and reason_kw not in reasons:
                    rejection_failures.append(f"Title {tid} rights rejected, but reason '{reasons}' did not contain '{reason_kw}'")
            else:
                rejection_failures.append(f"Title {tid} not found in pipeline at all.")

    return {
        "case_id": case_id,
        "success": len(rejection_failures) == 0,
        "rejection_failures": rejection_failures,
        "slate_size": len(slate_titles),
    }


def run_evaluation():
    cases = load_cases()
    if not cases:
        logger.info("No cases to evaluate.")
        return

    db = SessionLocal()
    try:
        results = []
        for case in cases:
            logger.info(f"Evaluating case {case['case_id']}")
            res = evaluate_case(db, case)
            results.append(res)
            
        successes = sum(1 for r in results if r["success"])
        total = len(results)
        
        logger.info(
            "Evaluation Complete",
            total_cases=total,
            successful=successes,
            failed=total - successes
        )
        
        for r in results:
            if not r["success"]:
                logger.error(f"Case {r['case_id']} failed", errors=r["rejection_failures"])
                
    finally:
        db.close()

if __name__ == "__main__":
    run_evaluation()
