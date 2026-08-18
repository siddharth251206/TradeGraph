# Real Data Ingestion Contract

> **Version:** 1.0  
> **Status:** APPROVED — governs the ingestion of the final real dataset  
> **Date:** 2026-08-17  
> **Source audit:** `docs/real_data_audit.md`

This document is the authoritative specification for transforming the files in `/data` into the recommendation engine's databases. Every claim the engine makes after ingestion must be traceable to a row in this contract.

---

## 1. Authoritative Source Files

| ID | File | Authority | Records |
|----|------|-----------|---------|
| F1 | `1. Title Master.csv` | Authoritative | 30 titles |
| F2 | `2. X Rights Registry.csv` | Authoritative | 258 rights grants |
| F3 | `3. X Deal History .csv` | Authoritative | 382 deals |
| F4 | `4. Content Performance.csv` | Authoritative | 30 records |
| F5 | `5. Summary by Title.csv` | Validation/Derived only — not ingested as primary source |
| F6 | `6. content analysis.csv` | Authoritative | 30 records |
| F7 | `7. Demand Signals.csv` | Authoritative | 28 demand records (T08, T20 = N/A) |
| — | `2. Rights Registery Actual Head.csv` | Schema reference ONLY — NOT ingested |
| — | `3. Deal History Actual Headers.csv` | Schema reference ONLY — NOT ingested |

---

## 2. Universal Join-Key Rules

### Rule J-1: Title ID is the canonical cross-file join key
- The string identifiers T01–T30 from F1 are the ONLY join key across all files.
- All ingestion steps must resolve Title ID → internal DB `titles.id` via a lookup map built during F1 ingestion.
- **Title name matching is FORBIDDEN as a join mechanism when Title ID is available.**

### Rule J-2: Hard failure on broken foreign keys
- If any record in F2, F3, F4, F6, or F7 references a Title ID not found in the T01→DB-id map, the ingestion MUST fail with an explicit error identifying the broken record.
- No silent skipping of records.

### Rule J-3: Title ID preserved in DB
- The T01–T30 string key is stored in `titles_source_map` table:
  - `source = "dataset_title_id"`
  - `external_id = "T01"` (etc.)
  - `confidence = 1.0`
- This makes the join key queryable after ingestion.

---

## 3. Target Database Mapping

### 3.1 F1 → `titles` table (Recommendation Engine DB)

| Source Column | Source File | DB Column | Transformation | Provenance Stored |
|---------------|-------------|-----------|----------------|-------------------|
| Title Name | F1 | `title`, `crm_title_name` | Direct | F1:Title Name |
| Release Year | F1 | `release_year` | Strip commas, cast to int ("2,024" → 2024) | F1:Release Year |
| Language(s) | F1 | `original_language` | Take primary language code: "Telugu (multi)" → "te", "Hindi/Telugu" → "hi", "Kannada (multi)" → "kn", "Tamil (multi)" → "ta", "Hindi" → "hi". See §6 Language Map. | F1:Language(s) |
| Genre | F1 | `genres` (JSONB array) | Split on "/" and ",": "Sci-Fi/Mythological" → ["Sci-Fi","Mythological"]; "Action" → ["Action"]. Normalize to lowercase for matching. | F1:Genre |
| Director | F1 | `director_names` (JSONB array) | Split on ",", strip whitespace | F1:Director |
| Lead Cast | F1 | `cast_names` (JSONB array) | Split on ",", strip whitespace | F1:Lead Cast |
| Reported Budget (₹ Cr) | F1 | `source_metadata` JSONB | Stored in supplementary JSONB — not a DB column. See §3.7. | F1:Reported Budget |
| Reported Box Office (₹ Cr) | F1 | `source_metadata` JSONB | Same — supplementary JSONB. | F1:Reported Box Office |
| Censor Class | F1 | `source_metadata` JSONB | Same — supplementary JSONB. | F1:Censor Class |
| Title ID (T01-T30) | F1 | `titles_source_map.external_id` | Insert into `titles_source_map` (source="dataset_title_id") | F1:Title ID |

**Fixed values (not in source, required by schema):**
- `content_type = "movie"` (all 30 titles are movies)
- `status = "active"`
- `star_power_global = 0.5` (NEUTRAL — no pre-computed score available; see §5.D)

**Embedding source text (F6 priority):**
- Primary: `6. content analysis.csv` → `movies analysis` column (rich narrative text, 1000-3000 words)
- Fallback: Synthesize from F1: `"{title} ({release_year}) — {genre} — directed by {director} starring {lead_cast}"`
- The embedding text used per title is recorded in `source_metadata.embedding_source`.

> [!IMPORTANT]
> **T08 (Dhurandhar 2, 2026) and T20 (AA22xA6, 2027) are unreleased titles.**
> They are ingested with `status = "active"` but their `source_metadata` includes `"unreleased": true`.
> The engine may treat these as lower-confidence candidates; the explainer must not claim box office or performance data for them.

---

### 3.2 F2 → `contracts` table (CRM DB) + `rights_records` table (Engine DB)

#### 3.2.1 F2 Column Mapping to CRM `contracts`

| F2 Column | CRM Column | Classification | Transformation |
|-----------|------------|----------------|----------------|
| `Rights ID` (RR-0001…) | `contract_no` | RENAMED | Direct (use as-is) |
| *(synthetic)* | `contract_name` | NOT AVAILABLE | Synthesize: "{Title Name} — {Territory} — {Platform}" |
| *(all are active grants)* | `contract_status` | NOT AVAILABLE | Hardcoded `"Active"` — **all X records represent confirmed/estimated active grants** |
| *(none)* | `wbs_code` | NOT AVAILABLE | NULL |
| *(none)* | `reference_key` | NOT AVAILABLE | NULL |
| `Title Name` | `title_name` | DIRECT MATCH | Direct |
| *(movies only)* | `from_episode` | NOT AVAILABLE | NULL |
| *(movies only)* | `to_episode` | NOT AVAILABLE | NULL |
| *(all movies)* | `title_type` | NOT AVAILABLE | Hardcoded `"Movie"` |
| *(derive from F1)* | `genre` | NOT AVAILABLE | Joined from F1 via Title ID |
| *(derive from F1)* | `release_date` | NOT AVAILABLE | Use Jan 1 of release_year as approximation. Stored as "approximate". |
| *(derive from F1)* | `master_language` | NOT AVAILABLE | Joined from F1 via Title ID |
| *(none)* | `agreement_date` | NOT AVAILABLE | NULL |
| `Platform / Rights Type` | `rights` | RENAMED | See §6 Platform Map |
| `Territory` | `countries` | RENAMED | See §6 Territory Map (region name → comma-sep country codes) |
| *(none)* | `subtitles` | NOT AVAILABLE | NULL |
| *(none)* | `dubbing` | NOT AVAILABLE | NULL |
| `Duration (yrs)` | `rights_from` / `rights_to` | **TRANSFORM REQUIRED — SEE §4.1** | See §4.1 — CRITICAL constraint |
| `Exclusivity` | `exclusivity` | DIRECT MATCH | Direct |
| *(none)* | `sublicencing` | NOT AVAILABLE | NULL |
| *(none)* | `restriction` | NOT AVAILABLE | NULL |
| *(none)* | `is_multiple_runs` | NOT AVAILABLE | NULL |
| *(none)* | `total_run` | NOT AVAILABLE | NULL |
| `Price (₹ Cr)` | `total_amount` | RENAMED + TRANSFORM | Multiply by 10,000,000 to convert Crores → base INR. NULL if blank. |
| *(implicit)* | `currency_name` | NOT AVAILABLE | `"INR"` if price is non-NULL, else NULL |
| *(none)* | `ipr` | NOT AVAILABLE | NULL |

#### 3.2.2 Extra F2 columns — preserved in `source_metadata` JSONB

The following F2 columns have **no CRM schema destination** and must NOT be discarded:

| F2 Column | Stored As | Purpose |
|-----------|-----------|---------|
| `Title ID` | `source_metadata.title_id` | Join key traceability |
| `Window` | `source_metadata.window_type` | Licensing window type ("Pay-0", "Pay-1 Digital", etc.) |
| `Holdback (days)` | `source_metadata.holdback_days` | Rights holdback period |
| `Buyer / Licensee` | `source_metadata.buyer_licensee` | Named buyer for this grant |
| `Data Type` | `source_metadata.data_provenance` | "Confirmed - Public" or "Estimated - Industry Benchmark" |

> [!WARNING]
> The `source_metadata` JSONB column does not currently exist on `CRMContract`. The ingestion script will use the existing CRM `contracts` table. Since the CRM DB is supposed to be the real production schema, adding columns there is out of scope. Instead, these fields will be stored in the **Engine DB's `RightsRecord.resolution_reason`** field as structured JSON metadata, and also written to the `TitleSourceMap` supplementary records.

---

### 3.3 F3 → `deals` table (CRM DB)

#### 3.3.1 F3 Column Mapping to CRM `deals`

| F3 Column | CRM Column | Classification | Transformation |
|-----------|------------|----------------|----------------|
| `Deal ID` | `deal_no` | RENAMED | Direct |
| `Deal Year` | `deal_date` | RENAMED + TRANSFORM | Set to Jan 1 of deal year: 2024 → 2024-01-01. Stored with note that only year is known. |
| `Territory` | `territory_name` | RENAMED | Direct (human-readable region name as-is; normalization done at Engine level) |
| `Buyer / Platform` | `client` | RENAMED + AMBIGUOUS | Store full string in `client`; attempt to split on "," if multiple parties. |
| `Buyer / Platform` | `channel_name` | AMBIGUOUS | Store platform portion (after split) or same as client. |
| `Deal / Rights Type` | `rights` | RENAMED | Direct (rich type string, e.g. "OTT - Hindi version") |
| `Price (₹ Cr)` | `total_amount` | RENAMED + TRANSFORM | Multiply by 10,000,000 for base INR. |
| *(implicit)* | `currency` | NOT AVAILABLE | `"INR"` if price non-NULL |
| `Title Name` | `title` | RENAMED | Direct |
| `Status / Notes` | `remarks` | RENAMED | Direct (free text) |
| *(none)* | `mode_of_payments` | NOT AVAILABLE | NULL |
| *(none)* | `created_by` | NOT AVAILABLE | NULL |
| *(none)* | `created_date` | NOT AVAILABLE | NULL |
| *(derive from F1)* | `language_name` | NOT AVAILABLE | Joined from F1 via Title ID |
| *(movies)* | `from_eps` / `to_eps` | NOT AVAILABLE | NULL |
| *(none)* | `rate_per_episode` | NOT AVAILABLE | NULL |
| *(none)* | `additional_charges` | NOT AVAILABLE | NULL |
| *(none)* | `total_duration` | NOT AVAILABLE | NULL |
| *(none)* | `no_of_telecast` | NOT AVAILABLE | NULL |
| *(none)* | `exclusivity` | NOT AVAILABLE | NULL |
| *(none)* | `rights_from` / `rights_to` | NOT AVAILABLE | NULL |
| *(none)* | `countries` | NOT AVAILABLE | NULL (territory name stored in `territory_name`) |
| *(none)* | `subtitles` / `dubbing` | NOT AVAILABLE | NULL |
| *(none)* | `sales_executive` | NOT AVAILABLE | NULL |
| *(none)* | `pending_with` | NOT AVAILABLE | NULL |

#### 3.3.2 Extra F3 columns — preserved in supplementary records

| F3 Column | Stored Where | Purpose |
|-----------|-------------|---------|
| `Title ID` | `TitleSourceMap` lookup | Join key traceability |
| `Data Type` | `remarks` field (appended) | Provenance: "Confirmed - Public" vs "Estimated" |
| `Source` | `remarks` field (appended) | Citation for the deal value |

---

### 3.4 F7 → `demand_features` table (Engine DB)

#### 3.4.1 Mapping

| F7 Column | DB Target | Classification | Transformation |
|-----------|-----------|----------------|----------------|
| `Title ID` | `demand_features.title_id` | Join via T-map | Resolve T01→DB-id |
| `Demand Signal Score (0-100)` | `composite_demand_score` | TRANSFORM | Divide by 100 → 0.0-1.0 |
| `Pre-Release Buzz (0-100)` | Written as `DemandSignal` row | TRANSFORM | source="pre_release_buzz", metric="search_interest", value=raw/100 |
| `Social Media Buzz Intensity` | Written as `DemandSignal` row | TRANSFORM | source="social_media", value via categorical map: Very High=0.9, High=0.7, Medium=0.5, Low=0.3, N/A=NULL |
| `OTT / Streaming Pull` | Written as `DemandSignal` row | TRANSFORM | source="ott_pull", value via categorical map: Very High=0.9, High=0.7, Medium-High=0.65, Medium=0.5, Moderate=0.45, N/A=NULL |

#### 3.4.2 Territory Provenance — CRITICAL

> [!CAUTION]
> **The `demand_features` table requires `(title_id, territory_code, computed_date)` as its composite primary key.**
>
> F7 provides GLOBAL demand signals with NO territory breakdown.
>
> **This data MUST NOT be stored as territory-specific demand (e.g. "AE demand = 0.92").**
>
> **Ingestion approach:**
> - `territory_code = "GLOBAL"` — a special sentinel value meaning "no territory breakdown available"
> - `data_completeness = 0.3` — reflects that we have a global score but no territorial granularity
> - `confidence = 0.5` — reduced confidence due to global-only nature
>
> **Engine behavior after ingestion:**
> - Stage 4 (Demand Intelligence) will find `territory_code = "GLOBAL"` when querying for a specific territory.
> - It MUST fall back to the global score with an explicit fallback label: `"Global demand signal (no territory-specific data available)"`
> - It MUST NOT relabel this as "AE demand" or any territory-specific claim.

#### 3.4.3 T08 and T20

- T08 (Dhurandhar 2) and T20 (AA22xA6): Demand Signals file explicitly marks these as N/A.
- **No demand record is created for these titles.** The engine will return neutral=0.5 with reason "No demand data — title unreleased at time of data collection."

#### 3.4.4 `computed_date`

- Set to the ingestion date. This makes the data age = 0 days at ingestion time.
- The freshness decay model (§ demand_features.py) applies: data becomes stale after 30 days and decays to neutral.
- The engine should re-ingest or re-score demand signals periodically.

---

### 3.5 F4 → `source_metadata` JSONB (supplementary — NOT demand)

> [!IMPORTANT]
> **Content Performance (F4) is POST-RELEASE consumption/commercial data, NOT pre-release demand signals.**
> It is semantically incompatible with the `DemandSignal` / `DemandFeature` model which represents pre-release buying intent.
>
> F4 data is stored as supplementary metadata in `titles.source_metadata` JSONB under key `"content_performance"`. It is NOT fed into any scoring pipeline stage.

Fields stored per title in `source_metadata.content_performance`:
- `tv_premiere_viewers`, `tv_premiere_data_type`
- `est_ott_streams_90d`, `streams_data_type`
- `completion_rate`
- `sub_acquisition_lift_pct`
- `ad_yield_inr_cpm`
- `top_markets: [market1, market2, market3, market4]`
- `age_demographic`, `gender_demographic`, `city_tier_skew`

---

### 3.6 F6 → Embedding Source + `source_metadata` (supplementary)

The `movies analysis` column from F6 is used as the **primary embedding source text** for each title. This is stored as:
- The embedding vector computed from this text is stored in `titles.embedding_json`
- `source_metadata.embedding_source = "content_analysis"` (or `"synthesized"` for fallback)
- `source_metadata.content_analysis` stores all F6 fields: story arc type, conflict category, emotional valence, cultural transferability scores, similarity anchors, strategic conclusion.

---

### 3.7 Supplementary `source_metadata` JSONB Structure

A `source_metadata` JSONB column will be added to the `titles` table via migration to store all valuable fields that have no direct schema mapping:

```json
{
  "title_id": "T01",
  "embedding_source": "content_analysis",
  "reported_budget_inr_cr": 600,
  "reported_box_office_inr_cr": 1050,
  "censor_class": "U/A",
  "unreleased": false,
  "content_performance": { ... },
  "content_analysis": {
    "story_arc_type": "...",
    "conflict_category": "...",
    "emotional_valence": "...",
    "ct_india": 92,
    "ct_gcc": 70,
    "ct_sea": 75,
    "ct_western_europe": 40,
    "ct_average": 69.3,
    "similarity_anchors": ["Baahubali 2", "RRR", "2.0"],
    "strategic_conclusion": "..."
  }
}
```

---

## 4. Critical Constraints

### 4.1 Rights Window Dates — Temporal Validity

> [!CAUTION]
> **The X Rights Registry does NOT contain explicit `Rights From` / `Rights To` dates.**
>
> The existing `RightsRecord` model requires `window_start` and `window_end` for temporal validity determination. Without these, the engine CANNOT confirm that a right is currently AVAILABLE vs EXPIRED vs FUTURE.
>
> **Business rule documented in architecture:** The rights_sync.py module requires explicit CRM dates to determine `resolution_state`. There is NO documented business rule that authorizes synthesizing window dates from release year + duration.
>
> **Therefore:**
> - `window_start = NULL`
> - `window_end = NULL`
> - `resolution_state = "AVAILABLE"` — **ONLY because the X Registry represents confirmed/estimated grants that are described in present tense as active licensing markets**
> - `resolution_reason` = `"Temporal window unknown: X Rights Registry does not provide explicit Rights From/Rights To dates. Duration (yrs) preserved in source_metadata. Resolution state set to AVAILABLE based on present-tense grant description in source data. Engine cannot confirm temporal clearance; treat as indicative only."`
>
> **The engine's explainer MUST NOT say "Rights confirmed: available in [territory]" for these records.**
> The correct explanation template is: **"Rights grant on record for [territory]/[platform]. Temporal clearance cannot be verified from available data."**

### 4.2 Demand Territory Fabrication — Forbidden

- **NEVER** store a global demand score under a specific territory code (AE, IN, GB, etc.).
- The `territory_code = "GLOBAL"` sentinel is the only permitted territory for F7-derived demand records.
- Stage 4 must be updated to recognize "GLOBAL" as a fallback value and label it accordingly in explanations.

### 4.3 Buyer Fit — Cold Start

- **No buyer profile/history data exists in the real dataset.**
- `buyer_fit` score = 0.5 (neutral) for all recommendations.
- Explanation: `"Buyer history unavailable — buyer fit scored as neutral."`
- `profile_mode = "cold_start"` on all `RecommendationRequest` records.
- **Do NOT derive buyer profiles from deal history.** The X Deal History contains historical licensee names (Netflix, Amazon Prime Video, etc.) — these are content buyers/platforms, not the users of the recommendation system.

### 4.4 Pricing / Commercial Fit

- Historical deal prices (F2, F3) are HISTORICAL transaction values, NOT current asking prices.
- They can inform the `budget_fit` score ONLY as a reference benchmark range, not as current pricing.
- Store in `source_metadata` with label `"historical_deal_price_inr"`.
- The budget_fit scoring model uses `budget_max` from the buyer brief vs this historical range as a rough compatibility signal.
- The explainer must label this as `"Historical deal price benchmark"` not `"Current price"`.

---

## 5. Fallback Behavior by Factor

| Factor | Data Available | Fallback Value | Explanation Text |
|--------|---------------|----------------|-----------------|
| `semantic_match` | REAL (F6 analysis text embeddings) | N/A | Cosine similarity vs query embedding |
| `genre_match` | REAL (F1 genres) | N/A | Overlap ratio |
| `language_match` | REAL (F1 language) | N/A | Match/no-match |
| `demand_velocity` | PARTIAL (global only) | 0.5 if no GLOBAL record | "Global demand signal (no territory-specific data available)" |
| `budget_fit` | PARTIAL (historical prices) | 0.5 if no price data | "Historical deal price benchmark — not current pricing" |
| `star_power` | NEUTRAL | 0.5 | "Star power not pre-scored for this dataset" |
| `asset_readiness` | NEUTRAL | 0.5 | "Subtitle/dubbing availability not in source data" |
| `buyer_fit` | COLD START | 0.5 | "Buyer history unavailable — cold start" |
| `rights_eligibility` | INDICATIVE (no dates) | AVAILABLE (with caveat) | "Rights grant on record. Temporal clearance unverified." |

---

## 6. Reference Maps

### 6.1 Territory Name → Country Codes (F2/F3)

| X Territory Name | Engine Territory Codes |
|-----------------|----------------------|
| India (Domestic) | IN |
| USA/Canada (NRI) | US, CA |
| UK (NRI) | GB |
| Middle East/GCC | AE, SA, KW, BH, QA, OM |
| SEA (Singapore/Malaysia) | SG, MY |
| Rest of World (Digital) | *stored as "ROW" sentinel* |
| Australia/NZ | AU |
| UK/Europe | GB, DE, FR |
| In-flight (Global) | *stored as "IFE" sentinel — no territory code* |
| India + Overseas (bundled) | IN + supplementary note |
| USA/UK/GCC Diaspora (bundled) | US, CA, GB, AE, SA — stored as bundled |

### 6.2 Platform / Rights Type → Platform Code (F2)

| F2 Platform String | Platform Code | Notes |
|-------------------|---------------|-------|
| SVOD - Domestic OTT | SVOD | |
| Free TV / Satellite | LINEAR | Maps to Linear/FTA |
| Theatrical | THEATRICAL | |
| Airline/Non-theatrical | *"NONTHEATRICAL" — stored in source_metadata, not platform table* | No current platform code |
| Home Video | *"HOMEVIDEO" — stored in source_metadata* | No current platform code |
| Theatrical + Digital (bundled) | THEATRICAL | Primary; digital portion in notes |
| OTT + Satellite (combined) | SVOD | Primary |

### 6.3 Language Code Map (F1)

| F1 Language(s) | ISO 639-1 |
|---------------|-----------|
| Telugu (multi) | te |
| Hindi (multi) | hi |
| Hindi/Telugu | hi |
| Kannada (multi) | kn |
| Tamil (multi) | ta |
| Tamil | ta |
| Hindi | hi |

---

## 7. Ingestion Order and Transactions

**Strict ingestion order — each step must succeed before proceeding:**

1. **Migration**: Add `source_metadata JSONB` column to `titles` table
2. **F1 Titles**: Insert 30 title records + 30 `TitleSourceMap` entries. Build T-map in memory.
3. **F6 Content Analysis**: Compute embeddings for 30 titles using `movies analysis` text. Update `embedding_json` and `source_metadata.content_analysis`.
4. **F4 Content Performance**: Update `source_metadata.content_performance` for 30 titles.
5. **F2 Rights**: Insert 258 CRM contracts + trigger `rights_sync` to build 258 `RightsRecord` rows.
6. **F3 Deals**: Insert 382 CRM deal records.
7. **F7 Demand**: Insert 28 `DemandSignal` + `DemandFeature` rows (territory_code="GLOBAL").
8. **Bitmap Rebuild**: Publish rights bitmaps to engine cache.
9. **Validation Report**: Verify all counts and zero orphans.

**Transaction strategy:** Each step runs in its own transaction. A failed step rolls back only that step and halts ingestion. The script is re-runnable (idempotent via upsert logic on the primary keys).

---

## 8. What the Engine Can and Cannot Claim After Ingestion

| Claim | Can Claim? | Basis |
|-------|------------|-------|
| "Title X is available in territory Y on platform Z" | YES — with caveat | Rights grant on record. Temporal clearance unverified. |
| "Rights confirmed: available in AE for SVOD" | **NO** | No explicit window dates; temporal clearance cannot be established |
| "Strong demand signal for [territory]" | **NO** | Only global demand available |
| "Demand: Global signal — [score]" | YES | Explicitly labeled as global |
| "Semantic match: strong" | YES | Real content analysis embeddings |
| "Genre: Action" | YES | Real genre from F1 |
| "Buyer fit: High" | **NO** | No buyer history; must be cold-start neutral |
| "Star power: High" | **NO** | Not pre-scored |
| "Budget fit: within range" | YES — with caveat | Based on historical deal benchmark, not current pricing |
| "No demand data available" | YES | For T08, T20 |

---

*This contract must not be modified during ingestion. Any required deviation must be documented as a new version.*
