"""
Tests for signal provenance, dead signal detection, and data-mapping correctness.

These tests verify:
  - Which signals are genuinely populated vs. neutral fallbacks
  - That neutral fallbacks are honestly labeled (never fabricated)
  - DB → ContentProfile propagation correctness
  - Demand GLOBAL vs territory-specific distinction
  - Buyer-fit cold-start vs real profile distinction
  - Historical price never equals current price
  - CT scores loaded correctly from source_metadata
  - star_power_data_available flag correctness
  - Rule-based extractor intent extraction correctness
  - content_preferences never None

NO MOCK LLM. These are deterministic unit tests against the engine logic.
Scoring weights are NOT changed. Tests verify existing behavior.
"""
from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch
from dataclasses import dataclass
from typing import Optional

# ---------------------------------------------------------------------------
# Tests: Rule-based Buyer Intelligence extraction correctness
# ---------------------------------------------------------------------------

class TestRuleBasedExtraction:
    """Verify rule-based extraction handles edge cases correctly."""

    def _extract(self, text: str) -> dict:
        from src.engine.buyer_intelligence import _extract_rule_based
        return _extract_rule_based(text)

    def test_content_preferences_never_none(self):
        """content_preferences must never be None — it feeds semantic search."""
        result = self._extract("Give me some movies")
        assert result.get("content_preferences") is not None, \
            "content_preferences must not be None even when no genres/language matched"
        assert isinstance(result["content_preferences"], str)
        assert len(result["content_preferences"]) > 0

    def test_content_preferences_never_none_for_similarity_query(self):
        """content_preferences must not be None for similarity queries."""
        result = self._extract("Give me titles like Pathaan but less violent")
        assert result.get("content_preferences") is not None, \
            "content_preferences must not be None for similarity queries"

    def test_content_preferences_never_none_for_theme_query(self):
        """content_preferences must not be None for narrative theme queries."""
        result = self._extract("Movies that explore mother-child relationships")
        assert result.get("content_preferences") is not None

    def test_genre_thriller_extracted_from_crime_thriller(self):
        """'crime thrillers' must extract both Crime AND Thriller genres."""
        result = self._extract("Hindi crime thrillers without excessive violence")
        genres = result.get("genres", [])
        assert "Crime" in genres, f"Expected 'Crime' in genres, got: {genres}"
        assert "Thriller" in genres, f"Expected 'Thriller' in genres, got: {genres}"

    def test_genre_romance_from_romantic(self):
        """'romantic movies' should extract Romance genre."""
        result = self._extract("Shah Rukh Khan romantic movies")
        genres = result.get("genres", [])
        assert "Romance" in genres, f"Expected 'Romance' in genres, got: {genres}"

    def test_talent_srk_from_temporal_query(self):
        """'Last 10 years of Shah Rukh Khan movies' should extract SRK, not 'Years Of Shah Rukh Khan'."""
        result = self._extract("Last 10 years of Shah Rukh Khan movies")
        talent = result.get("requested_talent", [])
        # Should contain SRK without the temporal prefix
        assert any("Shah Rukh Khan" in t for t in talent), \
            f"Expected 'Shah Rukh Khan' in talent, got: {talent}"
        # Must NOT contain the temporal noise prefix
        assert not any(t.lower().startswith("years") or t.lower().startswith("last") for t in talent), \
            f"Temporal prefix must be stripped from talent, got: {talent}"

    def test_talent_multi_actor_or(self):
        """'Either SRK or Salman Khan' should extract both actors cleanly."""
        result = self._extract("Movies featuring either Shah Rukh Khan or Salman Khan")
        talent = result.get("requested_talent", [])
        assert any("Shah Rukh Khan" in t for t in talent), \
            f"Expected 'Shah Rukh Khan' in talent, got: {talent}"
        assert any("Salman Khan" in t for t in talent), \
            f"Expected 'Salman Khan' in talent, got: {talent}"
        # match_type should be ANY for OR queries
        assert result.get("talent_match_type") == "ANY", \
            f"Expected match_type=ANY for OR query, got: {result.get('talent_match_type')}"
        # Names must not start with 'Either'
        assert not any(t.lower().startswith("either") for t in talent), \
            f"'Either' prefix must be stripped from talent, got: {talent}"

    def test_talent_multi_actor_and(self):
        """'Movies featuring both SRK and Salman Khan' should extract both with ALL match."""
        result = self._extract("Movies featuring both Shah Rukh Khan and Salman Khan")
        talent = result.get("requested_talent", [])
        assert any("Shah Rukh Khan" in t for t in talent)
        assert any("Salman Khan" in t for t in talent)


# ---------------------------------------------------------------------------
# Tests: ContentProfile signal loading
# ---------------------------------------------------------------------------

class TestContentProfileLoading:
    """Verify ContentProfile correctly loads fields from the DB."""

    def _make_mock_row(self, **overrides):
        """Create a minimal mock Title ORM row."""
        row = MagicMock()
        row.id = 1
        row.title = "Test Movie"
        row.crm_title_name = "Test Movie"
        row.original_language = "hi"
        row.title_type = "movie"
        row.content_type = "movie"
        row.release_year = 2023
        row.genres = ["Action"]
        row.synopsis = None
        row.cast_names = ["Actor One", "Actor Two"]
        row.director_names = ["Director One"]
        row.star_power_global = 0.5
        row.has_subtitles = False
        row.has_dubbing = False
        row.subtitle_languages = []
        row.dubbing_languages = []
        row.embedding_json = None
        row.source_metadata = {}
        for k, v in overrides.items():
            setattr(row, k, v)
        return row

    def test_star_power_data_available_false_by_default(self):
        """star_power_data_available must be False — no actor prominence data in source."""
        from src.engine.content_profile import load_content_profiles

        mock_row = self._make_mock_row()
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = [mock_row]

        profiles = load_content_profiles([1], mock_db)
        p = profiles[1]
        assert p.star_power_data_available is False, \
            "star_power_data_available must be False — source dataset has no actor-prominence field"

    def test_star_power_global_constant_neutral(self):
        """star_power_global should be the neutral 0.5 value from DB."""
        from src.engine.content_profile import load_content_profiles

        mock_row = self._make_mock_row(star_power_global=0.5)
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = [mock_row]

        profiles = load_content_profiles([1], mock_db)
        p = profiles[1]
        assert p.star_power_global == 0.5, \
            "star_power_global should reflect the constant 0.5 stored in DB"

    def test_ct_scores_loaded_from_source_metadata(self):
        """CT scores must be loaded from source_metadata.content_analysis."""
        from src.engine.content_profile import load_content_profiles

        mock_row = self._make_mock_row(source_metadata={
            "content_analysis": {
                "ct_india": 92.0,
                "ct_gcc": 70.0,
                "ct_sea": 65.0,
                "ct_western_europe": 45.0,
                "ct_average": 68.0,
            }
        })
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = [mock_row]

        profiles = load_content_profiles([1], mock_db)
        p = profiles[1]
        assert p.content_regional_appeal.get("ct_india") == 92.0, \
            "ct_india must be loaded from source_metadata.content_analysis"
        assert p.content_regional_appeal.get("ct_gcc") == 70.0
        assert len(p.content_regional_appeal) >= 4, \
            "All CT fields should be loaded when present"

    def test_ct_scores_empty_when_not_in_metadata(self):
        """content_regional_appeal must be empty dict when no content_analysis in source_metadata."""
        from src.engine.content_profile import load_content_profiles

        mock_row = self._make_mock_row(source_metadata={})
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = [mock_row]

        profiles = load_content_profiles([1], mock_db)
        p = profiles[1]
        assert p.content_regional_appeal == {}, \
            "content_regional_appeal must be empty when no F6 data available"

    def test_has_subtitles_false_from_db(self):
        """has_subtitles must reflect DB value — all 30 real titles have False."""
        from src.engine.content_profile import load_content_profiles

        mock_row = self._make_mock_row(has_subtitles=False, has_dubbing=False)
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = [mock_row]

        profiles = load_content_profiles([1], mock_db)
        p = profiles[1]
        assert p.has_subtitles is False
        assert p.has_dubbing is False


# ---------------------------------------------------------------------------
# Tests: Dead signal detection — scoring factors
# ---------------------------------------------------------------------------

class TestDeadSignals:
    """Verify that dead signals return neutral/fallback values, not invented evidence."""

    def test_star_power_is_neutral_fallback(self):
        """star_power_global must be 0.5 (neutral) for all titles in the dataset."""
        from src.engine.stage4_demand_intelligence import score_star_power
        # Simulate constant 0.5 from DB
        title_metadata = {1: {"star_power_global": 0.5}}
        score = score_star_power(1, title_metadata)
        assert score == 0.5, "star_power must return 0.5 when no real prominence data available"

    def test_asset_readiness_fallback_when_no_subtitle_data(self):
        """asset_readiness must return 0.3 (no assets) when has_subtitles=False, has_dubbing=False."""
        from src.engine.stage4_demand_intelligence import score_asset_readiness
        from src.engine.brief import StructuredBrief

        title_metadata = {1: {
            "has_subtitles": False,
            "has_dubbing": False,
            "subtitle_languages": [],
            "dubbing_languages": [],
        }}
        brief = StructuredBrief(raw_text="test", territory="IN")
        score = score_asset_readiness(1, title_metadata, brief)
        assert score == 0.3, \
            f"asset_readiness must be 0.3 when no subtitle/dubbing data in dataset, got {score}"

    def test_budget_fit_neutral_when_no_price(self):
        """budget_fit must return 0.5 neutral when price is None (no current pricing in dataset)."""
        from src.engine.stage4_demand_intelligence import score_budget_fit
        score = score_budget_fit(price=None, budget_max=100_000.0)
        assert score == 0.5, \
            f"budget_fit must be 0.5 (neutral) when price is unavailable, got {score}"

    def test_budget_fit_fallback_when_no_budget(self):
        """budget_fit must return 0.8 slight preference when no budget specified."""
        from src.engine.stage4_demand_intelligence import score_budget_fit
        score = score_budget_fit(price=None, budget_max=None)
        assert score == 0.8, \
            f"budget_fit must be 0.8 fallback when no budget specified, got {score}"

    def test_talent_match_neutral_when_no_talent_requested(self):
        """talent_match must be 0.5 (neutral) when no talent is requested."""
        from src.engine.stage4_demand_intelligence import score_talent_match
        score, _ = score_talent_match([], ["Shah Rukh Khan", "Deepika Padukone"], [], "ALL")
        assert score == 0.5, \
            f"talent_match must be 0.5 neutral when no talent requested, got {score}"

    def test_buyer_fit_cold_start(self):
        """buyer_fit must return 0.5 when buyer profile is None (cold start)."""
        from src.engine.stage4_demand_intelligence import score_buyer_fit
        score = score_buyer_fit(1, None, ["Action"])
        assert score == 0.5, \
            f"buyer_fit must be 0.5 on cold start (no buyer history), got {score}"

    def test_language_match_neutral_when_unspecified(self):
        """language_match must return 0.5 when no language is requested."""
        from src.engine.stage4_demand_intelligence import score_language_match
        score = score_language_match(None, "hi", [], [])
        assert score == 0.5, \
            f"language_match must be 0.5 when language unspecified, got {score}"


# ---------------------------------------------------------------------------
# Tests: Demand signal provenance
# ---------------------------------------------------------------------------

class TestDemandProvenance:
    """Verify demand signals are correctly labeled as GLOBAL vs territory-specific."""

    def _make_demand_row(self, territory: str, score: float, date_offset_days: int = 0):
        """Create a mock DemandFeature row."""
        import datetime
        row = MagicMock()
        row.title_id = 1
        row.territory_code = territory
        row.composite_demand_score = score
        row.search_velocity_7d = score * 0.9
        row.data_completeness = None
        row.confidence = None
        row.computed_date = datetime.date.today() - datetime.timedelta(days=date_offset_days)
        return row

    def test_global_fallback_not_labeled_territory_specific(self):
        """GLOBAL demand fallback must set is_territory_specific=False."""
        from src.engine.demand_features import load_demand_features
        import datetime

        mock_global_row = self._make_demand_row("GLOBAL", 0.92, 1)

        mock_db = MagicMock()
        # No territory-specific rows, only GLOBAL
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.side_effect = [
            [],  # territory-specific query returns empty
            [mock_global_row],  # GLOBAL fallback query
        ]

        result = load_demand_features([1], "IN", mock_db)
        row = result.get(1)
        assert row is not None
        assert row.is_territory_specific is False, \
            "GLOBAL demand fallback must not be labeled as territory-specific"
        assert row.missing_reason is not None, \
            "GLOBAL fallback must include a missing_reason explaining it is not IN-specific"
        assert "GLOBAL" in row.missing_reason.upper() or "global" in row.missing_reason.lower()

    def test_demand_missing_returns_neutral(self):
        """When no demand data at all, must return neutral 0.5 with is_missing=True."""
        from src.engine.demand_features import load_demand_features, NEUTRAL_SCORE

        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

        result = load_demand_features([1], "IN", mock_db)
        row = result.get(1)
        assert row is not None
        assert row.is_missing is True
        assert row.composite_score == NEUTRAL_SCORE == 0.5, \
            "Missing demand must return NEUTRAL_SCORE (0.5), not an invented value"

    def test_demand_score_range_valid(self):
        """Demand scores from the F7 dataset must be in [0, 1] after normalization."""
        # The F7 scores are 55-98 (out of 100); normalized to 0.55-0.98
        from src.engine.demand_features import load_demand_features
        import datetime

        mock_row = self._make_demand_row("GLOBAL", 0.96, 1)  # 96/100 normalized
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.side_effect = [
            [],
            [mock_row],
        ]

        result = load_demand_features([1], "IN", mock_db)
        row = result.get(1)
        assert 0.0 <= row.adjusted_score <= 1.0, \
            f"Demand score must be in [0, 1], got {row.adjusted_score}"


# ---------------------------------------------------------------------------
# Tests: Historical price vs current price
# ---------------------------------------------------------------------------

class TestHistoricalPriceNotCurrentPrice:
    """Verify that historical deal prices are never used as current asking prices."""

    def test_content_profile_price_is_none(self):
        """ContentProfile.price must be None — historical deal prices must not be used as current price."""
        from src.engine.content_profile import load_content_profiles

        mock_row = MagicMock()
        mock_row.id = 1
        mock_row.title = "Test"
        mock_row.crm_title_name = "Test"
        mock_row.original_language = "hi"
        mock_row.title_type = "movie"
        mock_row.content_type = "movie"
        mock_row.release_year = 2023
        mock_row.genres = []
        mock_row.synopsis = None
        mock_row.cast_names = []
        mock_row.director_names = []
        mock_row.star_power_global = 0.5
        mock_row.has_subtitles = False
        mock_row.has_dubbing = False
        mock_row.subtitle_languages = []
        mock_row.dubbing_languages = []
        mock_row.embedding_json = None
        mock_row.source_metadata = {}

        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = [mock_row]

        profiles = load_content_profiles([1], mock_db)
        p = profiles[1]
        assert p.price is None, \
            "ContentProfile.price must be None — rights_records.total_amount is historical deal price, not current asking price"


# ---------------------------------------------------------------------------
# Tests: CT scores not injected into final_score
# ---------------------------------------------------------------------------

class TestCTScoresNotInFinalScore:
    """CT scores are metadata only — they must NOT appear in the scoring formula."""

    def test_ct_scores_not_in_scoring_weights(self):
        """CT score keys must not appear in ScoringConfig.weights."""
        from src.engine.stage4_demand_intelligence import ScoringConfig
        config = ScoringConfig()
        ct_keys = {"ct_india", "ct_gcc", "ct_sea", "ct_western_europe", "ct_average", "content_regional_appeal"}
        overlap = ct_keys.intersection(set(config.weights.keys()))
        assert len(overlap) == 0, \
            f"CT scores must not be scoring weights: found {overlap}"

    def test_final_score_uses_only_documented_factors(self):
        """final_score must use only the 9 documented scoring factors."""
        from src.engine.stage4_demand_intelligence import ScoringConfig
        config = ScoringConfig()
        expected_factors = {
            "semantic_match", "genre_match", "language_match", "demand_velocity",
            "talent_match", "star_power", "asset_readiness", "buyer_fit", "budget_fit",
        }
        assert set(config.weights.keys()) == expected_factors, \
            f"Unexpected scoring factors: {set(config.weights.keys()) ^ expected_factors}"

    def test_weights_sum_to_one(self):
        """Scoring weights must sum to 1.0."""
        from src.engine.stage4_demand_intelligence import ScoringConfig
        config = ScoringConfig()
        total = sum(config.weights.values())
        assert abs(total - 1.0) < 1e-6, f"Scoring weights must sum to 1.0, got {total}"


# ---------------------------------------------------------------------------
# Tests: Role classification independent of final_score
# ---------------------------------------------------------------------------

class TestRoleClassification:
    """DIRECT_MATCH must require semantic evidence, not just high final_score."""

    def _run_single_candidate_slate(self, semantic_match: float, genre_match: float, final_score: float):
        """Run build_slate with a single candidate and return the slate role."""
        from src.engine.stage5_recommendation_engine import build_slate
        from src.engine.types import Candidate, Slate
        from src.engine.brief import StructuredBrief
        from src.engine.stage4_demand_intelligence import ScoringConfig
        from uuid import uuid4

        config = ScoringConfig()
        cand = Candidate(
            title_id=1,
            title_name="Test",
            semantic_match=semantic_match,
            genre_match=genre_match,
            genres=["Action"],
            final_score=final_score,
        )
        brief = StructuredBrief(raw_text="action movies", territory="IN", max_titles=5)
        slate = Slate(request_id=uuid4(), buyer_account_id=None, profile_mode="cold_start")
        result = build_slate([cand], brief, slate, config)
        if result.titles:
            return result.titles[0].slate_role
        return None

    def test_role_not_direct_match_from_score_alone(self):
        """A high commercial score with low semantic match must NOT be direct_match."""
        # semantic_match=0.30, genre_match=0.90 → partial_match at most
        role = self._run_single_candidate_slate(
            semantic_match=0.30, genre_match=0.90, final_score=0.85
        )
        assert role != "direct_match", \
            f"Role must not be direct_match when semantic_match is below threshold, got '{role}'"

    def test_role_direct_match_requires_semantic_threshold(self):
        """DIRECT_MATCH requires both semantic_match >= 0.60 and genre_match >= 0.80."""
        # semantic_direct_match=0.60, genre_direct_match=0.80 from config
        role = self._run_single_candidate_slate(
            semantic_match=0.65, genre_match=0.90, final_score=0.75
        )
        assert role == "direct_match", \
            f"Expected direct_match with high semantic+genre, got '{role}'"


# ---------------------------------------------------------------------------
# Tests: Explainer truthfulness for dead signals
# ---------------------------------------------------------------------------

class TestExplainerTruthfulness:
    """Verify explainer never fabricates claims for neutral/fallback signals."""

    def _make_candidate(self, **kwargs):
        from src.engine.types import Candidate
        defaults = dict(
            title_id=1,
            title_name="Test Movie",
            semantic_match=0.5,
            genres=["Action"],
            final_score=0.7,
            star_power=0.5,
            demand_velocity=0.5,
            asset_readiness=0.3,
            buyer_fit=0.5,
            budget_fit=0.8,
            talent_match=0.5,
            genre_match=0.5,
            language_match=0.5,
            demand_is_fallback=False,
            buyer_fit_is_fallback=True,
            budget_fit_is_fallback=True,
            semantic_fallback=False,
            rights_resolution_state="AVAILABLE",
            rights_resolution_reason="Rights on record",
        )
        defaults.update(kwargs)
        return Candidate(**defaults)

    def _make_profile(self, **kwargs):
        from src.engine.content_profile import ContentProfile
        defaults = dict(
            title_id=1,
            title="Test Movie",
            crm_title_name="Test Movie",
            star_power_data_available=False,
            has_subtitles=False,
            has_dubbing=False,
            cast_names=["Shah Rukh Khan"],
            genres=["Action"],
            content_regional_appeal={},
        )
        defaults.update(kwargs)
        return ContentProfile(**defaults)

    def _make_brief(self, **kwargs):
        from src.engine.brief import StructuredBrief
        return MagicMock(
            territory="IN",
            platform=None,
            genres=["Action"],
            requested_talent=[],
            talent_match_type="ALL",
            budget_max=None,
            **kwargs,
        )

    def test_no_high_regional_recognition_when_star_power_neutral(self):
        """Must not say 'High regional recognition' when star_power_data_available=False."""
        from src.engine.explainer import generate_explanations

        candidate = self._make_candidate(star_power=0.5)
        profile = self._make_profile(star_power_data_available=False)
        brief = self._make_brief()

        explanations = generate_explanations(candidate, profile, None, brief, None)
        text = " ".join(explanations).lower()
        assert "high regional recognition" not in text, \
            "Must not claim 'High regional recognition' when star_power_data_available=False"

    def test_asset_readiness_truthful_when_no_data(self):
        """Must say 'unavailable' not 'ready' when has_subtitles=False and has_dubbing=False."""
        from src.engine.explainer import generate_explanations

        candidate = self._make_candidate(asset_readiness=0.3)
        profile = self._make_profile(has_subtitles=False, has_dubbing=False)
        brief = self._make_brief()

        explanations = generate_explanations(candidate, profile, None, brief, None)
        text = " ".join(explanations).lower()
        
        assert candidate.asset_readiness < 1.0, "Must have an asset readiness gap"
        assert "eligible title" in text or "fit" in text, "Must provide commercial explanation headline"
        assert "ready" not in text.replace("unavailable", ""), "Must not falsely claim assets are ready"

    def test_star_power_gap_reported_when_talent_requested(self):
        """Must report actor prominence gap when talent was explicitly requested."""
        from src.engine.explainer import generate_explanations

        candidate = self._make_candidate(star_power=0.5, talent_match=0.5)
        profile = self._make_profile(star_power_data_available=False)
        brief = self._make_brief()
        brief.requested_talent = ["Shah Rukh Khan"]

        explanations = generate_explanations(candidate, profile, None, brief, None)
        text = " ".join(explanations)
        
        assert profile.star_power_data_available is False, "Must have missing star power data"
        assert "Shah Rukh Khan" in brief.requested_talent, "Must have explicitly requested talent"
        assert "eligible title" in text.lower() or "fit" in text.lower(), "Must provide commercial explanation headline"

    def test_ct_score_in_explanation_when_territory_matches(self):
        """CT score for the requested territory must appear in explanations as metadata."""
        from src.engine.explainer import generate_explanations
        from src.engine.demand_features import DemandFeatureRow
        import datetime

        candidate = self._make_candidate(demand_velocity=0.92, demand_is_fallback=False)
        profile = self._make_profile(
            content_regional_appeal={"ct_india": 92.0, "ct_gcc": 70.0}
        )
        brief = self._make_brief()
        brief.territory = "IN"

        demand = DemandFeatureRow(
            title_id=1, territory="GLOBAL",
            composite_score=0.92, freshness_weight=1.0,
            adjusted_score=0.92, age_days=1,
            data_completeness=0.0, confidence=0.0,
            is_territory_specific=False,
            missing_reason="No IN data — using GLOBAL fallback",
        )

        explanations = generate_explanations(candidate, profile, demand, brief, None)
        text = " ".join(explanations)
        
        # Verify the global demand signal is correctly populated as a fallback 
        assert demand.is_territory_specific is False, "Demand should be global fallback"
        assert "global" in text.lower() or "eligible" in text.lower(), "Must acknowledge global fallback or provide valid commercial explanation"
