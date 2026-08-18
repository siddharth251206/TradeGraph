"""
Normalized person-name matching for cast/director intent.

Uses exact equality on normalized names — no substring matching.
"""

from __future__ import annotations

import re
import unicodedata

# Genre / platform tokens that must not be treated as person names
_NON_PERSON_TOKENS = frozenset({
    "action", "thriller", "thrillers", "comedy", "comedies", "drama", "dramas",
    "romance", "romances", "romantic", "horror", "fantasy", "war", "historical",
    "patriotic", "psychological", "sci", "fiction", "kids", "children", "biopic",
    "biopics", "documentary", "documentaries", "crime", "mystery", "mysteries",
    "spy", "suspense", "animation", "violent", "violence", "excessive",
    "streaming", "movies", "movie", "films", "film", "titles", "title", "content",
    "svod", "avod", "linear", "theatrical", "exclusive", "non", "indian",
    "hindi", "english", "arabic", "tamil", "telugu", "marathi", "urdu", "korean",
    "japanese", "french", "spanish", "bollywood",
    "i", "want", "show", "give", "me", "looking", "for", "find",
    "major", "popular", "famous", "famous", "top", "recent", "latest", "old",
    "classic", "new", "good", "best", "great", "big",
    "less", "more", "like", "but", "and", "or", "with", "without",
})


def normalize_person_name(name: str) -> str:
    """Normalize a person name for exact comparison."""
    if not name:
        return ""
    name = unicodedata.normalize("NFKD", name).encode("ASCII", "ignore").decode("utf-8")
    # Completely strip all non-alphanumeric characters (spaces, punctuation)
    name = re.sub(r"[^\w]", "", name)
    return name.lower()


def is_likely_person_name(name: str) -> bool:
    """Heuristic: reject genre/platform tokens; accept multi-token or long single names."""
    if not name or len(name) < 4:
        return False
    # Use simple word split for heuristics before we crush the spaces
    words = re.sub(r"[^\w\s]", " ", name).split()
    words_lower = [w.lower() for w in words]
    if all(w in _NON_PERSON_TOKENS for w in words_lower):
        return False
    if len(words) >= 2:
        return True
    return len(name.strip()) >= 5 and name.lower().strip() not in _NON_PERSON_TOKENS


def build_talent_index(cast_names: list[str], director_names: list[str]) -> dict[str, str]:
    """Map normalized name → display name for a title's talent roster."""
    index: dict[str, str] = {}
    for raw in cast_names + director_names:
        if not raw:
            continue
        norm = normalize_person_name(str(raw))
        if norm:
            index[norm] = str(raw)
    return index


def match_requested_talent(
    requested: list[str],
    cast_names: list[str],
    director_names: list[str],
    match_type: str = "ALL",
) -> tuple[float, list[str]]:
    """
    Score talent match and return matched display names.

    Returns:
        (score, matched_names)
        - No talent requested → (0.5, []) neutral
        - Match found       → (1.0, [...])
        - Requested, no match → (0.0, [])
    """
    talent_requests = [r.strip() for r in requested if r and str(r).strip()]
    if not talent_requests:
        return 0.5, []

    roster = build_talent_index(cast_names, director_names)
    matched: list[str] = []
    for req in talent_requests:
        norm_req = normalize_person_name(req)
        if norm_req in roster:
            display = roster[norm_req]
            if display not in matched:
                matched.append(display)

    if not matched:
        return 0.0, []
        
    if match_type == "ANY":
        return 1.0, matched
        
    score = len(matched) / len(talent_requests)
    return float(score), matched


# Temporal / quantifier prefixes that should be stripped before name extraction.
# These appear in queries like "Last 10 years of Shah Rukh Khan movies" or
# "Give me 5 films of Amitabh Bachchan" — the numeric/temporal phrase is not the name.
_TEMPORAL_PREFIX_RE = re.compile(
    r"^(?:"
    r"last\s+\d+\s+years?\s+of\s+|"
    r"recent\s+\d+\s+years?\s+of\s+|"
    r"past\s+\d+\s+years?\s+of\s+|"
    r"years?\s+of\s+|"           # handles leftover 'years of' after digit stripping
    r"(?:first|top|latest|newest|oldest)\s+\d+\s+|"
    r"either\s+|only\s+|just\s+|both\s+|all\s+|the\s+"
    r")",
    re.IGNORECASE,
)


def extract_person_names_from_text(text: str) -> tuple[list[str], str]:
    """
    Extract likely person names from free-text buyer queries.

    Returns (names, match_type) where match_type is 'ANY' or 'ALL'.

    Handles:
    - "Shah Rukh Khan movies" → ['Shah Rukh Khan']
    - "Last 10 years of Shah Rukh Khan movies" → ['Shah Rukh Khan']
    - "Starring both SRK and Salman Khan" → ['Srk', 'Salman Khan'] (normalized)
    - "Either Shah Rukh Khan or Salman Khan" → ['Shah Rukh Khan', 'Salman Khan'], match_type=ANY
    """
    patterns = [
        # Explicit talent introduction verbs: "starring", "featuring", "with", "directed by"
        re.compile(
            r"(?:starring|featuring|with|movies?\s+of|films?\s+of|directed\s+by|by)\s+"
            r"([A-Za-z][A-Za-z.\s&,]{2,80}?)(?=\s+(?:for\b|in\b|on\b|under\b|budget\b|,|\.)|$)",
            re.IGNORECASE,
        ),
        # "[something] movies/films/titles" pattern — captures who is requested
        re.compile(
            r"(?:give\s+me\s+(?:all\s+)?|looking\s+for\s+)?"
            r"([A-Za-z][A-Za-z.\s&,]{2,80}?)\s+(?:movies?|films?|titles?)\b",
            re.IGNORECASE,
        ),
        # Explicit role prefixes: "actor X", "director Y"
        re.compile(
            r"\b(?:actor|director|talent)\s+([A-Za-z][A-Za-z.\s&,]{2,80}?)(?=\s+(?:for\b|in\b|,|\.)|$)",
            re.IGNORECASE,
        ),
    ]

    found: list[str] = []
    for pat in patterns:
        for m in pat.finditer(text):
            raw = m.group(1).strip(" .,")
            # Strip leading temporal/quantifier prefixes (e.g. "Last 10 years of", "Either")
            raw = _TEMPORAL_PREFIX_RE.sub("", raw).strip()
            if not raw:
                continue
            # Split multiple entities joined by conjunctions or commas
            parts = re.split(
                r"\s*,\s*and\s+|\s+and\s+|\s+or\s+|\s*&\s*|\s*,\s*",
                raw,
                flags=re.IGNORECASE,
            )
            for part in parts:
                part = part.strip(" .,")
                if not part:
                    continue
                # Strip any remaining leading connectors ("either", "both")
                part = _TEMPORAL_PREFIX_RE.sub("", part).strip()
                if not part:
                    continue
                # Strip trailing non-person tokens (genre adjectives, language words, etc.)
                # e.g. "Shah Rukh Khan Romantic" → "Shah Rukh Khan"
                words = part.split()
                while words and words[-1].lower() in _NON_PERSON_TOKENS:
                    words.pop()
                if not words:
                    continue
                part = " ".join(words)
                cleaned = " ".join(w.capitalize() for w in part.split())
                if is_likely_person_name(cleaned) and cleaned not in found:
                    found.append(cleaned)

    match_type = "ANY" if re.search(r"\beither\b|\bor\b", text, re.IGNORECASE) else "ALL"
    return found[:5], match_type
