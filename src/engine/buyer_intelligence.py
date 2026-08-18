"""
Stage 1 — Buyer Intelligence: Transcript → Validated StructuredBrief.

This module is the gateway of the entire recommendation pipeline.

FLOW:
  Raw Transcript Text
      → Extraction     (LLM if key available, else rule-based)
      → Validation     (Pydantic StructuredBrief — deterministic)
      → BriefExtractionResult (validated brief + provenance + unresolved)

GUARANTEES:
  1. Raw LLM output NEVER enters the recommendation pipeline directly.
  2. Every field is either validated, marked unresolved, or absent.
  3. Current buyer intent ALWAYS overrides historical profile suggestions.
  4. If extraction fails entirely, we raise — do not silently return a bad brief.
  5. Extraction mode (LLM vs rule-based) is recorded for audit.

EXTRACTION MODES:
  - LLM mode: Uses Gemini (requires GEMINI_API_KEY in environment).
  - Rule-based mode: Uses regex + keyword patterns. Always available offline.
    Sufficient for structured-form input; degrades for freeform conversation.

Stage 1 does NOT modify any downstream stage (2–6).
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4

import structlog

from src.engine.brief import (
    BriefFieldSource,
    BriefProvenance,
    ExclusivityType,
    RightsType,
    StructuredBrief,
)

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Extraction result
# ---------------------------------------------------------------------------

class ExtractionMode(str, Enum):
    LLM = "llm"
    RULE_BASED = "rule_based"
    MANUAL = "manual"      # Seller filled in directly (no extraction needed)


@dataclass
class UnresolvedRequirement:
    """A requirement that was detected but could not be confidently extracted."""
    field: str
    raw_text: str
    reason: str   # Why it couldn't be resolved
    suggested_values: list[str] = field(default_factory=list)


@dataclass
class BriefExtractionResult:
    """
    Output of Stage 1 (Buyer Intelligence).

    Contains the validated StructuredBrief PLUS audit metadata about the extraction.
    Only the structured_brief field is passed to Stages 2-6.
    """
    extraction_id: UUID
    conversation_id: Optional[str]
    buyer_account_id: Optional[int]

    # The validated brief — the only thing Stages 2-6 see
    structured_brief: Optional[StructuredBrief]

    # Audit & explainability
    extraction_mode: ExtractionMode
    extraction_model: Optional[str]       # e.g. "gemini-1.5-flash"
    raw_transcript: str
    raw_llm_output: Optional[str]         # Stored for audit, never re-used
    extracted_at: datetime
    extraction_latency_ms: int

    # Confidence
    overall_confidence: float             # 0.0 – 1.0
    field_confidence: dict[str, float]    # Per-field confidence scores

    # Unresolved / ambiguous
    unresolved_requirements: list[UnresolvedRequirement] = field(default_factory=list)
    optional_fields_missing: list[str] = field(default_factory=list)
    validation_errors: list[str] = field(default_factory=list)

    # Pivot detection: True if current brief conflicts significantly with buyer history
    is_pivot_brief: bool = False
    pivot_reason: Optional[str] = None

    @property
    def is_valid(self) -> bool:
        return self.structured_brief is not None and len(self.validation_errors) == 0


# ---------------------------------------------------------------------------
# Rule-based extractor (always available, no API key required)
# ---------------------------------------------------------------------------

# Territory patterns: ISO codes and common names
_TERRITORY_PATTERNS = {
    r"\bUAE\b|\bUnited Arab Emirates\b": "AE",
    r"\bSaudi Arabia\b|\bKSA\b|\bSA\b\b": "SA",
    r"\bIndia\b|\bIN\b": "IN",
    r"\bUSA?\b|\bUnited States\b|\bAmerica\b": "US",
    r"\bUK\b|\bUnited Kingdom\b|\bGreat Britain\b|\bGB\b": "GB",
    r"\bEgypt\b|\bEG\b": "EG",
    r"\bQatar\b|\bQA\b": "QA",
    r"\bKuwait\b|\bKW\b": "KW",
    r"\bBahrain\b|\bBH\b": "BH",
    r"\bNigeria\b|\bNG\b": "NG",
    r"\bKenya\b|\bKE\b": "KE",
    r"\bSingapore\b|\bSG\b": "SG",
    r"\bMalaysia\b|\bMY\b": "MY",
    r"\bPakistan\b|\bPK\b": "PK",
    r"\bBangladesh\b|\bBD\b": "BD",
}

_PLATFORM_PATTERNS = {
    r"\bSVOD\b|\bstreaming\b|\bsubscription\b|\bNetflix.style\b": "SVOD",
    r"\bAVOD\b|\bfree.to.air.digital\b|\bad.supported\b": "AVOD",
    r"\blinear\b|\bbroadcast\b|\btelevision\b|\bTV\b": "LINEAR",
    r"\bPay.?TV\b|\bpay channel\b|\bpremium channel\b": "PAY_TV",
    r"\bFAST\b|\bfree.ad.supported\b": "FAST",
}

_GENRE_PATTERNS = [
    (r"\baction\b", "Action"),
    (r"\bthriller[s]?\b", "Thriller"),
    (r"\bcomedy|comedies\b", "Comedy"),
    (r"\bdrama[s]?\b", "Drama"),
    (r"\bromantic\b|\bromance[s]?\b", "Romance"),
    (r"\bhorror\b", "Horror"),
    (r"\bsci.fi\b|\bscience.fiction\b", "Sci-Fi"),
    (r"\bfantasy\b", "Fantasy"),
    (r"\bwar\b", "War"),
    (r"\bhistorical\b", "Historical"),
    (r"\bpatriotic\b", "Patriotic"),
    (r"\bfamily\b", "Family"),
    (r"\bkids\b|\bchildren\b", "Kids"),
    (r"\bdocumentary|documentaries\b", "Documentary"),
    (r"\bcrime\b", "Crime"),
    (r"\bmystery|mysteries\b", "Mystery"),
    (r"\banimation\b", "Animation"),
    (r"\bbiopic[s]?\b", "Biopic"),
    (r"\bpsychological\b", "Psychological"),
    (r"\bspy\b", "Spy"),
    (r"\bsuspense\b", "Thriller"),
]

_LANGUAGE_PATTERNS = {
    r"\bHindi\b": "Hindi",
    r"\bArabic\b|\bArabi\b": "Arabic",
    r"\bEnglish\b": "English",
    r"\bTamil\b": "Tamil",
    r"\bTelugu\b": "Telugu",
    r"\bMarathi\b": "Marathi",
    r"\bUrdu\b": "Urdu",
    r"\bKorean\b": "Korean",
    r"\bJapanese\b": "Japanese",
    r"\bFrench\b": "French",
    r"\bSpanish\b": "Spanish",
}

_EXCLUSIVITY_PATTERNS = {
    r"\bnon.?exclusive\b|\bshared\b|\bnot exclusive\b": "Non-Exclusive",  # Check Non-Exclusive FIRST
    r"\bexclusive\b|\bexclusively\b": "Exclusive",
}

# Budget: look for numbers followed by K/M or currency references
_BUDGET_PATTERN = re.compile(
    r"(?:budget|under|up to|max|within|spend|around)\s*[:\s]*"
    r"(?:USD?|AED|INR|GBP)?\s*\$?\s*"
    r"(\d[\d,]*(?:\.\d+)?)\s*([KkMm]?)(?:[bB])?(?=[^0-9]|$)",
    re.IGNORECASE
)

_NEGATIVE_PATTERNS = re.compile(
    r"(?:don'?t|do not|not|no|without|avoid|exclude|specifically\s+(?:no|not))\s+"
    r"(want\s+|looking\s+for\s+)?([^.,!?;]+)",
    re.IGNORECASE
)


def _extract_rule_based(transcript: str) -> dict:
    """
    Extract fields from transcript using regex/keyword patterns.

    Returns a dict with extracted values and per-field confidence scores.
    Lower confidence than LLM for ambiguous natural language.
    """
    text = transcript.strip()
    text_lower = text.lower()
    results: dict = {"_confidence": {}}

    # Territory
    for pattern, code in _TERRITORY_PATTERNS.items():
        if re.search(pattern, text, re.IGNORECASE):
            results["territory"] = code
            results["_confidence"]["territory"] = 0.85
            results["_provenance"] = results.get("_provenance", {})
            results["_provenance"]["territory"] = BriefFieldSource.EXPLICIT
            break

    # Platform
    for pattern, platform in _PLATFORM_PATTERNS.items():
        if re.search(pattern, text, re.IGNORECASE):
            results["platform"] = platform
            results["_confidence"]["platform"] = 0.80
            results.setdefault("_provenance", {})["platform"] = BriefFieldSource.EXPLICIT
            break

    # Genres
    found_genres = []
    for pattern, label in _GENRE_PATTERNS:
        m = re.search(pattern, text_lower)
        if m:
            found_genres.append(label)
    if found_genres:
        results["genres"] = list(dict.fromkeys(found_genres))  # deduplicate, preserve order
        results["_confidence"]["genres"] = 0.80
        results.setdefault("_provenance", {})["genres"] = BriefFieldSource.EXPLICIT

    # Language
    for pattern, lang in _LANGUAGE_PATTERNS.items():
        if re.search(pattern, text, re.IGNORECASE):
            results["language"] = lang
            results["_confidence"]["language"] = 0.85
            results.setdefault("_provenance", {})["language"] = BriefFieldSource.EXPLICIT
            break

    # Exclusivity
    for pattern, excl in _EXCLUSIVITY_PATTERNS.items():
        if re.search(pattern, text, re.IGNORECASE):
            results["exclusivity"] = excl
            results["_confidence"]["exclusivity"] = 0.80
            results.setdefault("_provenance", {})["exclusivity"] = BriefFieldSource.EXPLICIT
            break

    # Budget
    budget_match = _BUDGET_PATTERN.search(text)
    if budget_match:
        raw_num = budget_match.group(1).replace(",", "")
        multiplier = budget_match.group(2).upper()
        try:
            amount = float(raw_num)
            if multiplier == "K":
                amount *= 1_000
            elif multiplier == "M":
                amount *= 1_000_000
            results["budget_max"] = amount
            results["budget_currency"] = "USD"
            results["_confidence"]["budget_max"] = 0.75
            results.setdefault("_provenance", {})["budget_max"] = BriefFieldSource.EXPLICIT
        except ValueError:
            pass

    # Negative preferences
    negative_matches = _NEGATIVE_PATTERNS.findall(text)
    if negative_matches:
        negatives = [m[1].strip() for m in negative_matches if len(m[1].strip()) > 3]
        if negatives:
            results["negative_preferences"] = negatives[:5]  # cap at 5
            results.setdefault("_provenance", {})["negative_preferences"] = BriefFieldSource.EXPLICIT

    # Person / talent intent — stored in requested_talent for structured matching
    # and merged into positive_preferences for semantic enrichment.
    from src.engine.talent_matching import extract_person_names_from_text

    detected_persons, match_type = extract_person_names_from_text(text)
    if detected_persons:
        results["requested_talent"] = detected_persons
        results["talent_match_type"] = match_type
        existing = results.get("positive_preferences", [])
        merged = list(dict.fromkeys(existing + detected_persons))
        results["positive_preferences"] = merged[:5]
        results.setdefault("_provenance", {})["requested_talent"] = BriefFieldSource.EXPLICIT
        results.setdefault("_provenance", {})["talent_match_type"] = BriefFieldSource.EXPLICIT
        results.setdefault("_provenance", {})["positive_preferences"] = BriefFieldSource.EXPLICIT
        logger.info(
            "Buyer Intelligence: person intent detected",
            detected=detected_persons,
        )

    # Audience description — anything with "audience", "viewers", "demographic"
    audience_match = re.search(
        r"(?:for|targeting|aimed at|audience[:\s]+)([^.,!?;]{10,80})",
        text, re.IGNORECASE
    )
    if audience_match:
        results["audience_description"] = audience_match.group(1).strip()
        results.setdefault("_provenance", {})["audience_description"] = BriefFieldSource.EXPLICIT

    # Content preferences — collect meaningful phrases.
    # IMPORTANT: content_preferences must NEVER be None — it feeds semantic search.
    # If structured signals exist, use them. If not, use the raw transcript.
    content_prefs_parts = []
    if found_genres:
        content_prefs_parts.append(" ".join(found_genres).lower())
    if results.get("language"):
        content_prefs_parts.append(results["language"].lower())
    # Always capture the full raw text for semantic context (rule-based cannot parse all nuance)
    if text.strip():
        content_prefs_parts.append(text.strip())
    # Deduplicate and join
    results["content_preferences"] = " | ".join(dict.fromkeys(content_prefs_parts)) if content_prefs_parts else text.strip()
    results.setdefault("_provenance", {})["content_preferences"] = BriefFieldSource.INFERRED

    return results


# ---------------------------------------------------------------------------
# LLM-based extractor (Gemini)
# ---------------------------------------------------------------------------

_EXTRACTION_PROMPT = """You are a Buyer Intelligence system for a B2B content licensing company.

Extract structured information from the sales conversation transcript below.

Return ONLY a valid JSON object with these keys (omit any key that is not mentioned or inferable):

{{
  "territory": "ISO 3166-1 alpha-2 country code (e.g. AE, IN, GB, US). Note: for exclusions like 'India but not UAE', extract 'IN' here and map the exclusion to negative_preferences",
  "platform": "One of: SVOD, AVOD, LINEAR, PAY_TV, THEATRICAL, FAST, ALL",
  "genres": ["list", "of", "explicit", "genres"],
  "language": "Primary language (e.g. Hindi, Arabic, English)",
  "budget_max": 500000.0,
  "budget_currency": "USD",
  "rights_start": "YYYY-MM-DD or null",
  "rights_end": "YYYY-MM-DD or null",
  "exclusivity": "Exclusive or Non-Exclusive or null",
  "content_preferences": "Free text describing what the buyer wants (crucial for semantic search). Map counterfactuals (e.g., 'feels patriotic without being patriotic') and similarity intent (e.g., 'similar to Pathaan') here to avoid hard taxonomy filtering.",
  "positive_preferences": ["specific", "actors", "directors", "themes", "requested"],
  "requested_talent": ["actors", "directors", "explicitly", "requested"],
  "talent_match_type": "ALL or ANY (if multiple actors are requested, is it an AND requirement or an OR requirement? default to ALL)",
  "negative_preferences": ["things", "buyer", "does", "not", "want", "or exclusions like 'not licensed in UAE'"],
  "audience_description": "Target audience description",
  "buyer_name": "Buyer company or person name",
  "title_requirements": "Specific title constraints like 'only A-certified'. Note: temporal constraints go into release_year_min/max.",
  "release_year_min": "Integer (e.g. 2018) if requested 'after 2018' or 'last 10 years'. Calculate from current year 2026. Or null",
  "release_year_max": "Integer (e.g. 2022) if requested 'before 2022'. Or null",
  "max_titles": 10,
  "provenance": {{
    "territory": "explicit|inferred|unknown",
    "platform": "explicit|inferred|unknown",
    "genres": "explicit|inferred|unknown",
    "budget_max": "explicit|inferred|unknown",
    "language": "explicit|inferred|unknown",
    "content_preferences": "explicit|inferred|unknown",
    "positive_preferences": "explicit|inferred|unknown",
    "negative_preferences": "explicit|inferred|unknown",
    "audience_description": "explicit|inferred|unknown",
    "exclusivity": "explicit|inferred|unknown",
    "buyer_name": "explicit|inferred|unknown",
    "release_year_min": "explicit|inferred|unknown",
    "release_year_max": "explicit|inferred|unknown"
  }},
  "unresolved": [
    {{"field": "field_name", "raw_text": "what was said", "reason": "Why the user's intent for this field is contradictory, confusing, or ambiguous. DO NOT list fields here just because they were omitted. Omitted optional fields (like territory, platform, budget, language, genres, etc.) are NOT unresolved."}}
  ],
  "optional_fields_missing": ["territory", "platform", "language", "budget", "genres", "release_year_min", "release_year_max", "exclusivity"], // List only the fields from this subset that were completely absent from the query.
  "confidence": 0.0
}}

RULES:
- territory MUST be a valid ISO alpha-2 code, or null if not explicitly mentioned.
- platform MUST be one of the listed values. If no platform is mentioned, set it to null. Do NOT default to "ALL".
- Do NOT invent values not supported by the transcript.
- If something is ambiguous, add it to unresolved instead.
- Do NOT convert counterfactual/similarity/theme descriptions into strict 'genres'. Use 'content_preferences' for semantic nuance.
- confidence: overall extraction confidence 0.0-1.0.
- provenance: mark each field as explicit (directly stated), inferred (logically derived), or unknown.

TRANSCRIPT:
{transcript}

JSON output only, no explanations:"""


def _extract_with_llm(transcript: str, api_key: str, model: str, timeout: int) -> dict:
    """
    Extract brief fields using Gemini.

    Returns raw dict of extracted fields + _raw_output for audit.
    Raises RuntimeError if LLM call fails.
    """
    try:
        import google.generativeai as genai  # type: ignore
    except ImportError:
        raise RuntimeError(
            "google-generativeai package not installed. "
            "Run: pip install google-generativeai"
        )

    genai.configure(api_key=api_key)
    model_client = genai.GenerativeModel(model)

    prompt = _EXTRACTION_PROMPT.format(transcript=transcript)
    response = model_client.generate_content(
        prompt,
        generation_config=genai.types.GenerationConfig(
            temperature=0.0,     # Deterministic output
            max_output_tokens=2048,
        ),
        request_options={"timeout": timeout},
    )

    raw_text = response.text.strip()
    # Strip markdown code fences if present
    if raw_text.startswith("```"):
        raw_text = re.sub(r"^```[a-zA-Z]*\n?", "", raw_text)
        raw_text = re.sub(r"\n?```$", "", raw_text)

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"LLM returned invalid JSON: {exc}\nRaw output: {raw_text[:500]}")

    parsed["_raw_output"] = response.text
    return parsed


def _extract_with_ollama(transcript: str, base_url: str, model: str, timeout: int) -> dict:
    """
    Extract brief fields using a local Ollama instance.

    Returns raw dict of extracted fields + _raw_output for audit.
    Raises RuntimeError if LLM call fails.
    """
    import requests

    prompt = _EXTRACTION_PROMPT.format(transcript=transcript)
    url = f"{base_url.rstrip('/')}/api/generate"

    payload = {
        "model": model,
        "prompt": prompt,
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0.0,
            "num_predict": 2048
        }
    }

    try:
        response = requests.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
        data = response.json()
        raw_text = data.get("response", "").strip()
    except Exception as exc:
        raise RuntimeError(f"Ollama API call failed: {exc}")

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Ollama returned invalid JSON: {exc}\nRaw output: {raw_text[:500]}")

    parsed["_raw_output"] = raw_text
    return parsed


# ---------------------------------------------------------------------------
# Validation: raw dict → StructuredBrief
# ---------------------------------------------------------------------------

def _validate_extraction(raw: dict) -> tuple[Optional[StructuredBrief], list[str], list[UnresolvedRequirement], list[str], BriefProvenance]:
    """
    Validate extracted fields into a StructuredBrief.

    Returns (brief_or_None, validation_errors, unresolved_requirements, provenance).
    This is the critical gate — raw LLM output cannot pass through without validation.
    """
    errors: list[str] = []
    unresolved: list[UnresolvedRequirement] = []

    # Build provenance
    raw_prov = raw.get("provenance", raw.get("_provenance", {}))
    prov_kwargs: dict = {}
    for field_name in BriefProvenance.model_fields:
        raw_val = raw_prov.get(field_name, "unknown")
        try:
            prov_kwargs[field_name] = BriefFieldSource(raw_val)
        except ValueError:
            prov_kwargs[field_name] = BriefFieldSource.UNKNOWN

    provenance = BriefProvenance(**prov_kwargs)

    # Validate territory (optional)
    territory = raw.get("territory")
    if territory:
        territory = str(territory).upper().strip()
        if len(territory) < 2 or len(territory) > 10:
            errors.append(f"Invalid territory code: {territory!r}")
            return None, errors, unresolved, provenance

    # Validate platform
    platform = None
    raw_platform = raw.get("platform")
    if raw_platform:
        try:
            platform = RightsType(str(raw_platform).upper())
        except ValueError:
            unresolved.append(UnresolvedRequirement(
                field="platform",
                raw_text=str(raw_platform),
                reason=f"Unknown platform type: {raw_platform!r}. Valid: {[e.value for e in RightsType]}",
                suggested_values=[e.value for e in RightsType],
            ))

    # Validate dates
    rights_start = None
    rights_end = None
    for date_field, date_key in [("rights_start", "rights_start"), ("rights_end", "rights_end")]:
        raw_date = raw.get(date_key)
        if raw_date and str(raw_date).lower() not in ("null", "none", ""):
            try:
                parsed_date = date.fromisoformat(str(raw_date))
                if date_field == "rights_start":
                    rights_start = parsed_date
                else:
                    rights_end = parsed_date
            except ValueError:
                unresolved.append(UnresolvedRequirement(
                    field=date_field,
                    raw_text=str(raw_date),
                    reason=f"Could not parse date: {raw_date!r}. Expected YYYY-MM-DD.",
                ))

    # Validate budget
    budget_max = None
    raw_budget = raw.get("budget_max")
    if raw_budget is not None:
        try:
            budget_max = float(raw_budget)
            if budget_max < 0:
                unresolved.append(UnresolvedRequirement(
                    field="budget_max",
                    raw_text=str(raw_budget),
                    reason="Budget cannot be negative",
                ))
                budget_max = None
        except (ValueError, TypeError):
            unresolved.append(UnresolvedRequirement(
                field="budget_max",
                raw_text=str(raw_budget),
                reason=f"Could not parse budget as number: {raw_budget!r}",
            ))

    # List-based fields (genres, positive_preferences, negative_preferences)
    def _parse_list(key: str) -> list[str]:
        raw_list = raw.get(key, [])
        if isinstance(raw_list, list):
            return [str(x).strip() for x in raw_list if x][:10]
        elif isinstance(raw_list, str) and raw_list:
            return [raw_list.strip()]
        return []

    genres = [g.title() for g in _parse_list("genres")]
    positive_preferences = _parse_list("positive_preferences")
    requested_talent = _parse_list("requested_talent")
    if not requested_talent:
        from src.engine.talent_matching import is_likely_person_name
        requested_talent = [p for p in positive_preferences if is_likely_person_name(p)]
    negative_preferences = _parse_list("negative_preferences")

    # Exclusivity
    exclusivity = None
    raw_excl = raw.get("exclusivity")
    if raw_excl and str(raw_excl).lower() not in ("null", "none", ""):
        try:
            exclusivity = ExclusivityType(str(raw_excl).strip())
        except ValueError:
            # Try flexible matching
            excl_lower = str(raw_excl).lower()
            if "exclusive" in excl_lower and "non" not in excl_lower:
                exclusivity = ExclusivityType.EXCLUSIVE
            elif "non" in excl_lower or "not exclusive" in excl_lower:
                exclusivity = ExclusivityType.NON_EXCLUSIVE

    # Unresolved from LLM output
    for item in raw.get("unresolved", []):
        if isinstance(item, dict):
            unresolved.append(UnresolvedRequirement(
                field=item.get("field", "unknown"),
                raw_text=item.get("raw_text", ""),
                reason=item.get("reason", ""),
            ))
            
    # Optional fields missing
    optional_missing = []
    if isinstance(raw.get("optional_fields_missing"), list):
        optional_missing = [str(x) for x in raw.get("optional_fields_missing")]

    # max_titles
    max_titles = 10
    raw_max = raw.get("max_titles")
    if raw_max is not None:
        try:
            max_titles = max(1, min(50, int(raw_max)))
        except (ValueError, TypeError):
            pass
            
    # release years
    release_year_min = None
    if raw.get("release_year_min") is not None:
        try:
            release_year_min = int(raw["release_year_min"])
        except (ValueError, TypeError):
            pass

    release_year_max = None
    if raw.get("release_year_max") is not None:
        try:
            release_year_max = int(raw["release_year_max"])
        except (ValueError, TypeError):
            pass

    try:
        brief = StructuredBrief(
            territory=territory,
            platform=platform,
            rights_start=rights_start,
            rights_end=rights_end,
            language=raw.get("language") or None,
            genres=genres,
            content_preferences=raw.get("content_preferences") or None,
            positive_preferences=positive_preferences,
            requested_talent=requested_talent,
            talent_match_type=raw.get("talent_match_type") or "ALL",
            negative_preferences=negative_preferences,
            audience_description=raw.get("audience_description") or None,
            budget_max=budget_max,
            budget_currency=raw.get("budget_currency") or "USD",
            exclusivity=exclusivity,
            buyer_name=raw.get("buyer_name") or None,
            title_requirements=raw.get("title_requirements") or None,
            release_year_min=release_year_min,
            release_year_max=release_year_max,
            max_titles=max_titles,
            provenance=provenance,
        )
    except Exception as exc:
        errors.append(f"StructuredBrief validation failed: {exc}")
        return None, errors, unresolved, optional_missing, provenance

    return brief, errors, unresolved, optional_missing, provenance


# ---------------------------------------------------------------------------
# Pivot detection
# ---------------------------------------------------------------------------

def detect_pivot(brief: StructuredBrief, buyer_history: Optional[dict]) -> tuple[bool, Optional[str]]:
    """
    Detect if the current brief is a significant pivot from buyer history.

    Returns (is_pivot, reason_string).

    A pivot means the buyer's current intent strongly conflicts with their
    historical preferences. This is surfaced to the salesperson, but does NOT
    change the brief — current intent always wins.
    """
    if not buyer_history:
        return False, None

    history_genres = set(g.lower() for g in buyer_history.get("genre_preferences", {}).keys())
    history_languages = set(buyer_history.get("preferred_languages", []))

    brief_genres = set(g.lower() for g in brief.genres)
    brief_language = brief.language.lower() if brief.language else None

    pivot_reasons = []

    # Genre pivot: requested genres have zero overlap with history
    if brief_genres and history_genres and not brief_genres.intersection(history_genres):
        pivot_reasons.append(
            f"Genre pivot: requesting {sorted(brief_genres)} "
            f"(historically: {sorted(history_genres)})"
        )

    # Language pivot
    if (brief_language and history_languages
            and brief_language not in history_languages
            and brief.provenance.language == BriefFieldSource.EXPLICIT):
        pivot_reasons.append(
            f"Language pivot: requesting {brief_language} "
            f"(historically: {sorted(history_languages)})"
        )

    # Negative preferences that explicitly exclude history
    for neg in brief.negative_preferences:
        neg_lower = neg.lower()
        for hist_genre in history_genres:
            if hist_genre in neg_lower:
                pivot_reasons.append(
                    f"Explicit exclusion of historically preferred genre: '{hist_genre}'"
                )

    is_pivot = len(pivot_reasons) > 0
    reason = "; ".join(pivot_reasons) if pivot_reasons else None
    return is_pivot, reason


# ---------------------------------------------------------------------------
# Main extractor
# ---------------------------------------------------------------------------

class BuyerIntelligenceExtractor:
    """
    Stage 1 — Buyer Intelligence Extractor.

    Takes a raw transcript and produces a validated BriefExtractionResult.
    Selects extraction mode automatically based on available API key.

    This class is stateless — one instance can serve multiple concurrent requests.
    """

    def __init__(self, provider: str = "rule_based", api_key: str = "", base_url: str = "", model: str = "gemini-1.5-flash", timeout: int = 15):
        self._provider = provider
        self._api_key = api_key or ""
        self._base_url = base_url or ""
        self._model = model
        self._timeout = timeout

        # Backward compatibility / fallback checks
        if self._provider == "gemini" and not self._api_key:
            self._provider = "rule_based"

        logger.info(
            "BuyerIntelligenceExtractor initialized",
            provider=self._provider,
            model=model if self._provider != "rule_based" else "n/a",
        )

    def extract(
        self,
        transcript: str,
        conversation_id: Optional[str] = None,
        buyer_account_id: Optional[int] = None,
        buyer_history: Optional[dict] = None,
    ) -> BriefExtractionResult:
        """
        Convert a transcript into a validated BriefExtractionResult.

        Args:
            transcript: Raw text transcript or structured input string.
            conversation_id: Optional conversation identifier for audit.
            buyer_account_id: Optional buyer account ID for history lookup.
            buyer_history: Optional dict of buyer historical preferences.

        Returns:
            BriefExtractionResult with validated brief or validation errors.
        """
        if not transcript or len(transcript.strip()) < 5:
            return BriefExtractionResult(
                extraction_id=uuid4(),
                conversation_id=conversation_id,
                buyer_account_id=buyer_account_id,
                structured_brief=None,
                extraction_mode=ExtractionMode.RULE_BASED,
                extraction_model=None,
                raw_transcript=transcript,
                raw_llm_output=None,
                extracted_at=datetime.utcnow(),
                extraction_latency_ms=0,
                overall_confidence=0.0,
                field_confidence={},
                validation_errors=["Transcript is empty or too short (minimum 5 characters)"],
            )

        t0 = time.perf_counter()
        raw_output: Optional[str] = None
        mode = ExtractionMode.LLM if self._provider in ("gemini", "ollama") else ExtractionMode.RULE_BASED

        # --- Extract ---
        try:
            if self._provider == "gemini":
                raw = _extract_with_llm(transcript, self._api_key, self._model, self._timeout)
                raw_output = raw.pop("_raw_output", None)
                logger.info("Gemini extraction complete", model=self._model)
            elif self._provider == "ollama":
                raw = _extract_with_ollama(transcript, self._base_url, self._model, self._timeout)
                raw_output = raw.pop("_raw_output", None)
                logger.info("Ollama extraction complete", model=self._model)
            else:
                raw = _extract_rule_based(transcript)
                logger.info("Rule-based extraction complete")
        except Exception as exc:
            latency_ms = int((time.perf_counter() - t0) * 1000)
            logger.error("Extraction failed", mode=mode.value, error=str(exc))
            if self._provider == "ollama":
                raise RuntimeError(f"Configured local LLM unavailable: {exc}")
            
            return BriefExtractionResult(
                extraction_id=uuid4(),
                conversation_id=conversation_id,
                buyer_account_id=buyer_account_id,
                structured_brief=None,
                extraction_mode=mode,
                extraction_model=self._model if self._provider in ("gemini", "ollama") else None,
                raw_transcript=transcript,
                raw_llm_output=raw_output,
                extracted_at=datetime.utcnow(),
                extraction_latency_ms=latency_ms,
                overall_confidence=0.0,
                field_confidence={},
                validation_errors=[f"Extraction failed: {exc}"],
            )

        # --- Validate (critical gate) ---
        brief, errors, unresolved, optional_missing, provenance = _validate_extraction(raw)

        # --- Confidence ---
        confidence_scores = raw.get("_confidence", {})
        if isinstance(raw.get("confidence"), (int, float)):
            overall_confidence = float(raw["confidence"])
        else:
            # Compute from per-field confidences
            if confidence_scores:
                overall_confidence = sum(confidence_scores.values()) / len(confidence_scores)
            else:
                overall_confidence = 0.5 if brief else 0.0

        # --- Pivot detection ---
        is_pivot = False
        pivot_reason = None
        if brief and buyer_history:
            is_pivot, pivot_reason = detect_pivot(brief, buyer_history)
            if is_pivot:
                logger.info("Pivot brief detected", reason=pivot_reason)

        latency_ms = int((time.perf_counter() - t0) * 1000)

        result = BriefExtractionResult(
            extraction_id=uuid4(),
            conversation_id=conversation_id,
            buyer_account_id=buyer_account_id,
            structured_brief=brief,
            extraction_mode=mode,
            extraction_model=self._model if self._provider in ("gemini", "ollama") else None,
            raw_transcript=transcript,
            raw_llm_output=raw_output,
            extracted_at=datetime.utcnow(),
            extraction_latency_ms=latency_ms,
            overall_confidence=overall_confidence,
            field_confidence=confidence_scores,
            unresolved_requirements=unresolved,
            optional_fields_missing=optional_missing,
            validation_errors=errors,
            is_pivot_brief=is_pivot,
            pivot_reason=pivot_reason,
        )

        logger.info(
            "Buyer Intelligence extraction complete",
            conversation_id=conversation_id,
            mode=mode.value,
            valid=result.is_valid,
            confidence=overall_confidence,
            unresolved=len(unresolved),
            optional_missing=len(optional_missing),
            errors=len(errors),
            latency_ms=latency_ms,
        )
        return result


# ---------------------------------------------------------------------------
# Module-level singleton (loaded once per process)
# ---------------------------------------------------------------------------

_extractor: Optional[BuyerIntelligenceExtractor] = None


def get_extractor() -> BuyerIntelligenceExtractor:
    """Get or initialize the module-level extractor singleton."""
    global _extractor
    if _extractor is None:
        from src.config.settings import settings
        _extractor = BuyerIntelligenceExtractor(
            provider=settings.llm_provider,
            api_key=settings.gemini_api_key or "",
            base_url=settings.llm_base_url,
            model=settings.llm_model if settings.llm_provider == "ollama" else settings.buyer_intelligence_model,
            timeout=settings.buyer_intelligence_timeout_seconds,
        )
    return _extractor
