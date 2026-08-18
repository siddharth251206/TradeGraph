import pytest
from unittest.mock import patch
from datetime import date

from src.engine.brief import StructuredBrief, BriefFieldSource
from src.engine.buyer_intelligence import BuyerIntelligenceExtractor, ExtractionMode

# We mock the LLM output for these 12 semantic cases.
# This proves that IF the LLM extracts the correct JSON (as instructed by the new prompt),
# the StructuredBrief schema and the downstream pipeline wire it correctly without loss.

MOCK_LLM_RESPONSES = {
    # 1. actor + time window
    "Last 10 years of Shah Rukh Khan movies.": {
        "positive_preferences": ["Shah Rukh Khan"],
        "requested_talent": ["Shah Rukh Khan"],
        "release_year_min": date.today().year - 10,
        "provenance": {"requested_talent": "explicit", "release_year_min": "inferred"}
    },
    
    # 2. multiple actors with AND
    "Movies featuring both Shah Rukh Khan and Salman Khan.": {
        "requested_talent": ["Shah Rukh Khan", "Salman Khan"],
        "talent_match_type": "ALL",
        "provenance": {"requested_talent": "explicit", "talent_match_type": "inferred"}
    },
    
    # 3. multiple actors with OR
    "Movies with either Shah Rukh Khan or Salman Khan.": {
        "requested_talent": ["Shah Rukh Khan", "Salman Khan"],
        "talent_match_type": "ANY",
        "provenance": {"requested_talent": "explicit", "talent_match_type": "inferred"}
    },
    
    # 4. actor + genre
    "Shah Rukh Khan romantic movies.": {
        "genres": ["Romance"],
        "requested_talent": ["Shah Rukh Khan"],
        "provenance": {"genres": "explicit", "requested_talent": "explicit"}
    },
    
    # 5. genre + language
    "Hindi crime thrillers": {
        "genres": ["Crime", "Thriller"],
        "language": "Hindi",
        "provenance": {"genres": "explicit", "language": "explicit"}
    },
    
    # 6. genre + negative preference
    "Hindi crime thrillers without excessive violence.": {
        "genres": ["Crime", "Thriller"],
        "language": "Hindi",
        "negative_preferences": ["excessive violence", "violence"],
        "provenance": {"genres": "explicit", "negative_preferences": "explicit"}
    },
    
    # 7. similarity/reference title + modifier
    "Give me titles like Pathaan but less violent.": {
        "content_preferences": "movies similar to Pathaan",
        "negative_preferences": ["violent", "violence"],
        "provenance": {"content_preferences": "inferred", "negative_preferences": "explicit"}
    },
    
    # 8. narrative/theme request
    "Movies about mother-child relationships.": {
        "content_preferences": "movies about mother-child relationships",
        "provenance": {"content_preferences": "explicit"}
    },
    
    # 9. positive vs negative territory relationship
    "Movies available in India but not currently licensed in UAE.": {
        "territory": "IN",
        "negative_preferences": ["currently licensed in UAE"],
        "provenance": {"territory": "explicit", "negative_preferences": "explicit"}
    },
    
    # 10. semantic/counterfactual genre language
    "Give me movies that feel patriotic without necessarily being classified as patriotic.": {
        "content_preferences": "movies that feel patriotic without necessarily being classified as patriotic",
        # NOTE: Genres is intentionally left empty so it doesn't hard-filter.
        "provenance": {"content_preferences": "inferred"}
    },
    
    # 11. temporal constraint
    "Patriotic action movies with major Bollywood actors after 2018.": {
        "genres": ["Action", "Patriotic"],
        "content_preferences": "major Bollywood actors",
        "release_year_min": 2018,
        "provenance": {"genres": "explicit", "release_year_min": "explicit", "content_preferences": "explicit"}
    },
    
    # 12. ambiguous intent
    "I need something good for Sunday evening": {
        "content_preferences": "something good for Sunday evening",
        "audience_description": "Sunday evening viewers",
        "provenance": {"content_preferences": "explicit"}
    }
}


@patch("src.engine.buyer_intelligence._extract_with_llm")
class TestGeneralizedIntentExtraction:

    def setup_method(self):
        # We instantiate with provider="gemini" and a dummy API key to force LLM extraction.
        # The actual API is mocked via @patch("src.engine.buyer_intelligence._extract_with_llm").
        self.extractor = BuyerIntelligenceExtractor(provider="gemini", api_key="mock_key")

    def test_actor_and_time_window(self, mock_llm):
        query = "Last 10 years of Shah Rukh Khan movies."
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        assert "Shah Rukh Khan" in brief.requested_talent
        assert brief.release_year_min == date.today().year - 10

    def test_multiple_actors_with_and(self, mock_llm):
        query = "Movies featuring both Shah Rukh Khan and Salman Khan."
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        assert "Shah Rukh Khan" in brief.requested_talent
        assert "Salman Khan" in brief.requested_talent
        assert brief.talent_match_type == "ALL"

    def test_multiple_actors_with_or(self, mock_llm):
        query = "Movies with either Shah Rukh Khan or Salman Khan."
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        assert "Shah Rukh Khan" in brief.requested_talent
        assert "Salman Khan" in brief.requested_talent
        assert brief.talent_match_type == "ANY"

    def test_actor_and_genre(self, mock_llm):
        query = "Shah Rukh Khan romantic movies."
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        assert "Romance" in brief.genres
        assert "Shah Rukh Khan" in brief.requested_talent

    def test_genre_and_language(self, mock_llm):
        query = "Hindi crime thrillers"
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        assert "Crime" in brief.genres
        assert "Thriller" in brief.genres
        assert brief.language == "Hindi"

    def test_genre_and_negative_preference(self, mock_llm):
        query = "Hindi crime thrillers without excessive violence."
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        assert "excessive violence" in brief.negative_preferences
        assert "Crime" in brief.genres

    def test_similarity_reference_title_with_modifier(self, mock_llm):
        query = "Give me titles like Pathaan but less violent."
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        assert "similar to Pathaan" in brief.content_preferences
        assert "violent" in brief.negative_preferences

    def test_narrative_theme_request(self, mock_llm):
        query = "Movies about mother-child relationships."
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        assert "mother-child relationships" in brief.content_preferences

    def test_positive_vs_negative_territory_relationship(self, mock_llm):
        query = "Movies available in India but not currently licensed in UAE."
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        assert brief.territory == "IN"
        assert "currently licensed in UAE" in brief.negative_preferences

    def test_semantic_counterfactual_genre_language(self, mock_llm):
        query = "Give me movies that feel patriotic without necessarily being classified as patriotic."
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        # Must not be a hard filter!
        assert len(brief.genres) == 0
        assert "patriotic" in brief.content_preferences

    def test_temporal_constraint(self, mock_llm):
        query = "Patriotic action movies with major Bollywood actors after 2018."
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        assert "Action" in brief.genres
        assert brief.release_year_min == 2018

    def test_ambiguous_intent(self, mock_llm):
        query = "I need something good for Sunday evening"
        mock_llm.return_value = MOCK_LLM_RESPONSES[query]
        
        result = self.extractor.extract(query)
        brief = result.structured_brief
        
        assert brief is not None
        assert "Sunday evening" in brief.content_preferences
