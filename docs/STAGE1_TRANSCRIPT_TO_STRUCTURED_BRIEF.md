# Stage 1: Buyer Transcript to Structured Brief

## 1. Stage 1 Architecture

The recommendation engine implements a strict separation of concerns between extraction (Stage 1) and recommendation (Stages 2-6). 

`mermaid
graph TD
    A[Buyer/Seller Transcript] -->|LLM Extraction| B[StructuredBrief JSON]
    B -->|Pydantic & Heuristics| C[Validated StructuredBrief]
    C -->|Core Engine Pipeline| D[Rights & Semantic Filtering]
    D --> E[Recommendation Slate]
`

The LLM is strictly an **intent extractor**. It is *not* a recommendation engine. It translates natural language into the StructuredBrief Pydantic model contract, mapping fuzzy commercial signals (budget, talent, genres, exclusivity) into exact taxonomy fields, while preserving thematic intent in free-text fields.

## 2. Extraction Rules (Prompt Contract)

The prompt enforces several crucial rules to maintain engine integrity:

- **Buyer Intent is Authoritative**: Only explicit buyer statements define requirements. Seller suggestions are ignored unless explicitly accepted by the buyer.
- **No Invented Defaults (Unknown vs False)**: If a commercial term is missing, the LLM omits the key. The pipeline safely applies Pydantic defaults (e.g. False for undle_intent). 
- **Hard Requirements vs Preferences**: Soft preferences ("I'd like something like...") are channeled to content_preferences or semantic_intent rather than hard taxonomy gates like genres which could over-filter the catalog.
- **Semantic Intent**: Abstract concepts (e.g. "mind-bending") are preserved as textual vectors, NOT hallucinated into equested_talent or invented genres.
- **Talent Extraction**: Strictly limited to actual human names. Defaults to an ALL match type unless an ANY ("X or Y") relationship is specified.
- **Negative Preferences**: Exclusions are only recorded when a buyer definitively rejects a concept, preventing mild hesitation from acting as a hard genre block.

## 3. StructuredBrief Field Semantics & Normalization

Key mappings and downstream behaviors:

| Field | LLM Contract | Pipeline Consumer Behavior |
|-------|-------------|---------------------------|
| 	erritory, platform | Standard ISO/Taxonomy | Hard rights gate (RightsUnit). Falls back to UNVERIFIED_DISCOVERY if null. |
| genres | Exact taxonomy only | Pre-filters rights; drives Jaccard overlap scoring. |
| equested_talent | Human names only | Hard gate (	alent_eligible) via exact roster matching. |
| udget_max, udget_type | Numeric + Enum | Hard gate if udget_type = HARD_CAP. Soft penalty if SOFT_TARGET. |
| semantic_intent, content_preferences | Free-text themes | Concatenated into text query for embed_brief vector search. |
| similarity_titles | Reference titles | Blends vector representation of these exact movies 50/50 with text vector. |
| uture_availability_ok | Boolean | If True, bypasses rights failures for titles available in the future. |
| undle_intent | Boolean | Routes construction to strategic value-function optimizer instead of greedy rank. |

## 4. Unknown/Omitted/Null Semantics

Missing data is represented by omitting the JSON key or setting it to 
ull. The LLM does NOT guess.
- Optional strings/floats (udget_max, 	erritory) become None.
- Lists (genres, equested_talent) become [].
- Booleans (undle_intent, uture_availability_ok) default to False. The LLM only specifies True when explicitly invoked by the buyer.

## 5. Provenance Tracking

StructuredBrief.provenance tracks the source of truth for each field (explicit, inferred, or unknown). Fields extracted by the LLM are initially mapped by the prompt. If the API endpoint explicitly overrides a field (e.g., UI toggle for include_buyer_history), the provenance is overwritten to BriefFieldSource.EXPLICIT.

## 6. Validation and Error Handling

1. **Schema Check**: Pydantic strictly validates all data types and enums.
2. **LLM Self-Correction (Reflection)**: If Pydantic fails, or if a custom heuristic trips (e.g. _has_suspicious_talent detecting abstract words in the talent array), the engine intercepts the error, builds a contextual critique ([SYSTEM NOTICE: Your previous JSON output had the following errors...]), and re-prompts the LLM up to 3 times to correct its output without crashing the pipeline.

## 7. Test Methodology & Results

Testing is executed in two layers:
1. **Contract/Schema Mocks (	est_stage1_llm_contract.py)**: Deterministic testing using unittest.mock to simulate LLM JSON payloads. Ensures that the normalization logic handles empty lists, omitted booleans, and correct datatype coercion. (Passed: 6/6 tests).
2. **End-to-End Integration (un_test2.py)**: A live run of the full pipeline (API -> Omniroute LLM -> Engine -> Slate). Verified that the updated prompt prevents talent hallucination ("mind-bending") and properly scores candidate titles based on the LLM's structured breakdown. (Result: Slate size 10; successfully filtered out horror).
