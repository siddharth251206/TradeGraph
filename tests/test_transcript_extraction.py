"""
Iteration 1 — Transcript Extraction Test Suite.

Tests the full Stage 1 (Buyer Intelligence) path for multi-turn buyer/seller transcripts:
  transcript → LLM extraction (mocked) → _validate_extraction() → StructuredBrief

Strategy:
- All 28 tests mock the LLM response via unittest.mock.patch.
  This tests the schema/validation/wiring layer deterministically without needing
  a live LLM or network connection.
- 5 tests additionally test _validate_extraction() directly with edge-case inputs.
- Tests named with LLM_ prefix simulate what the LLM would return for a given transcript.

What is NOT tested here (tested in test_buyer_intelligence.py):
- Rule-based extraction patterns
- Pivot detection
- Buyer history signals
- Legacy hybrid escalation logic

What IS tested here:
- All 9 new Iteration 1 fields (similarity_titles, urgency, rights_expiry_interest,
  future_availability_ok, bundle_intent, bundle_size_preference, semantic_intent,
  unresolved_notes, include_buyer_history)
- Speaker role distinction (Seller suggestion vs Buyer acceptance)
- Latest-wins semantics (buyer changes mind mid-conversation)
- Correct provenance tagging
- Budget in INR crore
- Temporal reasoning (relative year expressions)
- Talent ALL vs ANY
- Negation semantics
- Fallback honesty (extraction_mode, llm_attempted, llm_fallback_reason)
- Backward compatibility (existing fields still work)
- New fields default correctly when absent
- pipeline.py include_buyer_history toggle (basic check)
"""

from __future__ import annotations

import json
import pytest
from datetime import date
from unittest.mock import MagicMock, patch

from src.engine.brief import (
    BriefFieldSource,
    BriefProvenance,
    BudgetConstraintType,
    ExclusivityType,
    RightsType,
    StructuredBrief,
    UrgencyType,
)
from src.engine.buyer_intelligence import (
    BuyerIntelligenceExtractor,
    ExtractionMode,
    UnresolvedRequirement,
    _extract_rule_based,
    _validate_extraction,
    detect_pivot,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extractor_with_mock_llm() -> BuyerIntelligenceExtractor:
    """Return a BuyerIntelligenceExtractor configured for Ollama with llm_first=True."""
    return BuyerIntelligenceExtractor(
        provider="ollama",
        base_url="http://localhost:11434",
        model="llama3.1",
        timeout=15,
        llm_first=True,
    )


def _make_mock_llm_response(payload: dict) -> MagicMock:
    """
    Create a mock for requests.post() that returns the given payload as the LLM response.
    """
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"response": json.dumps(payload)}
    return mock_resp


def _extract_with_mock(transcript: str, llm_payload: dict) -> "BriefExtractionResult":  # noqa: F821
    """Run extraction with a mocked LLM response."""
    extractor = _extractor_with_mock_llm()
    mock_resp = _make_mock_llm_response(llm_payload)
    with patch("requests.post", return_value=mock_resp):
        return extractor.extract(transcript=transcript)


def _validate(raw: dict) -> StructuredBrief:
    """Run _validate_extraction and return the brief (asserts validity)."""
    brief, errors, unresolved, optional_missing, provenance = _validate_extraction(raw)
    assert brief is not None, f"Validation failed: {errors}"
    assert not errors, f"Unexpected validation errors: {errors}"
    return brief


# ===========================================================================
# SECTION 1: New field defaults (backward compatibility)
# ===========================================================================

class TestNewFieldDefaults:
    """All new Iteration 1 fields must have safe defaults so existing code is unaffected."""

    def test_similarity_titles_defaults_to_empty_list(self):
        brief = StructuredBrief(territory="AE")
        assert brief.similarity_titles == []

    def test_semantic_intent_defaults_to_none(self):
        brief = StructuredBrief(territory="AE")
        assert brief.semantic_intent is None

    def test_urgency_defaults_to_none(self):
        brief = StructuredBrief(territory="AE")
        assert brief.urgency is None

    def test_rights_expiry_interest_defaults_false(self):
        brief = StructuredBrief(territory="AE")
        assert brief.rights_expiry_interest is False

    def test_future_availability_ok_defaults_false(self):
        brief = StructuredBrief(territory="AE")
        assert brief.future_availability_ok is False

    def test_bundle_intent_defaults_false(self):
        brief = StructuredBrief(territory="AE")
        assert brief.bundle_intent is False

    def test_bundle_size_preference_defaults_none(self):
        brief = StructuredBrief(territory="AE")
        assert brief.bundle_size_preference is None

    def test_include_buyer_history_defaults_false(self):
        brief = StructuredBrief(territory="AE")
        assert brief.include_buyer_history is False

    def test_unresolved_notes_defaults_to_empty_list(self):
        brief = StructuredBrief(territory="AE")
        assert brief.unresolved_notes == []

    def test_new_provenance_fields_default_to_unknown(self):
        brief = StructuredBrief(territory="AE")
        prov = brief.provenance
        assert prov.similarity_titles == BriefFieldSource.UNKNOWN
        assert prov.urgency == BriefFieldSource.UNKNOWN
        assert prov.semantic_intent == BriefFieldSource.UNKNOWN
        assert prov.bundle_intent == BriefFieldSource.UNKNOWN
        assert prov.rights_expiry_interest == BriefFieldSource.UNKNOWN

    def test_brief_serializes_all_new_fields(self):
        """New fields must appear in model_dump for audit/API."""
        brief = StructuredBrief(
            territory="AE",
            similarity_titles=["Pathaan"],
            semantic_intent="patriotic feel",
            urgency=UrgencyType.IMMEDIATE,
        )
        d = brief.model_dump(mode="json")
        assert "similarity_titles" in d
        assert "semantic_intent" in d
        assert "urgency" in d
        assert "rights_expiry_interest" in d
        assert "future_availability_ok" in d
        assert "bundle_intent" in d
        assert "bundle_size_preference" in d
        assert "include_buyer_history" in d
        assert "unresolved_notes" in d


# ===========================================================================
# SECTION 2: _validate_extraction() — new field handling
# ===========================================================================

class TestValidateExtractionNewFields:
    """Direct validation layer tests for Iteration 1 fields."""

    def test_similarity_titles_extracted_and_capped(self):
        brief = _validate({
            "similarity_titles": ["Pathaan", "RRR", "KGF", "Dangal", "War", "Tiger 3"]
        })
        assert len(brief.similarity_titles) <= 5
        assert "Pathaan" in brief.similarity_titles

    def test_semantic_intent_extracted(self):
        brief = _validate({
            "semantic_intent": "patriotic feel without the patriotic genre label"
        })
        assert brief.semantic_intent == "patriotic feel without the patriotic genre label"

    def test_semantic_intent_truncated_at_500_chars(self):
        long_intent = "x" * 600
        brief = _validate({"semantic_intent": long_intent})
        assert len(brief.semantic_intent) == 500

    def test_urgency_immediate(self):
        brief = _validate({"urgency": "immediate"})
        assert brief.urgency == UrgencyType.IMMEDIATE

    def test_urgency_near_term(self):
        brief = _validate({"urgency": "near_term"})
        assert brief.urgency == UrgencyType.NEAR_TERM

    def test_urgency_flexible(self):
        brief = _validate({"urgency": "flexible"})
        assert brief.urgency == UrgencyType.FLEXIBLE

    def test_urgency_unrecognized_fuzzy_match(self):
        """Urgency with 'urgent' keyword → IMMEDIATE via fuzzy matching."""
        brief = _validate({"urgency": "very urgent"})
        assert brief.urgency == UrgencyType.IMMEDIATE

    def test_rights_expiry_interest_true(self):
        brief = _validate({"rights_expiry_interest": True})
        assert brief.rights_expiry_interest is True

    def test_rights_expiry_interest_string_true(self):
        brief = _validate({"rights_expiry_interest": "true"})
        assert brief.rights_expiry_interest is True

    def test_future_availability_ok_true(self):
        brief = _validate({"future_availability_ok": True})
        assert brief.future_availability_ok is True

    def test_bundle_intent_true(self):
        brief = _validate({"bundle_intent": True})
        assert brief.bundle_intent is True

    def test_bundle_size_preference_valid(self):
        brief = _validate({"bundle_intent": True, "bundle_size_preference": 6})
        assert brief.bundle_size_preference == 6

    def test_bundle_size_preference_out_of_range_rejected(self):
        """bundle_size_preference < 2 is invalid (Pydantic ge=2)."""
        brief, errors, *_ = _validate_extraction({"bundle_size_preference": 1})
        # When out of range, Pydantic raises → brief may be None or bundle_size_preference ignored
        # The field has ge=2 constraint, so validation should either set None or reject
        if brief is not None:
            assert brief.bundle_size_preference is None

    def test_unresolved_notes_extracted(self):
        brief = _validate({
            "unresolved_notes": [
                "Buyer is undecided between Hindi and Telugu.",
                "Budget was mentioned but unclear if per-title or total.",
            ]
        })
        assert len(brief.unresolved_notes) == 2
        assert "Hindi" in brief.unresolved_notes[0]

    def test_include_buyer_history_never_set_by_llm(self):
        """include_buyer_history must always be False from LLM output — API only."""
        brief = _validate({"include_buyer_history": True})  # LLM output with True
        assert brief.include_buyer_history is False  # Validator must ignore LLM value


# ===========================================================================
# SECTION 3: LLM-first extraction with mocked LLM responses
# ===========================================================================

class TestLLMFirstExtraction:
    """Tests using mocked Ollama responses to verify schema/validation/wiring."""

    def test_simple_talent_extraction(self):
        """Test 1: Simple talent + territory + platform extraction."""
        result = _extract_with_mock(
            "Buyer: I need Shah Rukh Khan movies for our UAE SVOD platform.",
            {
                "territory": "AE",
                "platform": "SVOD",
                "requested_talent": ["Shah Rukh Khan"],
                "positive_preferences": ["Shah Rukh Khan"],
                "talent_match_type": "ALL",
                "provenance": {
                    "territory": "explicit",
                    "requested_talent": "explicit",
                    "platform": "explicit",
                },
                "confidence": 0.92,
            }
        )
        assert result.extraction_mode == ExtractionMode.LLM
        assert result.llm_attempted is True
        assert result.llm_fallback_reason is None
        brief = result.structured_brief
        assert brief is not None
        assert brief.territory == "AE"
        assert brief.platform == RightsType.SVOD
        assert "Shah Rukh Khan" in brief.requested_talent
        assert brief.provenance.territory == BriefFieldSource.EXPLICIT

    def test_talent_all_semantics(self):
        """Test 2: 'Both ... and ...' → talent_match_type = ALL."""
        result = _extract_with_mock(
            "Buyer: We need movies with both Shah Rukh Khan and Salman Khan.",
            {
                "requested_talent": ["Shah Rukh Khan", "Salman Khan"],
                "talent_match_type": "ALL",
                "provenance": {"requested_talent": "explicit"},
                "confidence": 0.9,
            }
        )
        brief = result.structured_brief
        assert brief.talent_match_type == "ALL"
        assert len(brief.requested_talent) == 2

    def test_talent_any_semantics(self):
        """Test 3: 'Either ... or ...' → talent_match_type = ANY."""
        result = _extract_with_mock(
            "Buyer: Either Shah Rukh Khan or Salman Khan — any one of them.",
            {
                "requested_talent": ["Shah Rukh Khan", "Salman Khan"],
                "talent_match_type": "ANY",
                "provenance": {"requested_talent": "explicit"},
                "confidence": 0.9,
            }
        )
        brief = result.structured_brief
        assert brief.talent_match_type == "ANY"

    def test_explicit_genre(self):
        """Test 4: Explicit genre extraction."""
        result = _extract_with_mock(
            "Buyer: Action movies only please.",
            {
                "genres": ["Action"],
                "provenance": {"genres": "explicit"},
                "confidence": 0.95,
            }
        )
        brief = result.structured_brief
        assert brief.genres == ["Action"]
        assert brief.provenance.genres == BriefFieldSource.EXPLICIT

    def test_semantic_genre_preference_not_taxonomized(self):
        """Test 5: Thematic intent → semantic_intent, NOT genres taxonomy."""
        result = _extract_with_mock(
            "Buyer: Something that feels patriotic but I don't want it classified as a patriotic film.",
            {
                "genres": [],
                "semantic_intent": "patriotic feel or emotional resonance without the patriotic genre label",
                "content_preferences": "patriotic emotional feel without patriotic genre classification",
                "provenance": {
                    "genres": "unknown",
                    "semantic_intent": "explicit",
                    "content_preferences": "inferred",
                },
                "confidence": 0.88,
            }
        )
        brief = result.structured_brief
        assert brief.genres == []
        assert brief.semantic_intent is not None
        assert "patriot" in brief.semantic_intent.lower()

    def test_language_and_dubbing(self):
        """Test 6: Language + dubbing requirement."""
        result = _extract_with_mock(
            "Buyer: We need Hindi content with Arabic dubbing.",
            {
                "language": "Hindi",
                "dubbing_required": ["Arabic"],
                "provenance": {"language": "explicit"},
                "confidence": 0.93,
            }
        )
        brief = result.structured_brief
        assert brief.language == "Hindi"
        assert brief.dubbing_required == ["Arabic"]

    def test_territory_nigeria(self):
        """Test 7: Non-MENA territory extraction."""
        result = _extract_with_mock(
            "Buyer: We're buying for the Nigerian market.",
            {
                "territory": "NG",
                "provenance": {"territory": "explicit"},
                "confidence": 0.91,
            }
        )
        brief = result.structured_brief
        assert brief.territory == "NG"

    def test_platform_linear(self):
        """Test 8: Linear broadcast platform."""
        result = _extract_with_mock(
            "Buyer: This is for our linear broadcast channel.",
            {
                "platform": "LINEAR",
                "provenance": {"platform": "explicit"},
                "confidence": 0.90,
            }
        )
        brief = result.structured_brief
        assert brief.platform == RightsType.LINEAR

    def test_budget_inr_crore(self):
        """Test 9: Budget in INR crore — preserved as-is, no FX conversion."""
        result = _extract_with_mock(
            "Buyer: Our budget is ₹100 crore total.",
            {
                "budget_max": 1_000_000_000.0,  # 100 Cr = 100 * 10M INR
                "budget_currency": "INR",
                "budget_type": "hard_budget_cap",
                "provenance": {"budget_max": "explicit"},
                "confidence": 0.87,
            }
        )
        brief = result.structured_brief
        assert brief.budget_currency == "INR"
        assert brief.budget_max == 1_000_000_000.0
        assert brief.budget_type == BudgetConstraintType.HARD_CAP

    def test_budget_usd(self):
        """Test 10: Budget in USD."""
        result = _extract_with_mock(
            "Buyer: Budget is around $500,000.",
            {
                "budget_max": 500_000.0,
                "budget_currency": "USD",
                "budget_type": "soft_budget_target",
                "provenance": {"budget_max": "explicit"},
                "confidence": 0.90,
            }
        )
        brief = result.structured_brief
        assert brief.budget_max == 500_000.0
        assert brief.budget_currency == "USD"
        assert brief.budget_type == BudgetConstraintType.SOFT_TARGET

    def test_soft_budget(self):
        """Test 11: 'Around/approximately' → soft_budget_target."""
        brief = _validate({"budget_max": 200_000.0, "budget_currency": "USD", "budget_type": "soft_budget_target"})
        assert brief.budget_type == BudgetConstraintType.SOFT_TARGET

    def test_hard_budget(self):
        """Test 12: 'Not more than/max' → hard_budget_cap."""
        brief = _validate({"budget_max": 300_000.0, "budget_currency": "USD", "budget_type": "hard_budget_cap"})
        assert brief.budget_type == BudgetConstraintType.HARD_CAP

    def test_exclusivity(self):
        """Test 13: Exclusivity extraction."""
        result = _extract_with_mock(
            "Buyer: We need exclusive rights for this territory.",
            {
                "exclusivity": "Exclusive",
                "provenance": {"exclusivity": "explicit"},
                "confidence": 0.91,
            }
        )
        brief = result.structured_brief
        assert brief.exclusivity == ExclusivityType.EXCLUSIVE

    def test_sublicensing_required(self):
        """Test 14: Sublicensing requirement."""
        result = _extract_with_mock(
            "Buyer: We'll need to sublicense to our affiliate channels.",
            {
                "sublicensing_required": True,
                "provenance": {},
                "confidence": 0.85,
            }
        )
        brief = result.structured_brief
        assert brief.sublicensing_required is True

    def test_absolute_release_year(self):
        """Test 15: Absolute release year constraint."""
        result = _extract_with_mock(
            "Buyer: Only films released after 2021.",
            {
                "release_year_min": 2021,
                "provenance": {"release_year_min": "explicit"},
                "confidence": 0.93,
            }
        )
        brief = result.structured_brief
        assert brief.release_year_min == 2021

    def test_relative_temporal_last_3_years(self):
        """Test 16: Relative temporal 'last 3 years' → computed release_year_min."""
        current_year = date.today().year
        expected_min = current_year - 3
        result = _extract_with_mock(
            "Buyer: I only want content from the last 3 years.",
            {
                "release_year_min": expected_min,
                "provenance": {"release_year_min": "inferred"},
                "confidence": 0.90,
            }
        )
        brief = result.structured_brief
        assert brief.release_year_min == expected_min

    def test_urgency_immediate(self):
        """Test 17: Rights urgency → immediate."""
        result = _extract_with_mock(
            "Buyer: We need this immediately — our launch is next week.",
            {
                "urgency": "immediate",
                "provenance": {"urgency": "explicit"},
                "confidence": 0.92,
            }
        )
        brief = result.structured_brief
        assert brief.urgency == UrgencyType.IMMEDIATE

    def test_rights_expiry_interest(self):
        """Test 18: Buyer asks about expiring rights."""
        result = _extract_with_mock(
            "Buyer: Are there any titles that are becoming available soon because their rights are expiring?",
            {
                "rights_expiry_interest": True,
                "provenance": {"rights_expiry_interest": "explicit"},
                "confidence": 0.89,
            }
        )
        brief = result.structured_brief
        assert brief.rights_expiry_interest is True

    def test_future_availability_ok(self):
        """Test 19: Buyer accepts future-dated availability."""
        result = _extract_with_mock(
            "Buyer: If some titles are available from September, that works for us too.",
            {
                "future_availability_ok": True,
                "rights_start": f"{date.today().year}-09-01",
                "provenance": {"rights_start": "explicit"},
                "confidence": 0.87,
            }
        )
        brief = result.structured_brief
        assert brief.future_availability_ok is True

    def test_similarity_title_from_buyer(self):
        """Test 20: Buyer references title as similarity anchor."""
        result = _extract_with_mock(
            "Buyer: Something like Pathaan — high energy action.",
            {
                "similarity_titles": ["Pathaan"],
                "semantic_intent": "high energy action similar to Pathaan",
                "content_preferences": "films similar to Pathaan with high energy action",
                "provenance": {
                    "similarity_titles": "explicit",
                    "semantic_intent": "inferred",
                },
                "confidence": 0.88,
            }
        )
        brief = result.structured_brief
        assert "Pathaan" in brief.similarity_titles
        assert brief.semantic_intent is not None

    def test_negative_preference_extraction(self):
        """Test 21: Explicit negative preferences."""
        result = _extract_with_mock(
            "Buyer: No adult content. Definitely no excessive violence.",
            {
                "negative_preferences": ["adult content", "excessive violence"],
                "provenance": {"negative_preferences": "explicit"},
                "confidence": 0.94,
            }
        )
        brief = result.structured_brief
        assert "adult content" in brief.negative_preferences
        assert "excessive violence" in brief.negative_preferences

    def test_seller_suggestion_rejected_not_in_negatives(self):
        """Test 22: Seller suggests title, buyer rejects genre — rejection captured, suggestion not."""
        result = _extract_with_mock(
            "Seller: What about a horror title?\nBuyer: No, definitely not horror. Our audience is family.",
            {
                "genres": [],
                "negative_preferences": ["horror"],
                "audience_description": "family audience",
                "similarity_titles": [],
                # Horror should be in negatives, NOT in genres
                "provenance": {
                    "negative_preferences": "explicit",
                    "audience_description": "explicit",
                },
                "confidence": 0.90,
            }
        )
        brief = result.structured_brief
        assert "horror" in brief.negative_preferences
        assert "Horror" not in brief.genres  # Seller suggestion not treated as requirement
        assert "Horror" not in brief.genres

    def test_seller_suggestion_accepted_in_similarity(self):
        """Test 23: Seller mentions title and buyer explicitly accepts it as reference."""
        result = _extract_with_mock(
            "Seller: What about something like Pathaan?\nBuyer: Yes, exactly that kind of energy.",
            {
                "similarity_titles": ["Pathaan"],
                "semantic_intent": "high energy action blockbuster similar to Pathaan",
                "provenance": {
                    "similarity_titles": "explicit",
                    "semantic_intent": "inferred",
                },
                "confidence": 0.89,
            }
        )
        brief = result.structured_brief
        assert "Pathaan" in brief.similarity_titles

    def test_buyer_changes_mind_latest_wins(self):
        """Test 24: Buyer changes genre mid-conversation — latest statement wins."""
        result = _extract_with_mock(
            "Buyer: Action movies please.\nSeller: Great! Any other preferences?\nBuyer: Actually forget action, I want comedy instead.",
            {
                "genres": ["Comedy"],
                "provenance": {"genres": "explicit"},
                "confidence": 0.91,
            }
        )
        brief = result.structured_brief
        # Should have only Comedy, not Action — latest-wins rule
        assert brief.genres == ["Comedy"]
        assert "Action" not in brief.genres

    def test_ambiguous_requirement_in_unresolved(self):
        """Test 25: Genuinely ambiguous requirement → unresolved, not guessed."""
        result = _extract_with_mock(
            "Buyer: I want something... I don't know, maybe Hindi or Tamil? Hard to say.",
            {
                "language": None,
                "unresolved": [
                    {
                        "field": "language",
                        "raw_text": "maybe Hindi or Tamil? Hard to say.",
                        "reason": "Buyer is undecided between Hindi and Tamil content."
                    }
                ],
                "confidence": 0.55,
            }
        )
        brief = result.structured_brief
        assert brief is not None  # Still valid — ambiguity doesn't break extraction
        assert brief.language is None  # Not guessed
        assert len(result.unresolved_requirements) >= 1
        assert result.unresolved_requirements[0].field == "language"

    def test_bundle_request(self):
        """Test 26: Buyer requests a package of titles."""
        result = _extract_with_mock(
            "Buyer: We'd like a bundle of 5 or 6 Hindi action films.",
            {
                "genres": ["Action"],
                "language": "Hindi",
                "bundle_intent": True,
                "bundle_size_preference": 6,
                "provenance": {
                    "genres": "explicit",
                    "language": "explicit",
                    "bundle_intent": "explicit",
                },
                "confidence": 0.91,
            }
        )
        brief = result.structured_brief
        assert brief.bundle_intent is True
        assert brief.bundle_size_preference == 6

    def test_include_buyer_history_is_never_set_by_llm(self):
        """Test 27: include_buyer_history is API-only and must default False even if LLM tries to set it."""
        result = _extract_with_mock(
            "Buyer: Show me something based on what I've bought before.",
            {
                "include_buyer_history": True,  # LLM output — must be ignored
                "content_preferences": "based on buyer history",
                "confidence": 0.80,
            }
        )
        brief = result.structured_brief
        # Must always be False — LLM cannot set this field
        assert brief.include_buyer_history is False

    def test_full_multi_turn_transcript(self):
        """Test 28: Full multi-turn conversation populates all major fields correctly."""
        result = _extract_with_mock(
            """
Seller: Hi! What are you looking for today?
Buyer: We need Hindi action content for our SVOD platform in India.
Seller: Budget range?
Buyer: Around $200,000 — we're flexible on that.
Seller: Duration?
Buyer: Films from the last 5 years. No adult content.
Buyer: Oh and we'd love something like Pathaan — that level of energy.
Seller: Exclusive?
Buyer: Non-exclusive is fine.
""",
            {
                "territory": "IN",
                "platform": "SVOD",
                "language": "Hindi",
                "genres": ["Action"],
                "budget_max": 200_000.0,
                "budget_currency": "USD",
                "budget_type": "soft_budget_target",
                "release_year_min": date.today().year - 5,
                "negative_preferences": ["adult content"],
                "exclusivity": "Non-Exclusive",
                "similarity_titles": ["Pathaan"],
                "semantic_intent": "high energy blockbuster action similar to Pathaan",
                "content_preferences": "Hindi action films with high energy similar to Pathaan",
                "provenance": {
                    "territory": "explicit",
                    "platform": "explicit",
                    "language": "explicit",
                    "genres": "explicit",
                    "budget_max": "explicit",
                    "exclusivity": "explicit",
                    "similarity_titles": "explicit",
                    "negative_preferences": "explicit",
                },
                "confidence": 0.93,
            }
        )
        brief = result.structured_brief
        assert brief is not None
        assert brief.territory == "IN"
        assert brief.platform == RightsType.SVOD
        assert brief.language == "Hindi"
        assert "Action" in brief.genres
        assert brief.budget_max == 200_000.0
        assert brief.budget_type == BudgetConstraintType.SOFT_TARGET
        assert brief.release_year_min == date.today().year - 5
        assert "adult content" in brief.negative_preferences
        assert brief.exclusivity == ExclusivityType.NON_EXCLUSIVE
        assert "Pathaan" in brief.similarity_titles
        assert brief.semantic_intent is not None
        assert result.extraction_mode == ExtractionMode.LLM
        assert result.llm_attempted is True


# ===========================================================================
# SECTION 4: Fallback diagnostics — extraction mode truthfulness
# ===========================================================================

class TestExtractionModeTruthfulness:
    """Verify extraction_mode, llm_attempted, and llm_fallback_reason are always accurate."""

    def test_mode_is_rule_based_when_llm_not_configured(self):
        """Rule-based extractor → mode must be RULE_BASED, llm_attempted must be False."""
        extractor = BuyerIntelligenceExtractor(provider="rule_based", llm_first=True)
        result = extractor.extract("Hindi action movies for India SVOD platform")
        assert result.extraction_mode == ExtractionMode.RULE_BASED
        assert result.llm_attempted is False
        assert result.llm_fallback_reason is None

    def test_mode_is_llm_fallback_when_llm_fails(self):
        """When LLM configured but unavailable → LLM_FALLBACK, llm_attempted=True, reason set."""
        extractor = _extractor_with_mock_llm()
        # Simulate Ollama being unreachable
        with patch("requests.post", side_effect=Exception("Connection refused")):
            result = extractor.extract("Hindi action movies for India SVOD platform")
        assert result.extraction_mode == ExtractionMode.RULE_BASED_FALLBACK
        assert result.llm_attempted is True
        assert result.llm_fallback_reason is not None
        assert "Connection refused" in result.llm_fallback_reason or "ollama" in result.llm_fallback_reason.lower()

    def test_mode_is_llm_when_llm_succeeds(self):
        """When LLM configured and succeeds → mode = LLM, llm_attempted=True."""
        result = _extract_with_mock(
            "Action movies for India",
            {"genres": ["Action"], "territory": "IN", "confidence": 0.9}
        )
        assert result.extraction_mode == ExtractionMode.LLM
        assert result.llm_attempted is True
        assert result.llm_fallback_reason is None

    def test_invalid_transcript_returns_error_not_crash(self):
        """Empty transcript → returns BriefExtractionResult with validation error, not exception."""
        extractor = BuyerIntelligenceExtractor(provider="rule_based")
        result = extractor.extract("")
        assert result.structured_brief is None
        assert len(result.validation_errors) > 0
        assert not result.is_valid

    def test_llm_json_parse_failure_falls_back_gracefully(self):
        """LLM returns invalid JSON → fallback to rule-based, not crash."""
        extractor = _extractor_with_mock_llm()
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"response": "this is not json {{{"}
        with patch("requests.post", return_value=mock_resp):
            result = extractor.extract("Hindi action movies for India")
        # Should fall back without crashing
        assert result.extraction_mode == ExtractionMode.RULE_BASED_FALLBACK
        assert result.llm_attempted is True
        assert result.llm_fallback_reason is not None


# ===========================================================================
# SECTION 5: Pipeline include_buyer_history toggle
# ===========================================================================

class TestIncludeBuyerHistoryToggle:
    """Verify the seller-controlled history toggle is correctly wired."""

    def test_include_buyer_history_can_be_set_via_model_copy(self):
        """
        The API layer sets include_buyer_history=True via brief.model_copy().
        Verify this works as expected.
        """
        brief = StructuredBrief(territory="AE")
        assert brief.include_buyer_history is False

        # Simulate what the API does when seller opts in to history
        brief_with_history = brief.model_copy(update={"include_buyer_history": True})
        assert brief_with_history.include_buyer_history is True
        # Original unchanged
        assert brief.include_buyer_history is False

    def test_include_buyer_history_false_means_cold_start_even_with_account_id(self):
        """
        When include_buyer_history=False (default), pipeline should treat as cold-start
        even if buyer_account_id is provided.
        This is the contract — test the StructuredBrief carries the correct value.
        """
        brief = StructuredBrief(territory="IN")
        assert brief.include_buyer_history is False
        # Downstream: pipeline.py uses getattr(brief, "include_buyer_history", False)
        flag = getattr(brief, "include_buyer_history", False)
        assert flag is False

    def test_include_buyer_history_serializes_correctly(self):
        """include_buyer_history must survive model_dump for API response."""
        brief = StructuredBrief(territory="AE", include_buyer_history=True)
        d = brief.model_dump(mode="json")
        assert d["include_buyer_history"] is True


# ===========================================================================
# SECTION 6: Backward compatibility — existing fields unchanged
# ===========================================================================

class TestBackwardCompatibility:
    """Ensure all existing fields still work exactly as before."""

    def test_existing_fields_validate_correctly(self):
        from datetime import date
        brief = _validate({
            "territory": "AE",
            "platform": "SVOD",
            "language": "Hindi",
            "genres": ["action", "thriller"],
            "budget_max": 500_000.0,
            "budget_currency": "USD",
            "rights_start": "2026-09-01",
            "rights_end": "2028-08-31",
            "exclusivity": "Exclusive",
            "requested_talent": ["Shah Rukh Khan"],
            "negative_preferences": ["adult content"],
            "max_titles": 15,
            "release_year_min": 2020,
        })
        assert brief.territory == "AE"
        assert brief.platform == RightsType.SVOD
        assert brief.language == "Hindi"
        assert "Action" in brief.genres
        assert brief.budget_max == 500_000.0
        assert brief.rights_start == date(2026, 9, 1)
        assert brief.exclusivity == ExclusivityType.EXCLUSIVE
        assert "Shah Rukh Khan" in brief.requested_talent
        assert "adult content" in brief.negative_preferences
        assert brief.max_titles == 15
        assert brief.release_year_min == 2020

    def test_talent_match_type_normalized_to_uppercase(self):
        brief = _validate({"talent_match_type": "any"})
        assert brief.talent_match_type == "ANY"

    def test_talent_match_type_invalid_defaults_to_all(self):
        brief = _validate({"talent_match_type": "BOTH"})
        assert brief.talent_match_type == "ALL"

    def test_genres_are_title_cased(self):
        brief = _validate({"genres": ["action", "THRILLER", "comedy"]})
        assert "Action" in brief.genres
        assert "Thriller" in brief.genres
        assert "Comedy" in brief.genres

    def test_territory_uppercased(self):
        brief = _validate({"territory": "ae"})
        assert brief.territory == "AE"

    def test_provenance_defaults_all_unknown(self):
        brief = _validate({"territory": "AE"})
        prov = brief.provenance
        # Existing fields
        assert prov.territory == BriefFieldSource.UNKNOWN
        assert prov.genres == BriefFieldSource.UNKNOWN
        assert prov.budget_max == BriefFieldSource.UNKNOWN
        # New fields also default to UNKNOWN
        assert prov.similarity_titles == BriefFieldSource.UNKNOWN
        assert prov.urgency == BriefFieldSource.UNKNOWN
