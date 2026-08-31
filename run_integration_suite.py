import os
import json
from src.engine.buyer_intelligence import BuyerIntelligenceExtractor
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief
from src.db.session import SessionLocal
from src.engine.stage4_demand_intelligence import ScoringConfig

os.environ["LLM_BASE_URL"] = "http://localhost:20128"

scenarios = {
    "1_minimal": "Buyer: I'm just looking for something with a massive philosophical sci-fi vibe.",
    "2_complete": "Buyer: We need US SVOD exclusive rights. Budget 1M USD max. Subtitles required in Spanish. Genres: Comedy. No horror.",
    "3_seller_suggest_no_accept": "Seller: How about a $2m budget? Buyer: Let's talk about the story first.",
    "4_seller_suggest_accept": "Seller: How about a $2m budget? Buyer: Yes, 2m works.",
    "5_buyer_changes": "Buyer: We want action. Actually, scratch that, give me drama.",
    "6_buyer_adds": "Buyer: We want action. Oh, and also drama.",
    "7_hard_budget": "Buyer: We have a strict cap of $1m.",
    "8_soft_budget": "Buyer: We are aiming for around 1 million USD.",
    "9_missing_budget": "Buyer: We need some exclusive SVOD titles.",
    "10_explicit_exclusive": "Buyer: Needs to be exclusive.",
    "11_explicit_non_exclusive": "Buyer: Non-exclusive is fine.",
    "12_any_talent": "Buyer: We want Brad Pitt or Tom Cruise.",
    "13_all_talent": "Buyer: We want a movie with both Brad Pitt and Tom Cruise.",
    "14_ambiguous_talent": "Buyer: We want Tom Cruise and Brad Pitt.",
    "15_explicit_negative": "Buyer: Absolutely no horror.",
    "16_soft_negative": "Buyer: Not really looking for horror, but it could work.",
    "17_similarity_title": "Buyer: Something like Inception.",
    "18_unknown_similarity": "Buyer: Something like FakeMovieThatDoesNotExist.",
    "19_future_availability": "Buyer: It's okay if rights start later this year.",
    "20_no_future_availability": "Buyer: We need SVOD rights.",
    "21_bundle_request": "Buyer: We want a package of 10 titles.",
    "22_no_bundle_request": "Buyer: We want action titles.",
    "23_contradictory": "Buyer: We want exclusive. Wait, non-exclusive. Actually exclusive.",
    "24_irrelevant_chatter": "Seller: Nice weather. Buyer: Yes. We need action."
}

def run_tests():
    extractor = BuyerIntelligenceExtractor(provider="omniroute", llm_first=True, base_url="http://localhost:20128", model="local-combo")
    db = SessionLocal()
    scoring_config = ScoringConfig()
    pipeline = RecommendationPipeline(db_session=db, scoring_config=scoring_config)
    
    results = {}
    for name, transcript in scenarios.items():
        print(f"\n======================\nRunning {name}...")
        try:
            extracted = extractor.extract(transcript)
            brief = extracted.structured_brief
            brief_dict = brief.model_dump(exclude_none=True) if brief else None
            
            engine_res = None
            if brief:
                slate_result = pipeline.recommend_now(brief=brief)
                slate_size = 0
                if hasattr(slate_result, 'slate') and hasattr(slate_result.slate, 'recommendations'):
                    slate_size = len(slate_result.slate.recommendations)
                elif hasattr(slate_result, 'bundle') and hasattr(slate_result.bundle, 'recommendations'):
                    slate_size = len(slate_result.bundle.recommendations)
                engine_res = {
                    "slate_size": slate_size,
                }
            
            results[name] = {
                "transcript": transcript,
                "brief": brief_dict,
                "engine": engine_res
            }
        except Exception as e:
            print(f"Error on {name}: {e}")
            results[name] = {"error": str(e)}

    with open("integration_results.json", "w") as f:
        json.dump(results, f, indent=2)

if __name__ == '__main__':
    run_tests()
