"""
Generalized intent propagation tests — dynamic catalogue entities only.
"""

import json
import pytest

from src.engine.brief import StructuredBrief, RightsType
from src.engine.buyer_intelligence import _extract_rule_based, BuyerIntelligenceExtractor
from src.engine.content_profile import build_brief_text
from src.engine.pipeline import RecommendationPipeline
from src.engine.talent_matching import (
    extract_person_names_from_text,
    match_requested_talent,
    normalize_person_name,
)
from src.engine.stage4_demand_intelligence import ScoringConfig, score_talent_match
from src.db.session import SessionLocal
from src.db.models import Title


@pytest.fixture
def db_session():
    db = SessionLocal()
    yield db
    db.close()


@pytest.fixture
def catalogue_talent(db_session):
    """Collect all cast/director names from active titles."""
    titles = db_session.query(Title).filter(Title.status == "active").all()
    cast, directors = [], []
    for t in titles:
        for field, bucket in ((t.cast_names, cast), (t.director_names, directors)):
            if not field:
                continue
            raw = json.loads(field) if isinstance(field, str) else field
            for item in raw:
                name = item.get("name", "") if isinstance(item, dict) else str(item)
                if name:
                    bucket.append(name)
    return {"cast": cast, "directors": directors, "titles": titles}


def _pick_person(names: list[str]) -> str | None:
    from src.engine.talent_matching import is_likely_person_name
    for n in names:
        if is_likely_person_name(n):
            return n
    return names[0] if names else None


class TestTalentMatchingUnit:
    def test_normalize_handles_punctuation_and_case(self):
        assert normalize_person_name("S. S. Rajamouli") == normalize_person_name("ss rajamouli")
        assert normalize_person_name("sHah rUkh khan") == normalize_person_name("Shah Rukh Khan")

    def test_no_substring_false_positive(self):
        score, matched = match_requested_talent(
            ["Khan"], ["Shah Rukh Khan"], []
        )
        assert score == 0.0
        assert matched == []

    def test_exact_match_returns_one(self):
        score, matched = match_requested_talent(
            ["Shah Rukh Khan"], ["Shah Rukh Khan", "Other Actor"], []
        )
        assert score == 1.0
        assert "Shah Rukh Khan" in matched

    def test_neutral_when_no_talent_requested(self):
        score, _ = score_talent_match([], ["Any Actor"], [])
        assert score == 0.5

    def test_action_query_no_talent_signal(self):
        raw = _extract_rule_based("action movies for UAE SVOD")
        assert not raw.get("requested_talent")


class TestIntentPropagationPipeline:
    def test_actor_query_reaches_scoring(self, db_session, catalogue_talent):
        actor = _pick_person(catalogue_talent["cast"])
        if not actor:
            pytest.skip("No cast names in catalogue")

        brief = StructuredBrief(
            territory="IN",
            platform=RightsType.SVOD,
            requested_talent=[actor],
            positive_preferences=[actor],
        )
        pipeline = RecommendationPipeline(db_session)
        result = pipeline.run(brief, raw_text=f"Movies starring {actor} for India SVOD")

        brief_text = build_brief_text(brief, f"Movies starring {actor} for India SVOD")
        assert normalize_person_name(actor) in normalize_person_name(brief_text)
        matching = [
            c for c in result.all_candidates
            if c.talent_match >= 0.9
        ]
        assert matching, f"No title received talent_match=1.0 for requested {actor!r}"

    def test_director_query_reaches_scoring(self, db_session, catalogue_talent):
        director = _pick_person(catalogue_talent["directors"])
        if not director:
            pytest.skip("No director names in catalogue")

        brief = StructuredBrief(
            territory="IN",
            platform=RightsType.SVOD,
            requested_talent=[director],
        )
        pipeline = RecommendationPipeline(db_session)
        result = pipeline.run(brief, raw_text=f"Films directed by {director}")

        scored = [c for c in result.all_candidates if c.talent_match >= 0.9]
        assert scored, f"Director {director!r} did not produce talent_match=1.0 on any title"

    def test_genre_query_no_talent_boost(self, db_session, catalogue_talent):
        brief = StructuredBrief(territory="IN", platform=RightsType.SVOD, genres=["Action"])
        pipeline = RecommendationPipeline(db_session)
        result = pipeline.run(brief, raw_text="action movies for India SVOD")

        talent_scores = {c.talent_match for c in result.all_candidates}
        assert talent_scores == {0.5}, "Genre-only query must not produce non-neutral talent scores"

    def test_language_reaches_scoring(self, db_session):
        brief = StructuredBrief(territory="IN", platform=RightsType.SVOD, language="Hindi")
        pipeline = RecommendationPipeline(db_session)
        result = pipeline.run(brief, raw_text="Hindi movies for India SVOD")

        lang_scores = {c.language_match for c in result.all_candidates if c.final_score > 0}
        assert any(s > 0.5 for s in lang_scores) or not lang_scores

    def test_discovery_mode_no_territory(self, db_session):
        brief = StructuredBrief(requested_talent=[])
        extractor = BuyerIntelligenceExtractor()
        extracted = extractor.extract("family movies for streaming")
        if extracted.structured_brief:
            brief = extracted.structured_brief

        pipeline = RecommendationPipeline(db_session)
        result = pipeline.run(brief, raw_text="family movies for streaming")
        assert result.total_eligible == result.total_catalog

    def test_rights_excluded_never_scored(self, db_session):
        """Titles excluded by rights must not appear in all_candidates."""
        brief = StructuredBrief(territory="US", platform=RightsType.SVOD, genres=["Action"])
        pipeline = RecommendationPipeline(db_session)
        result = pipeline.run(brief)

        excluded_ids = {e["title_id"] for e in result.rights_exclusions}
        candidate_ids = {c.title_id for c in result.all_candidates}
        assert excluded_ids.isdisjoint(candidate_ids) or result.total_eligible == 0

    def test_extraction_populates_requested_talent(self, catalogue_talent):
        actor = _pick_person(catalogue_talent["cast"])
        if not actor:
            pytest.skip("No cast in catalogue")

        names, match_type = extract_person_names_from_text(f"Movies starring {actor} for India SVOD")
        assert any(normalize_person_name(n) == normalize_person_name(actor) for n in names)

    def test_negative_preference_hard_constraint(self, db_session):
        """Negative preferences must deterministically exclude titles whose
        genres match, regardless of embedding availability.  No title with a
        matching genre may appear in all_candidates OR in the final slate."""
        brief = StructuredBrief(
            territory="IN",
            platform=RightsType.SVOD,
            negative_preferences=["horror"],
        )
        pipeline = RecommendationPipeline(db_session)
        result = pipeline.run(brief, raw_text="movies for India, no horror")

        # Load content profiles so we can inspect genres of any surviving candidate.
        from src.engine.content_profile import load_content_profiles
        candidate_ids = [c.title_id for c in result.all_candidates]
        profiles = load_content_profiles(candidate_ids, db_session)

        for c in result.all_candidates:
            p = profiles.get(c.title_id)
            if p and p.genres:
                genres_lower = {g.lower() for g in p.genres}
                assert "horror" not in genres_lower, (
                    f"Title {c.title_id} ({c.title_name}) has genre 'horror' "
                    f"but survived negative_preferences hard-gate"
                )

        # Also verify the slate itself
        for c in result.slate.titles:
            p = profiles.get(c.title_id)
            if p and p.genres:
                genres_lower = {g.lower() for g in p.genres}
                assert "horror" not in genres_lower, (
                    f"Slate title {c.title_id} ({c.title_name}) has genre 'horror' "
                    f"but was recommended despite negative_preferences"
                )

    def test_negative_preference_multi_genre_exclusion(self, db_session):
        """Multiple negative preferences each independently exclude titles.
        This is a regression test for the genre-based hard-gate in pipeline.py."""
        brief = StructuredBrief(
            territory="IN",
            platform=RightsType.SVOD,
            negative_preferences=["Horror", "Documentary"],
        )
        pipeline = RecommendationPipeline(db_session)
        result = pipeline.run(brief, raw_text="movies for India, no horror or documentary")

        from src.engine.content_profile import load_content_profiles
        candidate_ids = [c.title_id for c in result.all_candidates]
        profiles = load_content_profiles(candidate_ids, db_session)

        excluded_genres = {"horror", "documentary"}
        for c in result.all_candidates:
            p = profiles.get(c.title_id)
            if p and p.genres:
                genres_lower = {g.lower() for g in p.genres}
                overlap = genres_lower & excluded_genres
                assert not overlap, (
                    f"Title {c.title_id} ({c.title_name}) has excluded genre(s) "
                    f"{overlap} but survived negative_preferences hard-gate"
                )

    def test_deterministic_ranking(self, db_session):
        brief = StructuredBrief(territory="IN", platform=RightsType.SVOD, genres=["Drama"])
        pipeline = RecommendationPipeline(db_session)
        r1 = pipeline.run(brief)
        r2 = pipeline.run(brief)
        assert [c.title_id for c in r1.slate.titles] == [c.title_id for c in r2.slate.titles]


class TestScoringWeightsIntegrity:
    def test_weights_sum_to_one(self):
        cfg = ScoringConfig()
        total = sum(cfg.weights.values())
        assert abs(total - 1.0) < 1e-6, f"Weights sum to {total}, expected 1.0"

    def test_talent_weight_configured(self):
        cfg = ScoringConfig()
        assert "talent_match" in cfg.weights
        assert cfg.weights["talent_match"] > 0
