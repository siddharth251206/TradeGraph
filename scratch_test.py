import json
from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.api.routes.buyer_intelligence import extract_and_recommend
from src.api.schemas.buyer_intelligence import ExtractAndRecommendRequest
from src.engine.brief import StructuredBrief
from src.api.routes.recommend import get_scoring_config

def run_queries():
    db = SessionLocal()
    pipeline = RecommendationPipeline(db, get_scoring_config())
    
    queries = [
        "Patriotic Indian action movies for UAE SVOD",
        "Family friendly Indian movies for India SVOD",
        "Indian action movies for Linear in India",
        "Fantasy or alien movies for India SVOD",
        "Looking for purely educational documentaries for Antarctica SVOD"
    ]
    
    for q in queries:
        print(f"\n{'='*50}\nQUERY: {q}\n{'='*50}")
        
        # We need to extract brief manually or via the API logic
        # For simplicity, we use the deterministic extractor
        from src.engine.buyer_intelligence import get_extractor, ExtractionMode
        extractor = get_extractor()
        brief_res = extractor.extract(q)
        brief = brief_res.structured_brief
        print(f"STRUCTURED BRIEF:")
        print(brief.model_dump_json(indent=2))
        
        # Then run pipeline
        res = pipeline.run(brief)
        print(f"\nELIGIBLE UNIVERSE: {res.total_eligible}")
        
        print("\nTOP RESULTS:")
        for cand in res.slate.titles:
            print(f"- {cand.title_name} (Score: {cand.final_score:.2f})")
            print(f"  Explanations: {cand.explanations}")
            
        print("\nEXCLUSIONS:")
        for rej in res.rights_exclusions:
            print(f"- Title ID {rej['title_id']}: {rej['reason']}")
            
        print(f"\nLATENCY: {res.total_ms}ms")

if __name__ == "__main__":
    run_queries()
