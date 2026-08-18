import pytest
from src.engine.talent_matching import extract_person_names_from_text
from src.engine.pipeline import RecommendationPipeline
from src.db.session import SessionLocal

def test_extract_person_names_rule_based_generalized():
    # 1. Single and multiple people with "and", "or", "&", ","
    assert set(extract_person_names_from_text("Movies featuring both Shah Rukh Khan and Salman Khan")[0]) == {"Shah Rukh Khan", "Salman Khan"}
    assert set(extract_person_names_from_text("films by Christopher Nolan or Steven Spielberg")[0]) == {"Christopher Nolan", "Steven Spielberg"}
    assert set(extract_person_names_from_text("movies starring Tom Cruise & Brad Pitt")[0]) == {"Tom Cruise", "Brad Pitt"}
    assert set(extract_person_names_from_text("titles with Aamir Khan, Salman Khan, and Shah Rukh Khan")[0]) == {"Aamir Khan", "Salman Khan", "Shah Rukh Khan"}
    
    # 2. Natural constructions
    assert extract_person_names_from_text("movies featuring Leonardo DiCaprio")[0] == ["Leonardo Dicaprio"]
    assert set(extract_person_names_from_text("movies featuring John Doe and Jane Doe")[0]) == {"John Doe", "Jane Doe"}
    assert extract_person_names_from_text("movies starring Harrison Ford")[0] == ["Harrison Ford"]
    assert extract_person_names_from_text("movies with Tom Hanks")[0] == ["Tom Hanks"]
    assert extract_person_names_from_text("films by Martin Scorsese")[0] == ["Martin Scorsese"]
    assert extract_person_names_from_text("movies directed by Quentin Tarantino")[0] == ["Quentin Tarantino"]
    assert extract_person_names_from_text("Will Smith movies")[0] == ["Will Smith"]
    
    # 3. Actor names at the end of the query (with punctuation and without)
    assert extract_person_names_from_text("I want movies starring Shah Rukh Khan")[0] == ["Shah Rukh Khan"]
    assert extract_person_names_from_text("I want movies starring Shah Rukh Khan.")[0] == ["Shah Rukh Khan"]
    assert extract_person_names_from_text("Give me all Shah Rukh Khan movies.")[0] == ["Shah Rukh Khan"]
    
    # 4. Ensure it doesn't treat fluff words as names
    # "both" and "all" shouldn't be captured
    assert extract_person_names_from_text("movies featuring both Brad Pitt and Angelina Jolie")[0] == ["Brad Pitt", "Angelina Jolie"]
    
    # 5. Actor + genre, actor + territory
    assert extract_person_names_from_text("action movies starring Keanu Reeves")[0] == ["Keanu Reeves"]
    assert extract_person_names_from_text("movies with Jackie Chan for UAE")[0] == ["Jackie Chan"]


def test_pipeline_without_llm(monkeypatch):
    """
    Explicit test proving the recommendation engine can execute the complete
    buyer-query -> recommendation flow with the external LLM disabled.
    """
    # Disable LLM by forcing a blank API key
    from src.engine.buyer_intelligence import BuyerIntelligenceExtractor
    extractor = BuyerIntelligenceExtractor(api_key="")
    
    # 1. Extract intent without LLM
    query = "Movies featuring Shah Rukh Khan"
    extraction_result = extractor.extract(query)
    
    # Ensure it extracted the brief
    assert extraction_result.structured_brief is not None
    assert "Shah Rukh Khan" in extraction_result.structured_brief.requested_talent
    
    # 2. Run pipeline
    with SessionLocal() as db:
        pipeline = RecommendationPipeline(db)
        
        # Pass the extracted brief to the pipeline
        result = pipeline.run(brief=extraction_result.structured_brief, buyer_account_id=1)
        
        # The pipeline should complete and return candidates
        assert result.slate is not None
        
        # Verify talent match was scored
        talent_matches = [getattr(c, "talent_match", 0) for c in result.slate.titles if getattr(c, "talent_match", 0) >= 0.5]
        assert len(talent_matches) > 0, "No candidates received a positive talent_match score"

