"""
Stage 1 — Buyer Intelligence: Transcript → Validated StructuredBrief.

This module is the gateway of the entire recommendation pipeline.

ITERATION 1 ARCHITECTURE (LLM-FIRST):
  Raw Transcript Text
      → LLM extraction  (primary semantic interpreter for all transcripts)
      → JSON parsing
      → _validate_extraction()  (Pydantic validation + normalization — always runs)
      → BriefExtractionResult (validated brief + provenance + unresolved)

  If LLM is unavailable or fails:
      → _extract_rule_based()  (emergency offline fallback — never the primary)
      → _validate_extraction()
      → BriefExtractionResult  (with llm_attempted=True, llm_fallback_reason set)

LEGACY HYBRID MODE (llm_first_extraction=False in settings):
  1. Always run rule-based extraction first (~1ms, always available).
  2. Check if LLM escalation is needed via _needs_llm_escalation().
  3. If escalation is needed AND LLM is configured → call LLM.
  4. If LLM fails → fall back to rule-based gracefully.

GUARANTEES (both modes):
  1. Raw LLM output NEVER enters the recommendation pipeline directly.
  2. Every field is either validated, marked unresolved, or absent.
  3. Current buyer intent ALWAYS overrides historical profile suggestions.
  4. If extraction fails entirely, we raise — do not silently return a bad brief.
  5. Extraction mode (LLM vs rule-based), provider, model, and fallback reason
     are ALL recorded accurately. Never claim LLM if rule-based was used.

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
    BudgetConstraintType,
    ExclusivityType,
    RightsType,
    StructuredBrief,
    UrgencyType,
)

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Extraction result
# ---------------------------------------------------------------------------

class ExtractionMode(str, Enum):
    LLM = "llm"                    # LLM called and succeeded (primary path)
    RULE_BASED = "rule_based"      # Rule-based only — LLM not configured or failed
    RULE_BASED_FALLBACK = "rule_based_fallback"  # LLM attempted but failed; rule-based used as fallback
    MANUAL = "manual"              # Seller filled in directly (no extraction needed)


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
    extraction_model: Optional[str]       # e.g. "gemini-1.5-flash", "llama3.1"
    raw_transcript: str
    raw_llm_output: Optional[str]         # Stored for audit, never re-used
    extracted_at: datetime
    extraction_latency_ms: int

    # Confidence
    overall_confidence: float             # 0.0 – 1.0
    field_confidence: dict[str, float]    # Per-field confidence scores

    # Provider (optional — None for rule-based path; must come after all required fields)
    extraction_provider: Optional[str] = None  # e.g. "gemini", "ollama"

    # Unresolved / ambiguous
    unresolved_requirements: list[UnresolvedRequirement] = field(default_factory=list)
    optional_fields_missing: list[str] = field(default_factory=list)
    validation_errors: list[str] = field(default_factory=list)

    # Pivot detection: True if current brief conflicts significantly with buyer history
    is_pivot_brief: bool = False
    pivot_reason: Optional[str] = None

    # Truthfulness diagnostics — always accurate
    llm_attempted: bool = False          # True if LLM was called (even if it failed)
    escalation_reason: Optional[str] = None  # Why LLM was triggered (legacy hybrid mode)
    llm_fallback_reason: Optional[str] = None  # If LLM failed, why we fell back to rule-based

    @property
    def is_valid(self) -> bool:
        return self.structured_brief is not None and len(self.validation_errors) == 0


# ---------------------------------------------------------------------------
# Rule-based extractor (EMERGENCY FALLBACK ONLY)
# ---------------------------------------------------------------------------
# This extractor is kept for offline/emergency use when no LLM is available.
# It MUST NOT be the primary semantic interpreter for conversational transcripts.
# It remains the correct tool for highly structured, short input (form-style).
# ---------------------------------------------------------------------------

# Territory patterns: ISO codes and common names
_TERRITORY_PATTERNS = {
    # Match explicit territory declarations first
    r"\bacquiring for (?:the )?United States|\bfor (?:the )?United States|\bterritory[:\s]+(?:of\s+)?(?:US|USA|United States)\b": "US",
    r"\bacquiring for (?:the )?UK|\bfor (?:the )?United Kingdom|\bterritory[:\s]+(?:of\s+)?(?:GB|UK|United Kingdom)\b": "GB",
    r"\bacquiring for (?:the )?UAE|\bfor (?:the )?United Arab Emirates|\bterritory[:\s]+(?:of\s+)?(?:AE|UAE)\b": "AE",
    r"\bacquiring for (?:the )?Canada|\bfor Canada|\bterritory[:\s]+(?:of\s+)?(?:CA|Canada)\b": "CA",
    r"\bacquiring for (?:the )?India|\bfor India|\bterritory[:\s]+(?:of\s+)?(?:IN|India)\b": "IN",
    r"\bacquiring for (?:the )?Saudi Arabia|\bfor Saudi Arabia|\bterritory[:\s]+(?:of\s+)?(?:SA|KSA)\b": "SA",
    
    # Common territory names and unambiguous identifiers (avoid lowercase 2-letter collisions like 'in')
    r"\bUSA?\b|\bUnited States\b|\bAmerica\b|\b\(US\)\b": "US",
    r"\bUnited Kingdom\b|\bGreat Britain\b|\bUK\b|\b\(GB\)\b": "GB",
    r"\bUnited Arab Emirates\b|\bUAE\b|\bDubai\b|\bAbu Dhabi\b|\b\(AE\)\b": "AE",
    r"\bCanada\b|\bCanadian\b|\b\(CA\)\b": "CA",
    r"\bIndia\b|\bIndian\b|\bBharat\b|\b\(IN\)\b": "IN",
    r"\bSaudi Arabia\b|\bKSA\b|\b\(SA\)\b": "SA",
    r"\bEgypt\b|\bEgyptian\b|\b\(EG\)\b": "EG",
    r"\bQatar\b|\b\(QA\)\b": "QA",
    r"\bKuwait\b|\b\(KW\)\b": "KW",
    r"\bBahrain\b|\b\(BH\)\b": "BH",
    r"\bNigeria\b|\b\(NG\)\b": "NG",
    r"\bKenya\b|\b\(KE\)\b": "KE",
    r"\bSingapore\b|\b\(SG\)\b": "SG",
    r"\bMalaysia\b|\b\(MY\)\b": "MY",
    r"\bPakistan\b|\b\(PK\)\b": "PK",
    r"\bBangladesh\b|\b\(BD\)\b": "BD",
}

_PLATFORM_PATTERNS = {
    r"\btheatrical\b|\bcinema\b|\btheatres?\b|\btheaters?\b|\bbig.screen\b": "THEATRICAL",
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
    EMERGENCY FALLBACK ONLY — Extract fields from transcript using regex/keyword patterns.

    Returns a dict with extracted values and per-field confidence scores.
    Lower confidence than LLM for ambiguous natural language.

    This function is called ONLY when the LLM is unavailable or has failed.
    Do NOT use this as the primary semantic interpreter for conversational transcripts.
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
# LLM extraction prompt (Iteration 1 — redesigned for buyer/seller transcripts)
# ---------------------------------------------------------------------------

# Reference date injected at call time so the LLM can compute relative temporal
# expressions ("last 3 years", "next quarter") correctly.
_EXTRACTION_PROMPT = """You are a Buyer Intelligence system for a B2B content licensing company.

Your task: extract structured commercial intent from the buyer-seller conversation transcript below.

SPEAKER ROLES:
- Lines starting with "Seller:" or "S:" are the seller.
- Lines starting with "Buyer:" or "B:" are the buyer. Their explicit statements define requirements.
- Unlabeled text is treated as buyer intent.

CRITICAL EXTRACTION RULES:

1. BUYER INTENT IS AUTHORITATIVE
   - Explicit buyer statements define requirements.
   - Seller questions: A buyer's answer to a seller question establishes a requirement (E.g. Seller: "Do you need exclusive rights?" Buyer: "Yes." -> exclusivity = "Exclusive").
   - Seller suggestions: Seller suggestions are NEVER requirements merely because the buyer acknowledges them with vague language like "interesting", "maybe", or "sounds good". DO NOT extract them unless explicitly confirmed.

2. LATER BUYER STATEMENTS
   - Explicit replacement: "Actually, forget action, I want comedy." (Replace genres)
   - Explicit contradiction: "I said no horror, but I changed my mind." (Remove negative preference)
   - Addition: "Also looking for comedy." (Append to genres)
   - Clarification: "When I said action, I meant martial arts." (Refine)
   - Unresolved ambiguity: Buyer contradicts themselves without resolving it. (Put in `unresolved_notes`)
   - Overrides only happen when the buyer clearly retracts/replaces/contradicts an earlier statement.

3. NO INVENTED DEFAULTS (UNKNOWN != FALSE)
   - Do NOT populate a commercial field (budget, territory, platform, exclusivity, max titles, bundle intent, sublicensing, urgency, release years) unless EXPLICITLY stated or unambiguously confirmed.
   - NOT MENTIONED != FALSE. NOT MENTIONED != ZERO. NOT MENTIONED != DEFAULT VALUE.
   - If a boolean field is not discussed (e.g. future_availability_ok, bundle_intent, rights_expiry_interest, sublicensing_required), OMIT the key entirely.

4. HARD REQUIREMENTS vs PREFERENCES
   - Distinguish between a hard gate ("We need 100% exclusive", "Must be US territory") and a soft preference ("I'd like something exclusive if possible").
   - Put soft thematic preferences into `content_preferences` or `positive_preferences`. Do not force them into hard taxonomies like `genres` unless the buyer firmly names the genre category.

5. SEMANTIC INTENT
   - Preserve the buyer's thematic/content intent faithfully. Do not enrich or paraphrase with concepts that were not actually expressed.
   - "mind-bending philosophical sci-fi" belongs in `semantic_intent` or `content_preferences`.

6. SIMILARITY TITLES
   - A title becomes a `similarity_titles` anchor ONLY when the buyer uses it as a reference ("Something like Inception").

7. TALENT EXTRACTION & MATCHING
   - ONLY actual human people belong in `requested_talent`. NEVER themes or abstract qualities.
   - `talent_match_type`: If multiple people are named, output "ALL" only if the buyer clearly wants a package/title with ALL of them. Output "ANY" if any of them is fine. If the relationship is ambiguous, output "ANY" (to avoid dangerous over-filtering) and log the ambiguity in `unresolved_notes`.

8. NEGATIVE PREFERENCES
   - ONLY extract a `negative_preferences` when the buyer actually rejects/avoids it ("No horror").
   - "Not necessarily horror" or "Horror could work" is NOT a negative preference.

9. BUDGET
   - Preserve numeric amount and currency separately. "up to $4m" -> hard_budget_cap. "around $4m" -> soft_budget_target.
   - Do not convert currencies. Do not invent currencies.

10. TEMPORAL
    - Use {current_date} as the reference date for "next month", "last 3 years", etc.
    - "last 3 years" -> release_year_min = {current_year_minus_3}
    - "immediately" -> urgency = "immediate"

Today's date: {current_date}

Return ONLY a valid JSON object with these keys. OMIT any key that is not found or not inferable from the conversation. Do NOT return null unless specifically instructed; simply omit the key. Do NOT use the type descriptions below as literal values.

{{
  "buyer_name": "String (e.g., 'Netflix'). Omit if not stated.",
  "territory": "ISO 3166-1 alpha-2 code (e.g., 'US', 'IN'). Omit if not stated.",
  "platform": "String (SVOD, AVOD, LINEAR, PAY_TV, THEATRICAL, FAST, ALL). Omit if not stated.",
  "channel_name": "String. Omit otherwise.",
  "language": "String (e.g., 'Hindi'). Omit if not stated.",
  "subtitles_required": ["List of strings. Omit otherwise."],
  "dubbing_required": ["List of strings. Omit otherwise."],
  "genres": ["List of explicitly named genre categories (e.g. 'Action'). Omit if not mentioned."],
  "semantic_intent": "String preserving thematic/emotional intent. Omit if not applicable.",
  "content_preferences": "String summary of buyer content preferences. Omit if nothing meaningful to say.",
  "similarity_titles": ["List of reference titles. Omit if none."],
  "positive_preferences": ["List of specific positive themes explicitly stated. Omit if none."],
  "requested_talent": ["STRICT RULE: ONLY actual human names. Omit if no person is named."],
  "talent_match_type": "String (ALL or ANY). Use ANY if ambiguous. Omit if no talent.",
  "negative_preferences": ["List of explicit exclusions. Omit if none."],
  "audience_description": "String. Omit if none.",
  "budget_max": "Float numeric value (e.g., 4000000.0). Omit if not explicitly stated.",
  "budget_currency": "String ISO 4217 code (e.g., 'USD'). Omit if budget_max is omitted.",
  "budget_type": "String (hard_budget_cap OR soft_budget_target OR unknown). Omit if budget_max is omitted.",
  "rights_start": "String YYYY-MM-DD. Omit otherwise.",
  "rights_end": "String YYYY-MM-DD. Omit otherwise.",
  "exclusivity": "String (Exclusive OR Non-Exclusive). Omit if not stated.",
  "sublicensing_required": "Boolean (true/false). Omit if not explicitly discussed.",
  "release_year_min": "Integer. Omit if not stated.",
  "release_year_max": "Integer. Omit if not stated.",
  "episode_from": "Integer. Omit if not stated.",
  "episode_to": "Integer. Omit if not stated.",
  "max_titles": "Integer. Omit if not stated.",
  "title_requirements": "String for specific title constraints. Omit if none.",
  "urgency": "String (immediate OR near_term OR flexible). Omit if not mentioned.",
  "rights_expiry_interest": "Boolean (true). Omit if not explicitly requested.",
  "future_availability_ok": "Boolean (true). Omit if not explicitly requested.",
  "bundle_intent": "Boolean (true). Omit if not explicitly requested.",
  "bundle_size_preference": "Integer. Omit if not explicitly stated.",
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
    "release_year_max": "explicit|inferred|unknown",
    "similarity_titles": "explicit|inferred|unknown",
    "urgency": "explicit|inferred|unknown",
    "semantic_intent": "explicit|inferred|unknown",
    "bundle_intent": "explicit|inferred|unknown",
    "rights_expiry_interest": "explicit|inferred|unknown"
  }},
  "unresolved": [
    {{"field": "field_name", "raw_text": "what was said", "reason": "Why this is unresolved - contradiction or ambiguity."}}
  ],
  "unresolved_notes": ["List of any other genuinely ambiguous statements that couldn't be mapped"],
  "optional_fields_missing": ["territory", "platform", "language", "budget", "genres"],
  "confidence": "Float between 0.0 and 1.0"
}}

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

    prompt = _build_prompt(transcript)
    response = model_client.generate_content(
        prompt,
        generation_config=genai.types.GenerationConfig(
            temperature=0.0,     # Deterministic output
            max_output_tokens=2048,
        ),
        request_options={"timeout": timeout},
    )

    raw_text = response.text.strip()
    raw_text = _strip_code_fences(raw_text)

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

    prompt = _build_prompt(transcript)
    url = f"{base_url.rstrip('/')}/api/generate"

    payload = {
        "model": model,
        "prompt": prompt,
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

    raw_text = _strip_code_fences(raw_text)

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Ollama returned invalid JSON: {exc}\nRaw output: {raw_text[:500]}")

    parsed["_raw_output"] = raw_text
    return parsed



def _extract_with_openai_compatible(transcript: str, base_url: str, api_key: str, model: str, timeout: int) -> dict:
    """
    Extract brief fields using an OpenAI-compatible REST API (like Omniroute).
    """
    import requests
    
    prompt = _build_prompt(transcript)
    url = f"{base_url.rstrip('/')}/v1/chat/completions"
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a specialized metadata extraction AI. Respond with JSON only."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.0,
        "max_tokens": 2048
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=timeout)
        response.raise_for_status()
        data = response.json()
        raw_text = data["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        raise RuntimeError(f"OpenAI-compatible API call failed: {exc}")
        
    raw_text = _strip_code_fences(raw_text)
    
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"OpenAI-compatible API returned invalid JSON: {exc}\nRaw output: {raw_text[:500]}")
        
    parsed["_raw_output"] = raw_text
    return parsed

def _build_prompt(transcript: str) -> str:
    """Build the extraction prompt with the current date injected."""
    today = date.today()
    current_date = today.isoformat()
    current_year = today.year
    current_year_minus_3 = current_year - 3
    return _EXTRACTION_PROMPT.format(
        transcript=transcript,
        current_date=current_date,
        current_year=current_year,
        current_year_minus_3=current_year_minus_3,
    )


def _strip_code_fences(text: str) -> str:
    """Strip markdown code fences from LLM output."""
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    return text.strip()


# ---------------------------------------------------------------------------
# Validation: raw dict → StructuredBrief
# ---------------------------------------------------------------------------

def _validate_extraction(
    raw: dict,
) -> tuple[Optional[StructuredBrief], list[str], list[UnresolvedRequirement], list[str], BriefProvenance]:
    """
    Validate extracted fields into a StructuredBrief.

    Returns (brief_or_None, validation_errors, unresolved_requirements, optional_missing, provenance).
    This is the critical gate — raw LLM output cannot pass through without validation.

    Iteration 1: handles all new fields with safe defaults.
    """
    errors: list[str] = []
    unresolved: list[UnresolvedRequirement] = []

    # Build provenance from LLM output or rule-based _provenance dict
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
    if territory and str(territory).lower() not in ("null", "none", ""):
        territory = str(territory).upper().strip()
        if len(territory) < 2 or len(territory) > 10:
            errors.append(f"Invalid territory code: {territory!r}")
            return None, errors, unresolved, [], provenance
    else:
        territory = None

    # Validate platform
    platform = None
    raw_platform = raw.get("platform")
    if raw_platform and str(raw_platform).lower() not in ("null", "none", ""):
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
    for date_field_name, date_key in [("rights_start", "rights_start"), ("rights_end", "rights_end")]:
        raw_date = raw.get(date_key)
        if raw_date and str(raw_date).lower() not in ("null", "none", ""):
            try:
                parsed_date = date.fromisoformat(str(raw_date))
                if date_field_name == "rights_start":
                    rights_start = parsed_date
                else:
                    rights_end = parsed_date
            except ValueError:
                unresolved.append(UnresolvedRequirement(
                    field=date_field_name,
                    raw_text=str(raw_date),
                    reason=f"Could not parse date: {raw_date!r}. Expected YYYY-MM-DD.",
                ))

    # Validate budget
    budget_max = None
    raw_budget = raw.get("budget_max")
    if raw_budget is not None and str(raw_budget).lower() not in ("null", "none", ""):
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

    # Budget type
    budget_type = BudgetConstraintType.UNKNOWN
    raw_bt = raw.get("budget_type")
    if raw_bt and str(raw_bt).lower() not in ("null", "none", ""):
        try:
            budget_type = BudgetConstraintType(str(raw_bt))
        except ValueError:
            bt_lower = str(raw_bt).lower()
            if "hard" in bt_lower or "cap" in bt_lower or "maximum" in bt_lower:
                budget_type = BudgetConstraintType.HARD_CAP
            elif "soft" in bt_lower or "target" in bt_lower or "around" in bt_lower:
                budget_type = BudgetConstraintType.SOFT_TARGET

    # List-based fields (genres, positive_preferences, negative_preferences, etc.)
    def _parse_list(key: str, cap: int = 10) -> list[str]:
        raw_list = raw.get(key)
        if raw_list is None or (isinstance(raw_list, str) and raw_list.lower() in ("null", "none", "")):
            return []
        if isinstance(raw_list, list):
            return [str(x).strip() for x in raw_list if x and str(x).strip()][:cap]
        elif isinstance(raw_list, str) and raw_list.strip():
            return [raw_list.strip()]
        return []

    genres = [g.title() for g in _parse_list("genres")]
    positive_preferences = _parse_list("positive_preferences")
    requested_talent = _parse_list("requested_talent")
    negative_preferences = _parse_list("negative_preferences")
    subtitles_required = _parse_list("subtitles_required") or None
    dubbing_required = _parse_list("dubbing_required") or None

    # Exclusivity
    exclusivity = None
    raw_excl = raw.get("exclusivity")
    if raw_excl and str(raw_excl).lower() not in ("null", "none", ""):
        try:
            exclusivity = ExclusivityType(str(raw_excl).strip())
        except ValueError:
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
    if raw_max is not None and str(raw_max).lower() not in ("null", "none", ""):
        try:
            max_titles = max(1, min(50, int(raw_max)))
        except (ValueError, TypeError):
            pass

    # Release years
    release_year_min = None
    if raw.get("release_year_min") is not None and str(raw.get("release_year_min")).lower() not in ("null", "none", ""):
        try:
            release_year_min = int(raw["release_year_min"])
        except (ValueError, TypeError):
            pass

    release_year_max = None
    if raw.get("release_year_max") is not None and str(raw.get("release_year_max")).lower() not in ("null", "none", ""):
        try:
            release_year_max = int(raw["release_year_max"])
        except (ValueError, TypeError):
            pass

    # talent_match_type
    raw_tmt = raw.get("talent_match_type", "ALL")
    talent_match_type = "ALL"
    if raw_tmt and str(raw_tmt).upper().strip() in ("ALL", "ANY"):
        talent_match_type = str(raw_tmt).upper().strip()

    # -----------------------------------------------------------------------
    # Iteration 1: New fields
    # -----------------------------------------------------------------------

    # similarity_titles
    similarity_titles = _parse_list("similarity_titles", cap=5)

    # semantic_intent — free text, max 500 chars
    raw_si = raw.get("semantic_intent")
    semantic_intent = None
    if raw_si and str(raw_si).lower() not in ("null", "none", ""):
        semantic_intent = str(raw_si).strip()[:500]

    # unresolved_notes — list of free-text strings
    raw_un = raw.get("unresolved_notes", [])
    unresolved_notes: list[str] = []
    if isinstance(raw_un, list):
        unresolved_notes = [str(x).strip() for x in raw_un if x and str(x).strip()][:10]

    # urgency
    urgency = None
    raw_urg = raw.get("urgency")
    if raw_urg and str(raw_urg).lower() not in ("null", "none", "unspecified", ""):
        try:
            urgency = UrgencyType(str(raw_urg).lower().strip())
        except ValueError:
            # Flexible matching
            urg_lower = str(raw_urg).lower()
            if any(w in urg_lower for w in ("immediate", "urgent", "now", "asap")):
                urgency = UrgencyType.IMMEDIATE
            elif any(w in urg_lower for w in ("soon", "near", "short", "month")):
                urgency = UrgencyType.NEAR_TERM
            elif any(w in urg_lower for w in ("flexible", "no rush", "anytime")):
                urgency = UrgencyType.FLEXIBLE

    # rights_expiry_interest — boolean
    raw_rei = raw.get("rights_expiry_interest")
    rights_expiry_interest = False
    if raw_rei is not None:
        if isinstance(raw_rei, bool):
            rights_expiry_interest = raw_rei
        elif str(raw_rei).lower() in ("true", "yes", "1"):
            rights_expiry_interest = True

    # future_availability_ok — boolean
    raw_fao = raw.get("future_availability_ok")
    future_availability_ok = False
    if raw_fao is not None:
        if isinstance(raw_fao, bool):
            future_availability_ok = raw_fao
        elif str(raw_fao).lower() in ("true", "yes", "1"):
            future_availability_ok = True

    # bundle_intent — boolean
    raw_bi = raw.get("bundle_intent")
    bundle_intent = False
    if raw_bi is not None:
        if isinstance(raw_bi, bool):
            bundle_intent = raw_bi
        elif str(raw_bi).lower() in ("true", "yes", "1"):
            bundle_intent = True

    # bundle_size_preference — int [2, 50]
    bundle_size_preference = None
    raw_bsp = raw.get("bundle_size_preference")
    if raw_bsp is not None and str(raw_bsp).lower() not in ("null", "none", ""):
        try:
            bsp = int(raw_bsp)
            if 2 <= bsp <= 50:
                bundle_size_preference = bsp
        except (ValueError, TypeError):
            pass

    # sublicensing_required — boolean
    raw_slr = raw.get("sublicensing_required")
    sublicensing_required = None
    if raw_slr is not None and str(raw_slr).lower() not in ("null", "none", ""):
        if isinstance(raw_slr, bool):
            sublicensing_required = raw_slr
        elif str(raw_slr).lower() in ("true", "yes", "1"):
            sublicensing_required = True
        elif str(raw_slr).lower() in ("false", "no", "0"):
            sublicensing_required = False

    # Build StructuredBrief — any Pydantic validation error → return error
    try:
        brief = StructuredBrief(
            territory=territory,
            platform=platform,
            channel_name=raw.get("channel_name") or None,
            rights_start=rights_start,
            rights_end=rights_end,
            language=raw.get("language") or None,
            subtitles_required=subtitles_required,
            dubbing_required=dubbing_required,
            genres=genres,
            content_preferences=raw.get("content_preferences") or None,
            positive_preferences=positive_preferences,
            requested_talent=requested_talent,
            talent_match_type=talent_match_type,
            negative_preferences=negative_preferences,
            audience_description=raw.get("audience_description") or None,
            budget_max=budget_max,
            budget_currency=raw.get("budget_currency") or "USD",
            budget_type=budget_type,
            exclusivity=exclusivity,
            sublicensing_required=sublicensing_required,
            buyer_name=raw.get("buyer_name") or None,
            title_requirements=raw.get("title_requirements") or None,
            release_year_min=release_year_min,
            release_year_max=release_year_max,
            max_titles=max_titles,
            # Iteration 1 new fields
            similarity_titles=similarity_titles,
            semantic_intent=semantic_intent,
            unresolved_notes=unresolved_notes,
            urgency=urgency,
            rights_expiry_interest=rights_expiry_interest,
            future_availability_ok=future_availability_ok,
            bundle_intent=bundle_intent,
            bundle_size_preference=bundle_size_preference,
            # include_buyer_history is NEVER set by LLM — defaults to False
            include_buyer_history=False,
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
# LLM escalation decision (legacy hybrid mode only)
# ---------------------------------------------------------------------------

# Patterns signaling semantic complexity that rule-based cannot handle reliably.
# Each is tagged with a short escalation_reason string for diagnostics.

_NEGATION_RE = re.compile(
    r"\b(without|except|avoid|excluding|not\s+(?:classified|labeled|tagged|considered|necessarily))\b",
    re.IGNORECASE,
)
_COMPARISON_RE = re.compile(
    r"\b(more|less|better|worse|similar|cheaper|expensive|bigger|smaller|lighter|darker)\b",
    re.IGNORECASE,
)
_REFERENCE_TITLE_RE = re.compile(
    r"\b(like|similar\s+to|reminds?\s+(?:me|us)\s+of|feels?\s+like|in\s+the\s+style\s+of|à\s+la)\b",
    re.IGNORECASE,
)
_NARRATIVE_RE = re.compile(
    r"\b(feel(?:s)?|something\s+that|works?\s+for|suitable\s+for|works?\s+well\s+for|"
    r"good\s+for|appropriate\s+for|fits?\s+for|about\b|thematic(?:ally)?)\b",
    re.IGNORECASE,
)
_TEMPORAL_COMPLEX_RE = re.compile(
    r"\b(last\s+\d+\s+years?|past\s+\d+\s+years?|recent\s+\d+\s+years?|within\s+the\s+(?:last|past)|"
    r"since\s+\d{4}|before\s+\d{4}|after\s+\d{4}|between\s+\d{4}\s+and\s+\d{4})\b",
    re.IGNORECASE,
)
_TERRITORY_CONTRAST_RE = re.compile(
    r"\b(?:in|for|available\s+in)\s+\w+\s+(?:but\s+not|except|excluding|not\s+in|and\s+not)\s+",
    re.IGNORECASE,
)
_CONVERSATIONAL_RE = re.compile(
    r"\b(i\s+want|i\s+need|i'?m?\s+looking|we\s+(?:want|need|are\s+looking)|give\s+me\s+something|"
    r"can\s+you|could\s+you|what\s+(?:about|would|can)|show\s+me\s+something)\b",
    re.IGNORECASE,
)
_MULTIPLE_CLAUSES_RE = re.compile(
    r"\b(but|however|although|though|while|whereas|despite|instead)\b",
    re.IGNORECASE,
)


def _has_suspicious_talent(raw_result: dict) -> bool:
    """
    Detect when the rule-based extractor has leaked non-person tokens into requested_talent.
    """
    from src.engine.talent_matching import _NON_PERSON_TOKENS
    talent = raw_result.get("requested_talent", [])
    if not talent:
        return False
    for name in talent:
        if not isinstance(name, str):
            continue
        words = name.lower().split()
        if len(words) >= 2 and words[-1] in _NON_PERSON_TOKENS:
            return True
    return False


def _needs_llm_escalation(
    raw_result: dict,
    transcript: str,
    confidence_threshold: float = 0.50,
) -> tuple[bool, str]:
    """
    Determine whether a rule-based extraction result needs LLM escalation.

    Used ONLY in legacy hybrid mode (llm_first_extraction=False).
    Returns (should_escalate: bool, reason: str).
    """
    text = transcript.strip()

    # 1. Empty / totally failed extraction
    meaningful_fields = [
        raw_result.get("territory"),
        raw_result.get("platform"),
        raw_result.get("genres"),
        raw_result.get("language"),
        raw_result.get("requested_talent"),
        raw_result.get("positive_preferences"),
    ]
    if all(not v for v in meaningful_fields):
        return True, "no_meaningful_extraction"

    # 2. Confidence below threshold
    if isinstance(raw_result.get("confidence"), (int, float)):
        if float(raw_result["confidence"]) < confidence_threshold:
            return True, "low_confidence"

    # 3. Suspicious talent extraction: genre tokens leaked into person name
    if _has_suspicious_talent(raw_result):
        return True, "suspicious_talent_extraction"

    # 4. Territory contrast / exclusion language
    if _TERRITORY_CONTRAST_RE.search(text):
        return True, "territory_contrast"

    # 5. Reference-title / similarity language
    if _REFERENCE_TITLE_RE.search(text):
        return True, "reference_title"

    # 6. Negation that requires semantic understanding
    if _NEGATION_RE.search(text):
        return True, "semantic_negation"

    # 7. Narrative / qualitative framing
    if _NARRATIVE_RE.search(text):
        return True, "narrative_language"

    # 8. Comparison language
    if _COMPARISON_RE.search(text):
        return True, "comparison_language"

    # 9. Temporal relative references
    if _TEMPORAL_COMPLEX_RE.search(text):
        return True, "temporal_relative"

    # 10. Conversational / first-person framing
    if _CONVERSATIONAL_RE.search(text):
        return True, "conversational_framing"

    # 11. Multiple clauses with contrast/condition
    if _MULTIPLE_CLAUSES_RE.search(text):
        return True, "multi_clause"

    return False, ""


# ---------------------------------------------------------------------------
# Main extractor (Iteration 1: LLM-first)
# ---------------------------------------------------------------------------


def _run_llm_with_reflection(provider, transcript, api_key, base_url, model, timeout):
    """
    Runs the LLM extraction with a self-correction/reflection loop (max 3 attempts).
    If Pydantic validation or custom heuristics fail, it sends the errors back to the LLM.
    """
    max_attempts = 3
    reflection_context = ""
    last_raw = None
    
    for attempt in range(max_attempts):
        current_transcript = transcript
        if reflection_context:
            current_transcript = transcript + f"\n\n[SYSTEM NOTICE: Your previous JSON output had the following errors. Please correct them in your new output:\n{reflection_context}]"
            
        try:
            if provider == "gemini":
                raw = _extract_with_llm(current_transcript, api_key, model, timeout)
            elif provider == "ollama":
                raw = _extract_with_ollama(current_transcript, base_url, model, timeout)
            elif provider in ("omniroute", "openai"):
                raw = _extract_with_openai_compatible(current_transcript, base_url, api_key, model, timeout)
            else:
                raise RuntimeError(f"Unexpected provider: {provider}")
                
            last_raw = raw
            
            # Run heuristic and schema validations
            validation_errors = []
            
            # Heuristic 1: Suspicious talent (non-human words)
            if _has_suspicious_talent(raw):
                validation_errors.append("You placed abstract concepts, vibes, or genres into 'requested_talent'. 'requested_talent' must ONLY contain human names (e.g., 'Tom Cruise'). Move abstract concepts to 'semantic_intent' or 'content_preferences'.")
            
            # Heuristic 2: Pydantic parsing
            _, p_errors, _, _, _ = _validate_extraction(raw)
            if p_errors:
                validation_errors.extend(p_errors)
                
            if not validation_errors:
                if attempt > 0:
                    logger.info("LLM Self-Correction successful", attempts=attempt+1)
                return raw
                
            # If we have errors, build reflection context for the next loop
            reflection_context = "\n".join(f"- {e}" for e in validation_errors)
            logger.warning("LLM Reflection triggered", attempt=attempt+1, errors=validation_errors)
            
        except Exception as exc:
            # If the API call itself crashes (e.g. 400 Bad Request, timeout), we shouldn't retry with reflection, 
            # because it's an infrastructure error, not a JSON schema error.
            if "invalid JSON" in str(exc):
                reflection_context = f"- You returned invalid JSON. Make sure you output ONLY valid JSON without markdown fences.\nError: {exc}"
                logger.warning("LLM Reflection triggered (Invalid JSON)", attempt=attempt+1)
            else:
                raise exc
                
    logger.warning("LLM failed to self-correct after max attempts", errors=reflection_context)
    # If we exhaust retries, return the last raw output and let the main engine fallback catch the validation errors
    if last_raw:
        return last_raw
    raise RuntimeError(f"LLM extraction failed after {max_attempts} reflection attempts: {reflection_context}")

class BuyerIntelligenceExtractor:

    """
    Stage 1 — Buyer Intelligence Extractor.

    Iteration 1 architecture: LLM-first.
    - LLM is the primary semantic interpreter for all transcripts.
    - Rule-based extractor is kept as an emergency fallback only.

    This class is stateless — one instance can serve multiple concurrent requests.
    """

    def __init__(
        self,
        provider: str = "rule_based",
        api_key: str = "",
        base_url: str = "",
        model: str = "gemini-1.5-flash",
        timeout: int = 15,
        llm_first: bool = True,
    ):
        self._provider = provider
        self._api_key = api_key or ""
        self._base_url = base_url or ""
        self._model = model
        self._timeout = timeout
        self._llm_first = llm_first

        # Backward compatibility: if gemini selected but no key → rule_based
        if self._provider == "gemini" and not self._api_key:
            self._provider = "rule_based"

        logger.info(
            "BuyerIntelligenceExtractor initialized",
            provider=self._provider,
            model=model if self._provider != "rule_based" else "n/a",
            llm_first=self._llm_first and self._provider != "rule_based",
        )

    def extract(
        self,
        transcript: str,
        conversation_id: Optional[str] = None,
        buyer_account_id: Optional[int] = None,
        buyer_history: Optional[dict] = None,
        escalation_enabled: bool = True,
        confidence_threshold: float = 0.50,
    ) -> BriefExtractionResult:
        """
        Convert a transcript into a validated BriefExtractionResult.

        Iteration 1 — LLM-first flow:
          1. If LLM is configured AND llm_first=True:
             → Call LLM directly (skip rule-based as primary).
             → If LLM fails: fall back to rule-based; record llm_attempted=True.
          2. Legacy hybrid mode (llm_first=False OR LLM not configured):
             → Run rule-based first.
             → If escalation triggers: call LLM.
             → If LLM fails: keep rule-based result.

        Diagnostics:
          - extraction_mode is ALWAYS accurate.
          - extraction_provider and extraction_model reflect what actually produced the brief.
          - llm_attempted=True if LLM was called (regardless of success/failure).
          - llm_fallback_reason is set if LLM was called but failed.
        """
        if not transcript or len(transcript.strip()) < 5:
            return BriefExtractionResult(
                extraction_id=uuid4(),
                conversation_id=conversation_id,
                buyer_account_id=buyer_account_id,
                structured_brief=None,
                extraction_mode=ExtractionMode.RULE_BASED,
                extraction_model=None,
                extraction_provider=None,
                raw_transcript=transcript or "",
                raw_llm_output=None,
                extracted_at=datetime.utcnow(),
                extraction_latency_ms=0,
                overall_confidence=0.0,
                field_confidence={},
                validation_errors=["Transcript is empty or too short (minimum 5 characters)"],
            )

        t0 = time.perf_counter()

        has_llm = self._provider in ("gemini", "ollama", "omniroute", "openai")
        use_llm_first = self._llm_first and has_llm

        llm_attempted = False
        escalation_reason: Optional[str] = None
        llm_fallback_reason: Optional[str] = None
        raw_output: Optional[str] = None
        mode: ExtractionMode
        extraction_model: Optional[str] = None

        # -----------------------------------------------------------------------
        # ITERATION 1: LLM-FIRST PATH
        # -----------------------------------------------------------------------
        if use_llm_first:
            llm_attempted = True
            logger.info(
                "Buyer Intelligence: LLM-first extraction",
                provider=self._provider,
                model=self._model,
            )

            try:
                raw = _run_llm_with_reflection(self._provider, transcript, self._api_key, self._base_url, self._model, self._timeout)
                raw_output = raw.pop("_raw_output", None)
                logger.info(f"{self._provider.title()} LLM extraction complete", model=self._model)

                mode = ExtractionMode.LLM
                extraction_model = self._model

            except Exception as exc:
                # LLM failed — fall back to rule-based but be completely honest about it
                logger.warning(
                    "LLM-first extraction failed — falling back to rule-based (emergency fallback)",
                    provider=self._provider,
                    model=self._model,
                    error=str(exc),
                )
                llm_fallback_reason = f"{self._provider}_unavailable: {type(exc).__name__}: {exc}"
                raw = _extract_rule_based(transcript)
                mode = ExtractionMode.RULE_BASED_FALLBACK
                extraction_model = None
                raw_output = None

        # -----------------------------------------------------------------------
        # LEGACY HYBRID PATH (llm_first=False or LLM not configured)
        # -----------------------------------------------------------------------
        else:
            # Step 1: Always run rule-based first
            raw_rule = _extract_rule_based(transcript)
            logger.info("Rule-based extraction complete (hybrid mode)")

            # Step 2: Check if LLM escalation is needed
            should_escalate, escalation_reason_raw = _needs_llm_escalation(
                raw_rule, transcript, confidence_threshold
            )

            if escalation_enabled and has_llm and should_escalate:
                escalation_reason = escalation_reason_raw
                llm_attempted = True

                logger.info(
                    "LLM escalation triggered (hybrid mode)",
                    reason=escalation_reason,
                    provider=self._provider,
                    model=self._model,
                )

                try:
                    if self._provider in ("gemini", "ollama", "omniroute", "openai"):
                        raw = _run_llm_with_reflection(self._provider, transcript, self._api_key, self._base_url, self._model, self._timeout)
                        raw_output = raw.pop("_raw_output", None)
                    else:
                        raw = raw_rule

                    mode = ExtractionMode.RULE_BASED_FALLBACK  # Legacy hybrid: called as escalation
                    extraction_model = self._model

                except Exception as exc:
                    logger.warning(
                        "LLM escalation failed — keeping rule-based extraction",
                        provider=self._provider,
                        error=str(exc),
                    )
                    llm_fallback_reason = f"{self._provider}_unavailable: {type(exc).__name__}"
                    raw = raw_rule
                    mode = ExtractionMode.RULE_BASED
                    extraction_model = None
                    raw_output = None

            else:
                # No escalation — pure rule-based
                raw = raw_rule
                mode = ExtractionMode.RULE_BASED
                extraction_model = None
                if not should_escalate:
                    logger.debug("Rule-based extraction sufficient (no escalation needed)")
                elif not has_llm:
                    logger.debug("LLM not configured — using rule-based result")

        # -----------------------------------------------------------------------
        # Step: Validate (critical gate — always runs regardless of path taken)
        # -----------------------------------------------------------------------
        brief, errors, unresolved, optional_missing, provenance = _validate_extraction(raw)

        # -----------------------------------------------------------------------
        # Step: Confidence
        # -----------------------------------------------------------------------
        confidence_scores = raw.get("_confidence", {})
        if isinstance(raw.get("confidence"), (int, float)):
            overall_confidence = float(raw["confidence"])
        else:
            if confidence_scores:
                overall_confidence = sum(confidence_scores.values()) / len(confidence_scores)
            else:
                overall_confidence = 0.5 if brief else 0.0

        # -----------------------------------------------------------------------
        # Step: Pivot detection
        # -----------------------------------------------------------------------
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
            extraction_model=extraction_model,
            extraction_provider=self._provider if llm_attempted and mode == ExtractionMode.LLM else (
                self._provider if llm_attempted else None
            ),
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
            llm_attempted=llm_attempted,
            escalation_reason=escalation_reason if (llm_attempted and not use_llm_first) else None,
            llm_fallback_reason=llm_fallback_reason,
        )

        logger.info(
            "Buyer Intelligence extraction complete",
            conversation_id=conversation_id,
            mode=mode.value,
            provider=self._provider,
            llm_attempted=llm_attempted,
            llm_first=use_llm_first,
            llm_fallback_reason=llm_fallback_reason,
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
            api_key=settings.omniroute_api_key or settings.openai_api_key or settings.gemini_api_key or "",
            base_url=settings.llm_base_url,
            model=settings.llm_model if settings.llm_provider in ("ollama", "omniroute", "openai") else settings.buyer_intelligence_model,
            timeout=settings.buyer_intelligence_timeout_seconds,
            llm_first=settings.llm_first_extraction,
        )
    return _extractor
