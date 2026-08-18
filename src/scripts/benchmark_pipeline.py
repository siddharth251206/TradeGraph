"""
Benchmark full recommendation pipeline.
"""
import time
import numpy as np
import structlog
from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief, BudgetConstraintType

logger = structlog.get_logger()

def run_benchmark(iterations=10):
    db = SessionLocal()
    pipeline = RecommendationPipeline(db)
    
    briefs = [
        StructuredBrief(territory="AE", platform="SVOD", genres=["Action"], budget_max=10000.0, budget_type=BudgetConstraintType.SOFT_TARGET),
        StructuredBrief(territory="IN", platform="AVOD", genres=["Romance"]),
        StructuredBrief(territory="US", platform="SVOD", genres=["Thriller", "Action"]),
    ]
    
    times = {"total": [], "stage1": [], "stage2": [], "stage3": [], "stage4": [], "stage5": []}
    
    logger.info(f"Starting pipeline benchmark ({iterations} iterations)...")
    
    for i in range(iterations):
        for brief in briefs:
            res = pipeline.run(brief)
            times["total"].append(res.total_ms)
            times["stage1"].append(res.stage1_ms)
            times["stage2"].append(res.stage2_ms)
            times["stage3"].append(res.stage3_ms)
            times["stage4"].append(res.stage4_ms)
            times["stage5"].append(res.stage5_ms)
            
    db.close()
    
    print("\n--- Benchmark Results ---")
    for key, data in times.items():
        p50 = np.percentile(data, 50)
        p95 = np.percentile(data, 95)
        p99 = np.percentile(data, 99)
        print(f"{key.upper()}: p50={p50:.1f}ms, p95={p95:.1f}ms, p99={p99:.1f}ms")

if __name__ == "__main__":
    run_benchmark()
