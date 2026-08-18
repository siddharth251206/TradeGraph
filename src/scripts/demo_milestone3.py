"""
End-to-End Demo for Milestone 3: Full Recommendation Pipeline.

This script runs a realistic buyer brief through the entire pipeline:
  Rights → Content Intelligence → Demand Intelligence → Ranking → Slate → Explain

Run:
  python -m src.scripts.demo_milestone3
"""

import sys
import os
import time
from uuid import uuid4

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from src.db.session import SessionLocal
from src.engine.brief import StructuredBrief, RightsType
from src.engine.pipeline import RecommendationPipeline
from src.engine.stage4_demand_intelligence import ScoringConfig


def print_slate(slate_items, metadata, duration_ms):
    print("\n" + "="*80)
    print("  RECOMMENDATION SLATE")
    print("="*80)
    
    if not slate_items:
        print("\n  [!] Slate is EMPTY. No eligible titles passed the filter.\n")
        return

    for rank, item in enumerate(slate_items, start=1):
        print(f"\n{rank}. {item.title_name.upper()} ({item.slate_role.upper()}) - Final Score: {item.final_score:.3f}")
        print(f"   Genres: {', '.join(item.genres) if item.genres else 'None'}")
        
        # Breakdown
        b = item
        print(f"   Score breakdown: Semantic: {b.semantic_match:.2f} | Demand: {b.demand_velocity:.2f} | "
              f"Star Power: {b.star_power:.2f} | Buyer Fit: {b.buyer_fit:.2f} | Budget: {b.budget_fit:.2f}")
        
        # Explanations
        print("   Explanations:")
        for exp in item.explanations:
            print(f"    - {exp}")
            
    print("\n" + "="*80)
    print(f"  METADATA & LATENCY (Total: {duration_ms}ms)")
    print("="*80)
    print(f"  Titles post-rights:   {metadata.total_eligible}")
    print(f"  Titles post-semantic: {metadata.total_after_semantic}")
    print(f"  Stage 1 (Rights):     {metadata.stage1_ms}ms")
    print(f"  Stage 2 (Content):    {metadata.stage2_ms}ms")
    print(f"  Stage 3 (Demand):     {metadata.stage3_ms}ms")
    print(f"  Stage 4 (Score/Rank): {metadata.stage4_ms}ms")
    print(f"  Stage 5 (Slate/Exp):  {metadata.stage5_ms}ms")
    print("\n")


def run_demo():
    db = SessionLocal()
    try:
        # 1. Warm up the embedding model (simulating startup)
        from src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings
        print("Warming up embedding model...")
        load_embedding_model()
        load_title_embeddings(db)
        print("Model warm.\n")

        pipeline = RecommendationPipeline(db, ScoringConfig())

        # ---------------------------------------------------------
        # Scenario 1: Action/Patriotic for UAE (SVOD)
        # ---------------------------------------------------------
        print("SCENARIO 1: Buyer wants Indian Action/Patriotic blockbusters for UAE SVOD.")
        
        brief1 = StructuredBrief(
            territory="AE",
            platform=RightsType.SVOD,
            genres=["Action", "Patriotic", "War"],
            audience_description="High energy, recognizable stars",
            max_titles=5
        )
        
        t0 = time.perf_counter()
        result1 = pipeline.run(brief1)
        duration_ms = int((time.perf_counter() - t0) * 1000)
        
        print_slate(result1.slate.titles, result1, duration_ms)
        
        # ---------------------------------------------------------
        # Scenario 2: Comedy for India (SVOD)
        # ---------------------------------------------------------
        print("SCENARIO 2: Buyer wants classic Comedy movies for India SVOD.")
        
        brief2 = StructuredBrief(
            territory="IN",
            platform=RightsType.SVOD,
            genres=["Comedy", "Drama"],
            audience_description="Evergreen comedy films",
            max_titles=5
        )
        
        t0 = time.perf_counter()
        result2 = pipeline.run(brief2)
        duration_ms = int((time.perf_counter() - t0) * 1000)
        
        print_slate(result2.slate.titles, result2, duration_ms)
        
        # ---------------------------------------------------------
        # Scenario 3: Cold Start / Discovery for Global Buyer (GB)
        # ---------------------------------------------------------
        print("SCENARIO 3: Broad discovery brief for Great Britain (GB) AVOD, low budget (<$100k).")
        
        brief3 = StructuredBrief(
            territory="GB",
            platform=RightsType.AVOD,
            budget_max=100000,
            audience_description="Entertaining movies for the diaspora",
            max_titles=5
        )
        
        t0 = time.perf_counter()
        result3 = pipeline.run(brief3)
        duration_ms = int((time.perf_counter() - t0) * 1000)
        
        print_slate(result3.slate.titles, result3, duration_ms)

    finally:
        db.close()


if __name__ == "__main__":
    run_demo()
