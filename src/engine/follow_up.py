"""
Follow-up Query Merging.
"""
from __future__ import annotations
import json
from typing import Optional
import structlog
from src.engine.brief import StructuredBrief

logger = structlog.get_logger()

_FOLLOWUP_PROMPT = (
    "You are a Buyer Intelligence system for a B2B content licensing company.\n"
    "\nPREVIOUS BRIEF:\n{previous_brief_json}\n"
    "\nThe user now says:\n\"{followup_text}\"\n"
    "\nReturn an UPDATED structured brief JSON.\n"
    "RULE: PRESERVE all fields from the previous brief UNLESS the user explicitly modifies, removes, or overrides them.\n"
    "Apply only the changes the user explicitly states. Use null to clear a field.\n"
    "\nEXAMPLES:\n"
    "- Salman Khan instead -> requested_talent=[Salman Khan]\n"
    "- Make that Telugu -> language=Telugu, keep genres/territory/year\n"
    "- Remove budget -> budget_max=null\n"
    "- But less violent -> add to negative_preferences, keep rest\n"
    "\nReturn ONLY valid JSON. JSON output only:"
)


def _previous_brief_to_dict(brief: StructuredBrief) -> dict:
    d = brief.model_dump(mode="json", exclude_none=True)
    d.pop("provenance", None)
    d.pop("max_titles", None)
    return d


def merge_follow_up(
    previous_brief: StructuredBrief,
    follow_up_text: str,
    ollama_base_url: str,
    ollama_model: str,
    timeout: int = 30,
) -> tuple[StructuredBrief, str]:
    """
    Merge a follow-up query with a previous StructuredBrief using the LLM.

    Returns (updated_brief, merge_mode):
      - 'llm_merge'  -- LLM successfully updated the brief
      - 'rule_noop'  -- LLM unavailable or merge failed; previous brief returned unchanged
    """
    if previous_brief is None:
        raise ValueError("previous_brief cannot be None for follow-up merging")

    if not follow_up_text or len(follow_up_text.strip()) < 3:
        logger.warning("Follow-up text too short - returning previous brief unchanged")
        return previous_brief, "rule_noop"

    prev_dict = _previous_brief_to_dict(previous_brief)
    prev_json = json.dumps(prev_dict, indent=2)
    prompt = _FOLLOWUP_PROMPT.format(
        previous_brief_json=prev_json,
        followup_text=follow_up_text.strip(),
    )

    try:
        import requests
        slash = "/"
        url = ollama_base_url.rstrip(slash) + "/api/generate"
        payload = {
            "model": ollama_model,
            "prompt": prompt,
            "format": "json",
            "stream": False,
            "options": {"temperature": 0.0, "num_predict": 2048},
        }
        response = requests.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
        data = response.json()
        raw_text = data.get("response", "").strip()
        parsed = json.loads(raw_text)

        # Merge: start from previous brief, overlay LLM deltas
        merged = dict(prev_dict)
        for k, v in parsed.items():
            if k.startswith("_") or k == "confidence":
                continue
            if v is None:
                # Explicit null = user wants to clear this field
                merged[k] = None
            elif v != "" and v != [] and v != {}:
                merged[k] = v

        from src.engine.buyer_intelligence import _validate_extraction
        brief_out, errors, _unresolved, _optional, _prov = _validate_extraction(merged)

        if errors or brief_out is None:
            logger.warning("Follow-up merge validation failed - returning previous brief", errors=errors)
            return previous_brief, "rule_noop"

        logger.info("Follow-up merge complete", mode="llm_merge", model=ollama_model)
        return brief_out, "llm_merge"

    except Exception as exc:
        logger.warning("Follow-up LLM merge failed - using previous brief", error=str(exc))
        return previous_brief, "rule_noop"
