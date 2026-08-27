import sys
import uuid
from typing import Optional
from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief


def run_scenario(name: str, brief: StructuredBrief, buyer_account_id: Optional[int] = None):
    print(f"\n{'='*80}")
    print(f"SCENARIO: {name}")
    print(f"BRIEF: {brief}")
    print(f"{'='*80}")

    db = SessionLocal()
    pipeline = RecommendationPipeline(db_session=db)
    result = pipeline.recommend_now(brief=brief, buyer_account_id=buyer_account_id)

    print(f"\nTotal Candidates Available (post-rights/semantics): {result.slate.titles_after_semantic}")
    print(f"\nBUNDLE: {result.slate.bundle.bundle_name if result.slate.bundle else 'None'}")
    if result.slate.bundle:
        print(f"Rationale: {result.slate.bundle.rationale}")
        print(f"Strategy: {result.slate.bundle_selection_mode}")

    print("\nSLATE:")
    if not result.slate.titles:
        print(" [Empty result]")

    for idx, cand in enumerate(result.slate.titles):
        print(f"\n{idx+1}. {cand.title_name} (ID: {cand.title_id}, Right: {cand.rights_timing_status} / {cand.rights_display_detail})")
        print(f"   Score: {cand.final_score:.3f} (Sem: {cand.semantic_match:.3f}, Dem: {cand.demand_velocity:.2f} [fallback={cand.demand_is_fallback}], Buyer: {cand.buyer_fit:.2f} [fallback={cand.buyer_fit_is_fallback}])")
        print(f"   Price: {cand.price} {cand.currency} (Budget fit: {cand.budget_fit:.2f})")
        print(f"   Bundle Role: {cand.slate_role}")
        print(f"   Headline: {cand.headline}")
        print("   Explanations:")
        for e in cand.explanations:
            print(f"    - {e}")

    db.close()


def main():
    # 1. Strong exact-fit commercial request
    # Looking for Action movies in US SVOD.
    brief1 = StructuredBrief(
        raw_text="I want big action movies for streaming in the US",
        territory="US",
        platform="SVOD",
        genres=["Action"],
        exclusivity="Non-Exclusive"
    )
    run_scenario("1. Strong exact-fit commercial request", brief1)

    # 2. Restrictive rights/budget request
    # Low budget, exclusive only, specific platform.
    brief2 = StructuredBrief(
        raw_text="Need cheap exclusive linear TV content for UAE",
        territory="AE",
        platform="LINEAR",
        exclusivity="Exclusive",
        budget_max=1000.0,
        budget_currency="USD"
    )
    run_scenario("2. Restrictive rights/budget request", brief2)

    # 3. Weak semantic match
    # Asking for something highly abstract where there isn't a direct genre match
    brief3 = StructuredBrief(
        raw_text="A philosophical meditation on the nature of artificial consciousness",
        territory="US",
        platform="SVOD",
        genres=["Philosophical"]
    )
    run_scenario("3. Weak semantic match", brief3)

    # 4. Territory with territory-specific demand
    # India demand (IN)
    brief4 = StructuredBrief(
        raw_text="Trending content in India",
        territory="IN",
        platform="SVOD"
    )
    run_scenario("4. Territory with territory-specific demand", brief4)

    # 5. Bundle-intent request
    # Strategic volume deal (filler) vs anchor
    brief5 = StructuredBrief(
        raw_text="Need an anchor title and some volume fillers for a new Middle East streamer launch",
        territory="AE",
        platform="SVOD",
        bundle_intent=True,
        budget_max=50000.0,
        budget_currency="USD"
    )
    run_scenario("5. Bundle-intent request", brief5)


if __name__ == "__main__":
    main()
