"""Tests for _needs_llm_escalation()."""
import pytest
from src.engine.buyer_intelligence import _needs_llm_escalation

def esc(text, raw=None):
    if raw is None:
        raw = {"territory": "AE", "genres": ["Action"]}
    return _needs_llm_escalation(raw, text, confidence_threshold=0.50)

class TestNoEscalationRequired:
    def test_empty_extraction_triggers(self):
        should, reason = esc("I want something interesting", {"territory": None, "genres": None, "requested_talent": None, "positive_preferences": None, "platform": None, "language": None})
        assert should is True
        assert reason == "no_meaningful_extraction"

class TestNegationEscalation:
    def test_without_negation(self):
        should, reason = esc("Action movies without violence")
        assert should is True
        assert reason == "semantic_negation"
    def test_avoid_keyword(self):
        should, reason = esc("Indian movies, avoid any with subtitles")
        assert should is True
        assert reason == "semantic_negation"

class TestReferenceTitleEscalation:
    def test_like_reference(self):
        should, reason = esc("Show me movies like Pathaan for the UAE market")
        assert should is True
        assert reason == "reference_title"
    def test_similar_to(self):
        should, reason = esc("Something similar to RRR but in Hindi")
        assert should is True
        assert reason == "reference_title"

class TestComparisonEscalation:
    def test_less_violent(self):
        should, reason = esc("Action but less violent")
        assert should is True

class TestTemporalEscalation:
    def test_last_5_years(self):
        should, reason = esc("Hindi action movies from the last 5 years")
        assert should is True
        assert reason == "temporal_relative"
    def test_since_year(self):
        should, reason = esc("Bollywood blockbusters since 2020")
        assert should is True
        assert reason == "temporal_relative"

class TestTerritoryContrastEscalation:
    def test_in_but_not(self):
        should, reason = esc("Titles available in India but not UAE")
        assert should is True
        assert reason == "territory_contrast"

class TestSuspiciousTalentEscalation:
    def test_genre_leaked_into_talent(self):
        should, reason = esc("Shah Rukh Khan romantic movies", {"territory": None, "genres": None, "requested_talent": ["Shah Rukh Khan Romantic"], "language": None})
        assert should is True
        assert reason == "suspicious_talent_extraction"
    def test_clean_talent_no_leak(self):
        should, reason = esc("Shah Rukh Khan movies", {"territory": None, "genres": None, "requested_talent": ["Shah Rukh Khan"], "language": None})
        assert reason != "suspicious_talent_extraction"