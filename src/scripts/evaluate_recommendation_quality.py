import sys
import os
import json
from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.api.routes.recommend import get_scoring_config
from src.engine.buyer_intelligence import get_extractor
from src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings

QUERIES = {
    "A. Simple genre": "patriotic movies",
    "B. Genre + geography": "patriotic movies for UAE",
    "C. Genre + platform": "action movies for SVOD",
    "D. Language + genre": "Hindi family movies",
    "E. Compound commercial brief": "patriotic Indian action movies for UAE SVOD",
    "F. Semantic/thematic request": "movies about soldiers and war",
    "G. Semantic/thematic request": "epic fantasy or supernatural movies",
    "H. Budget-constrained request": "action movies for UAE SVOD under $300K",
    "I. Negative preference": "family movies, no horror",
    "J. Buyer-history conflict": "Korean romance movies for UAE SVOD", # Assuming we can mock a buyer later, for now just the string
    "K. Restrictive brief": "sci-fi movies for USA Linear TV under $1000",
}

def print_header(text):
    print(f"\n{'='*80}\n{text}\n{'='*80}\n")

def run_evaluation():
    print("Initializing Content Intelligence (loading embeddings)...")
    try:
        load_embedding_model()
        db = SessionLocal()
        load_title_embeddings(db)
    except Exception as e:
        print(f"\n[!] FATAL ERROR: Failed to load semantic embedding model.\n    {e}")
        sys.exit(1)

    pipeline = RecommendationPipeline(db, get_scoring_config())
    extractor = get_extractor()

    for category, query in QUERIES.items():
        print_header(f"TEST: {category}\nQUERY: \"{query}\"")
        
        # Buyer Intel
        brief_res = extractor.extract(query)
        if not brief_res.structured_brief:
            print("EXTRACTION FAILED")
            if brief_res.validation_errors:
                print(f"Errors: {brief_res.validation_errors}")
            continue

        brief = brief_res.structured_brief
        print("STRUCTURED BRIEF:")
        print(f"  Territory: {brief.territory}")
        print(f"  Platform: {brief.platform}")
        print(f"  Genres: {', '.join(brief.genres) if brief.genres else 'None'}")
        print(f"  Language: {brief.language or 'None'}")
        print(f"  Budget: {brief.budget_max or 'None'} {brief.budget_currency}")
        if brief.negative_preferences:
            print(f"  Negative: {', '.join(brief.negative_preferences)}")

        if not brief.territory:
            print("\n[!] WARNING: Territory is required to check licensing availability.")
            print("    The Rights Engine will fail-closed and return 0 results.")

        # Pipeline
        res = pipeline.run(brief)

        print("\nRIGHTS UNIVERSE:")
        total = res.total_eligible + len(res.rights_exclusions)
        print(f"  - Total catalog evaluated: {total}")
        print(f"  - Eligible: {res.total_eligible}")
        print(f"  - Excluded: {len(res.rights_exclusions)}")

        print("\nTOP RECOMMENDATIONS:")
        if not res.slate.titles:
            print("  No eligible titles remained after applying Rights and Hard Constraints.")
        else:
            for i, cand in enumerate(res.slate.titles, 1):
                print(f"  #{i} {cand.title_name}")
                print(f"     Role: {cand.slate_role}")
                print(f"     Final Score: {cand.final_score:.3f}")
                print(f"     Semantic: {cand.semantic_match:.3f}, Genre: {cand.genre_match:.3f}, Demand: {cand.demand_velocity:.3f}, Buyer: {cand.buyer_fit:.3f}, Budget: {cand.budget_fit:.3f}")
                print(f"     Explanation:")
                for expl in cand.explanations:
                    print(f"      - {expl}")

        print("\nWHY NOT? (Excluded Candidates):")
        if not res.rights_exclusions:
            print("  None")
        else:
            # Show up to 3 excluded candidates
            for excl in list(res.rights_exclusions)[:3]:
                if isinstance(excl, dict):
                    print(f"  [X] {excl.get('title', 'Unknown')} (ID: {excl.get('title_id')})")
                    print(f"      Reason: {excl.get('reason', 'Unknown')}")
                else:
                    print(f"  [X] {getattr(excl, 'title_name', 'Unknown')} (ID: {getattr(excl, 'title_id', 'Unknown')})")
                    print(f"      Reason: {getattr(excl, 'resolution_reason', 'Unknown')}")

        print("\nQUALITY ASSESSMENT:")
        print("  [ ] STRONG MATCH")
        print("  [ ] GOOD MATCH")
        print("  [ ] WEAK/FILLER")
        print("  [ ] QUESTIONABLE")
        print("  (Reviewer to fill based on output)")

    db.close()

if __name__ == "__main__":
    run_evaluation()
