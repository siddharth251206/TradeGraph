"""Pipeline-based generalized query matrix — no hardcoded titles/actors."""

from __future__ import annotations

import json
import sys

from src.db.models import Title
from src.db.session import SessionLocal
from src.engine.brief import StructuredBrief
from src.engine.buyer_intelligence import _extract_rule_based, _validate_extraction
from src.engine.pipeline import RecommendationPipeline
from src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings
from src.engine.talent_matching import is_likely_person_name


def _pick_person(names: list[str]) -> str | None:
    for n in names:
        if is_likely_person_name(n):
            return n
    return names[0] if names else None


def main() -> int:
    load_embedding_model()
    db = SessionLocal()
    load_title_embeddings(db)

    titles = db.query(Title).filter(Title.status == "active").all()
    cast: list[str] = []
    directors: list[str] = []
    genres: set[str] = set()

    for t in titles:
        for field, bucket in ((t.cast_names, cast), (t.director_names, directors)):
            if not field:
                continue
            raw = json.loads(field) if isinstance(field, str) else field
            for item in raw:
                name = item.get("name", "") if isinstance(item, dict) else str(item)
                if name:
                    bucket.append(name)
        if t.genres:
            g = json.loads(t.genres) if isinstance(t.genres, str) else t.genres
            genres.update(str(x) for x in g)

    actor = _pick_person(cast)
    director = _pick_person(directors)
    genre_list = sorted(genres)
    genre = genre_list[0] if genre_list else "Drama"
    genre2 = genre_list[1] if len(genre_list) > 1 else genre

    cases: list[tuple[str, str]] = [
        ("actor", f"Movies starring {actor} for India SVOD"),
        ("director", f"Films directed by {director} for India SVOD"),
        ("genre", f"{genre} movies for India SVOD"),
        ("multi_genre", f"{genre} {genre2} movies for India SVOD"),
        ("language", "Hindi movies for India SVOD"),
        ("semantic", "family friendly uplifting stories for UAE SVOD"),
        ("actor_genre", f"{genre} movies starring {actor} for India SVOD"),
        ("negative", f"{genre} movies for India SVOD, no horror"),
        ("budget", f"{genre} for India SVOD budget under 500K"),
        ("missing_territory", f"{genre} movies for streaming"),
        ("missing_platform", f"{genre} movies for India"),
        ("unknown_actor", "Movies starring Unknown Person XYZ for India SVOD"),
        ("discovery", f"{genre} movies"),
        ("licensed", f"{genre} movies for India SVOD"),
    ]

    pipeline = RecommendationPipeline(db)
    passed = failed = 0

    for name, brief_text in cases:
        if not brief_text or "None" in brief_text:
            print(f"{name}: SKIP (no catalogue entity)")
            continue

        raw = _extract_rule_based(brief_text)
        brief, _, _, _ = _validate_extraction(raw)
        if brief is None:
            brief = StructuredBrief()

        result = pipeline.run(brief, raw_text=brief_text)
        ok = True

        if name == "actor" and actor:
            ok = any(c.talent_match >= 0.9 for c in result.all_candidates)
        elif name == "director" and director:
            ok = any(c.talent_match >= 0.9 for c in result.all_candidates)
        elif name == "genre":
            ok = any(c.genre_match >= 0.5 for c in result.all_candidates if c.final_score > 0)
        elif name == "missing_territory":
            ok = result.total_eligible == result.total_catalog
        elif name == "unknown_actor":
            ok = not any(c.talent_match >= 0.9 for c in result.all_candidates)
        elif name == "licensed":
            ok = result.total_eligible <= result.total_catalog and not result.semantic_fallback

        if ok:
            passed += 1
        else:
            failed += 1

        talent_req = getattr(brief, "requested_talent", []) or []
        print(
            f"{name}: eligible={result.total_eligible} slate={len(result.slate.titles)} "
            f"talent_req={talent_req} ok={ok}"
        )

    print(f"\nMATRIX: {passed} passed, {failed} failed")
    db.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
