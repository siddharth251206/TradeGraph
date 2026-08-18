import argparse
import sys
sys.stdout.reconfigure(encoding='utf-8')
import json
from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.api.routes.recommend import get_scoring_config
from src.engine.buyer_intelligence import get_extractor, ExtractionMode
from src.db.models import Conversation

def print_header(text):
    print(f"\n{'-'*60}\n{text}\n{'-'*60}\n")

def run_demo(query: str):
    print(f"\n{'='*60}")
    print(f"RECOMMENDATION ENGINE — CEO DEMO")
    print(f"{'='*60}")
    print(f"\nBUYER QUERY\n> {query}\n")

    db = SessionLocal()
    pipeline = RecommendationPipeline(db, get_scoring_config())
    extractor = get_extractor()

    # 1. Buyer Intelligence
    print_header("1. BUYER INTELLIGENCE")
    brief_res = extractor.extract(query)
    
    if not brief_res.structured_brief:
        print("EXTRACTION FAILED! The query could not be mapped to a valid business brief.")
        print("Missing required elements or unsupported territory.")
        if brief_res.validation_errors:
            for err in brief_res.validation_errors:
                print(f" - {err}")
        print("\nDEMO TERMINATED EARLY DUE TO INVALID BRIEF.")
        return

    brief = brief_res.structured_brief
    print("Structured Brief")
    print(f"  Territory: {brief.territory}")
    print(f"  Platform: {brief.platform}")
    print(f"  Genres: {', '.join(brief.genres) if brief.genres else 'None'}")
    print(f"  Language: {brief.language or 'None'}")
    print(f"  Budget: {brief.budget_max or 'None'} {brief.budget_currency}")
    
    print("\nExplicit:")
    for k, v in brief.provenance.model_dump().items():
        if v == "explicit":
            val = getattr(brief, k)
            print(f"  {k.replace('_', ' ').title()}: {val}")
            
    print("\nInferred:")
    for k, v in brief.provenance.model_dump().items():
        if v == "inferred":
            val = getattr(brief, k)
            print(f"  {k.replace('_', ' ').title()}: {val}")

    # Run Recommendation Pipeline
    res = pipeline.run(brief)

    if not brief.territory:
        print("\n[!] WARNING: Territory is required to check licensing availability.")
        print("    Please specify the buyer's territory to receive valid recommendations.")
        print("    The Rights Engine will fail-closed and return 0 results.")

    # 2. Rights Intelligence
    print_header("2. RIGHTS INTELLIGENCE")
    print(f"Catalog: {res.total_eligible + len(res.rights_exclusions)} evaluated")
    print(f"Eligible: {res.total_eligible}")
    print(f"Excluded: {len(res.rights_exclusions)}")
    
    if res.rights_exclusions:
        print("\nExcluded examples:")
        # Show top 3 exclusions
        for excl in res.rights_exclusions[:3]:
            # Get title name for ID (just a mock lookup since pipeline returns ID)
            # We'll just fetch from DB to be clean
            from src.db.models import Title
            tm = db.query(Title).filter(Title.id == excl['title_id']).first()
            title_name = tm.title if tm else f"Title ID {excl['title_id']}"
            
            print(f"\n[X] {title_name}")
            print(f"   Reason: {excl['reason']}")

    # 3. Content + Demand
    print_header("3. CONTENT + DEMAND")
    print("Factors Evaluated for Final Candidates:")
    print(" - Semantic Match (Textual relevance to brief)")
    print(" - Genre Match (Structured taxonomy overlap)")
    print(" - Language Match (Audio / Subs availability)")
    print(" - Demand Velocity (Local market trends)")
    print(" - Buyer Fit (Historical CRM overlap)")

    # 4. Recommended Slate
    print_header("4. RECOMMENDED SLATE")
    if not res.slate.titles:
        print("No eligible titles remained after applying Rights and Hard Constraints.")
    else:
        for i, cand in enumerate(res.slate.titles, 1):
            print(f"\n#{i} {cand.title_name}")
            print(f"   Score: {cand.final_score:.3f}")
            print(f"   Role: {cand.slate_role.upper()}")
            print("   Why:")
            for exp in cand.explanations:
                print(f"   - {exp}")

    # 5. Why Not?
    print_header("5. WHY NOT?")
    if res.rights_exclusions:
        print("Strong alternatives that were excluded by Legal/Rights:")
        for excl in res.rights_exclusions[:2]:
            tm = db.query(Title).filter(Title.id == excl['title_id']).first()
            title_name = tm.title if tm else f"Title ID {excl['title_id']}"
            print(f"\n{title_name}")
            print("  Strong content match")
            print(f"  [X] {excl['reason']}")
    else:
        print("No major alternatives were legally excluded.")

    # 6. Pipeline Latency
    print_header("6. PIPELINE")
    print("Buyer Brief")
    print("  |")
    print("Rights Filter")
    print("  |")
    print("Content Intelligence")
    print("  |")
    print("Demand Intelligence")
    print("  |")
    print("Deterministic Ranking")
    print("  |")
    print("Slate")
    print("  |")
    print("Explanation")
    print(f"\nLatency: {res.total_ms} ms")

def main():
    parser = argparse.ArgumentParser(description="CEO Demo Script for Recommendation Engine")
    parser.add_argument("query", nargs="*", help="Natural language query to run directly.")
    parser.add_argument("--interactive", action="store_true", help="Run in interactive loop mode.")
    args = parser.parse_args()

    print("Initializing Content Intelligence (loading embeddings)...")
    try:
        from src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings
        load_embedding_model()
        db = SessionLocal()
        load_title_embeddings(db)
        db.close()
        print("Content Intelligence ready.\n")
    except Exception as e:
        print(f"\n[!] DEMO FATAL ERROR: Failed to load semantic embedding model.\n    {e}")
        print("    The CEO demo requires live semantic inference. Failing gracefully.")
        sys.exit(1)

    if args.interactive:
        while True:
            try:
                q = input("\nEnter Buyer Query (or Ctrl+C to quit): ")
                if not q.strip():
                    continue
                run_demo(q)
            except KeyboardInterrupt:
                print("\nExiting.")
                break
    elif args.query:
        query = " ".join(args.query)
        run_demo(query)
    else:
        print("Please provide a query or run with --interactive.")
        print("Example: python -m src.scripts.demo_recommendation \"Patriotic Indian action movies for UAE SVOD\"")

if __name__ == "__main__":
    main()
