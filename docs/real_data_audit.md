# Real Data Audit Report

> **STATUS: READ-ONLY AUDIT — NO DATA HAS BEEN MODIFIED**
> Generated: 2026-08-17

---

## Executive Summary

The `/data` directory contains 9 CSV files exported from a single Excel workbook. They represent 30 real Indian film titles with rights registries, deal histories, content performance metrics, content analysis, and demand signals. This audit determines which files are authoritative, how they map to the existing database schemas, and what transformations are required before ingestion.

---

## 1. File Inventory

| # | File | Rows (excl. headers) | Purpose |
|---|------|---------------------|---------|
| 1 | `1. Title Master.csv` | 30 data rows | Title catalog metadata |
| 2 | `2. Rights Registery Actual Head.csv` | 1 data record (multi-line) | **Single CRM contract sample** |
| 3 | `2. X Rights Registry.csv` | 258 data rows | **Bulk rights registry** |
| 4 | `3. Deal History Actual Headers.csv` | 1 data record | **Single CRM deal sample** |
| 5 | `3. X Deal History .csv` | 382 data rows | **Bulk deal history** |
| 6 | `4. Content Performance.csv` | 30 data rows | Streaming/TV performance signals |
| 7 | `5. Summary by Title.csv` | 30 data rows | Rollup summary (derived from Deal History) |
| 8 | `6. content analysis.csv` | 30 data rows | Deep narrative/cultural analysis per title |
| 9 | `7. Demand Signals.csv` | 30 data rows (2 are N/A) | Pre-release buzz + demand score |

---

## 2. Duplicate File Investigation: Rights

### 2A. `2. Rights Registery Actual Head.csv` (109 lines)

**Verdict: This is a SINGLE-RECORD SCHEMA REFERENCE FILE, not a bulk dataset.**

- **Row count:** 1 actual contract record (CN-00011731-1, title "Tez")
- **Headers match the canonical CRM `contracts` schema exactly:**
  `Contract No, Contract Name, Contract Status, WBS Code, Reference Key, Title Name, From episode, To episode, Title Type, Genre, Release Date, Master Language, Agreement Date, Rights, Countries, SubTitles, Dubbing, Rights From, Rights To, Exclusivity, Sublicencing, Restriction, Is Multiple Runs, Total Run, Currency Name, Total Amount, IPR`
- **The 109 lines are caused by a multi-line SubTitles field** containing ~100 language names separated by newlines within a single CSV cell.
- **The title "Tez" does NOT appear in the Title Master (T01-T30).** This is a completely separate contract used only to demonstrate the CRM's actual column layout.
- **Contains a 4th unnamed column** between "Contract Status" and "WBS Code" with value "Pen" — appears to be a display artifact from the CRM export.

### 2B. `2. X Rights Registry.csv` (263 lines)

**Verdict: This is the AUTHORITATIVE BULK RIGHTS DATASET for the 30 titles.**

- **Row count:** 258 data rows (lines 6-263), 4 header/description rows, 1 blank row
- **Covers all 30 titles** (T01–T30), with 7-9 rights grants per title
- **Has a DIFFERENT schema from the CRM canonical:**

| X Rights Registry Column | CRM Canonical Column | Classification |
|--------------------------|---------------------|----------------|
| `Rights ID` | `Contract No` | **RENAMED** — semantically equivalent unique identifier |
| `Title ID` | *(not in CRM)* | **NEW** — join key to Title Master; extremely valuable |
| `Title Name` | `Title Name` | **DIRECT MATCH** |
| `Territory` | `Countries` | **RENAMED + TRANSFORM REQUIRED** — X uses human-readable region names ("India (Domestic)", "Middle East/GCC", "USA/Canada (NRI)"), CRM uses comma-separated country codes/names |
| `Platform / Rights Type` | `Rights` | **RENAMED + TRANSFORM REQUIRED** — X uses detailed platform strings ("SVOD - Domestic OTT", "Free TV / Satellite", "Theatrical"), CRM uses generic rights codes |
| `Window` | *(not in CRM)* | **NEW** — describes the licensing window type ("Pay-0 (Theatrical)", "Pay-1 Digital", "Pay-2 (post-digital)"). Not in CRM schema. |
| `Exclusivity` | `Exclusivity` | **DIRECT MATCH** |
| `Duration (yrs)` | *(derived from Rights From/To)* | **TRANSFORM REQUIRED** — X stores duration in years, CRM stores explicit start/end dates. X file has NO explicit dates. |
| `Holdback (days)` | *(not in CRM)* | **NEW** — holdback period in days. No CRM equivalent. |
| `Buyer / Licensee` | *(not in CRM contracts; partially maps to Deals)* | **NEW** — buyer identity. Not in CRM contracts schema. |
| `Price (₹ Cr)` | `Total Amount` | **RENAMED + TRANSFORM REQUIRED** — X uses ₹ Crores (Indian accounting), CRM stores raw numeric. Currency is always INR implicitly. Some rows have empty price (Theatrical). |
| `Data Type` | *(not in CRM)* | **NEW** — "Confirmed - Public" or "Estimated - Industry Benchmark". Provenance metadata. |

> [!IMPORTANT]
> **MISSING FROM X THAT EXISTS IN CRM:**
> - `Contract Name` → NOT AVAILABLE (can be synthesized from Title Name + Territory + Platform)
> - `Contract Status` → NOT AVAILABLE (all X records are implicitly "Active" grants)
> - `WBS Code` → NOT AVAILABLE
> - `Reference Key` → NOT AVAILABLE
> - `From episode` / `To episode` → NOT AVAILABLE (all are movies, not series)
> - `Title Type` → NOT AVAILABLE (derivable from Title Master — all are "Movie")
> - `Genre` → NOT AVAILABLE (derivable from Title Master)
> - `Release Date` → NOT AVAILABLE (derivable from Title Master `Release Year`)
> - `Master Language` → NOT AVAILABLE (derivable from Title Master `Language(s)`)
> - `Agreement Date` → NOT AVAILABLE
> - `SubTitles` → NOT AVAILABLE
> - `Dubbing` → NOT AVAILABLE
> - `Rights From` / `Rights To` → **CRITICAL: NOT AVAILABLE as explicit dates.** Only `Duration (yrs)` is provided.
> - `Sublicencing` → NOT AVAILABLE
> - `Restriction` → NOT AVAILABLE
> - `Is Multiple Runs` → NOT AVAILABLE
> - `Total Run` → NOT AVAILABLE
> - `Currency Name` → NOT AVAILABLE (implicitly INR)
> - `IPR` → NOT AVAILABLE

> [!WARNING]
> **CRITICAL DATA GAP: The X Rights Registry does NOT contain explicit `Rights From` / `Rights To` dates.**
> The existing rights engine (`RightsRecord.window_start`, `RightsRecord.window_end`) requires concrete dates to determine whether a right is currently AVAILABLE, EXPIRED, or FUTURE.
> Without these dates, we must either:
> 1. Synthesize them from `Release Year` + `Duration (yrs)` (lossy assumption), or
> 2. Treat all rights as currently active for demo purposes (explicit data compromise).
> 
> Both options must be explicitly flagged in the ingestion script.

> [!IMPORTANT]
> **NEW X COLUMNS THAT HAVE NO CRM DESTINATION:**
> - `Window` (licensing window type) — valuable for rights intelligence but no CRM column exists
> - `Holdback (days)` — valuable for windowing logic but no CRM column exists  
> - `Buyer / Licensee` — valuable for buyer intelligence but lives in the Deals schema, not Contracts
> - `Data Type` (provenance) — valuable for confidence scoring but no CRM column exists
> 
> **These must NOT be silently discarded.** They should be stored in supplementary columns or JSONB metadata.

### 2C. Overlap Between the Two Rights Files

**There is ZERO overlap.** The Actual Head file contains a single contract for "Tez" (not in the 30-title catalog). The X file contains 258 records for T01-T30. They are completely disjoint datasets.

---

## 3. Duplicate File Investigation: Deals

### 3A. `3. Deal History Actual Headers.csv` (2 lines)

**Verdict: This is a SINGLE-RECORD SCHEMA REFERENCE FILE.**

- **Row count:** 1 data record (DL-00010070, title "KANY")
- **Headers match the canonical CRM `deals` schema exactly.**
- **The title "KANY" does NOT appear in the Title Master.** This is a separate deal used only to show the CRM's actual column layout.
- Contains placeholder values ("A" for many fields).

### 3B. `3. X Deal History .csv` (388 lines)

**Verdict: This is the AUTHORITATIVE BULK DEAL HISTORY for the 30 titles.**

- **Row count:** 382 data rows (lines 7-388), 5 header/description rows, 1 blank row
- **Covers all 30 titles** (T01–T30), averaging ~12.7 deals per title
- **Has a DIFFERENT schema from the CRM canonical:**

| X Deal History Column | CRM Canonical Column | Classification |
|----------------------|---------------------|----------------|
| `Deal ID` | `Deal No` | **RENAMED** — semantically equivalent |
| `Title ID` | *(not in CRM)* | **NEW** — join key to Title Master |
| `Title Name` | `Title` | **RENAMED** (CRM calls it `Title`) |
| `Deal / Rights Type` | `Rights` | **RENAMED** — richer values ("OTT - Hindi version", "Theatrical - Domestic Territory MG", "Music Rights") vs CRM's generic "Rights" |
| `Buyer / Platform` | `Client` + `Channel Name` | **RENAMED + AMBIGUOUS** — combines buyer and platform into one field |
| `Territory` | `Territory Name` | **RENAMED** — uses detailed region names |
| `Price (₹ Cr)` | `Total Amount` | **RENAMED + TRANSFORM REQUIRED** — ₹ Crores, CRM stores raw numeric |
| `Deal Year` | `Deal Date` | **RENAMED + TRANSFORM** — X has year only, CRM expects full date |
| `Data Type` | *(not in CRM)* | **NEW** — provenance ("Confirmed - Public" / "Estimated - Industry Benchmark") |
| `Status / Notes` | `Remarks` | **RENAMED** — much richer free-text notes |
| `Source` | *(not in CRM)* | **NEW** — citation source for the deal price |

> [!IMPORTANT]
> **MISSING FROM X THAT EXISTS IN CRM:**
> - `Deal Date` → Only `Deal Year` available (no month/day)
> - `Mode Of Payments` → NOT AVAILABLE
> - `Channel Name` → Partially merged into `Buyer / Platform`
> - `Created By` → NOT AVAILABLE
> - `Created Date` → NOT AVAILABLE
> - `Language Name` → NOT AVAILABLE (derivable from Title Master)
> - `From Eps` / `To Eps` → NOT AVAILABLE (all movies)
> - `Rate Per Episode` → NOT AVAILABLE
> - `Additional Charges` → NOT AVAILABLE
> - `Total Duration` → NOT AVAILABLE
> - `Currency` → NOT AVAILABLE (implicitly INR)
> - `No of Telecast` → NOT AVAILABLE
> - `Exclusivity` → NOT AVAILABLE in X Deals (present in X Rights)
> - `Rights From` / `Rights To` → NOT AVAILABLE
> - `Countries` → Merged into `Territory`
> - `SubTitles` → NOT AVAILABLE
> - `Dubbing` → NOT AVAILABLE
> - `Sales Executive` → NOT AVAILABLE
> - `PendingWith` → NOT AVAILABLE

> [!IMPORTANT]
> **NEW X COLUMNS THAT HAVE NO CRM DESTINATION:**
> - `Data Type` (provenance) — no CRM column
> - `Source` (citation) — no CRM column
> - `Title ID` — no CRM column (CRM joins on title name only)
> 
> These must NOT be discarded.

### 3C. Overlap Between the Two Deal Files

**There is ZERO overlap.** The Actual Head file contains a single deal for "KANY". The X file contains 382 deals for T01-T30.

---

## 4. Title Master Audit (`1. Title Master.csv`)

**30 titles, T01-T30.** Headers (row 4):
`Title ID, Title Name, Release Year, Language(s), Genre, Director, Lead Cast, Reported Budget (₹ Cr), Reported Worldwide Box Office (₹ Cr), Censor Class`

### Field-by-Field Mapping to `titles` Table

| Title Master Column | DB `titles` Column | Classification |
|--------------------|-------------------|----------------|
| `Title ID` | *(no column)* | **NEW** — must be preserved as a join key (used by ALL other files) |
| `Title Name` | `title` + `crm_title_name` | **DIRECT MATCH** |
| `Release Year` | `release_year` | **TRANSFORM REQUIRED** — formatted as "2,024" (thousands-separated), needs parsing to integer |
| `Language(s)` | `original_language` | **TRANSFORM REQUIRED** — values like "Telugu (multi)" need normalization to ISO 639-1 codes |
| `Genre` | `genres` (JSONB array) | **TRANSFORM REQUIRED** — slash-separated strings ("Sci-Fi/Mythological") need splitting into arrays |
| `Director` | `director_names` (JSONB array) | **TRANSFORM REQUIRED** — single string to array |
| `Lead Cast` | `cast_names` (JSONB array) | **TRANSFORM REQUIRED** — comma-separated string to array |
| `Reported Budget (₹ Cr)` | *(no column)* | **NEW** — no DB column for budget. Could inform `budget_fit` scoring. |
| `Reported Worldwide Box Office (₹ Cr)` | *(no column)* | **NEW** — no DB column for box office. |
| `Censor Class` | *(no column)* | **NEW** — no DB column. |

> [!WARNING]
> **Title ID (T01-T30) is the universal join key** across ALL 9 files. The recommendation engine's DB currently uses auto-increment integer `id` as the title PK. We must either:
> 1. Store `Title ID` in a new/existing column (e.g., repurpose `tmdb_id` or add a dedicated field), or
> 2. Build a lookup map during ingestion and NOT lose this key.
> 
> If the join key is lost, all cross-file relationships (Rights, Deals, Performance, Demand) break.

> [!WARNING]
> **Release Year formatting:** Values are stored as "2,024" (with thousands separator) due to Excel export. Must be parsed carefully — `int("2,024")` will fail. Must strip commas first.

> [!IMPORTANT]
> **Two titles are unreleased:**
> - T08 (Dhurandhar 2, 2026) — no box office, no censor class
> - T20 (AA22xA6, 2027) — no box office, no censor class
> 
> These should still be ingested but flagged. Their demand signals are N/A.

---

## 5. Content Performance Audit (`4. Content Performance.csv`)

**30 rows, T01-T30.** Headers (row 5):
`Title ID, Title Name, TV Premiere Viewers, TV Premiere Data Type, Est. OTT Streams (first 90 days), Streams Data Type, Completion Rate, Sub. Acquisition Lift (%), Ad Yield (₹ CPM), Top Market 1-4, Age Demographic, Gender Demographic, City-Tier Skew`

### Semantic Assessment: Is This Demand Data?

> [!IMPORTANT]
> **This file contains CONSUMPTION/AUDIENCE signals, NOT pre-release demand signals.**
> - `TV Premiere Viewers` = post-release TV viewership (a consumption metric)
> - `Est. OTT Streams` = post-release streaming volume (consumption)
> - `Completion Rate` = engagement quality (consumption)
> - `Sub. Acquisition Lift` = platform growth impact (commercial)
> - `Ad Yield (₹ CPM)` = advertising monetization (commercial)
> - `Top Market 1-4` = geographic audience distribution (territory signal)
>
> **These are NOT the same as `DemandSignal` (pre-release search interest, social buzz).** They represent actual post-release performance and should map to a SEPARATE concept.

### Mapping to Engine Factors

| Content Performance Column | Engine Factor | Mapping |
|---------------------------|--------------|---------|
| `TV Premiere Viewers` | `demand_velocity` (partial) | Could contribute to a composite demand score, but is a lagging indicator, not a leading one |
| `Est. OTT Streams` | `demand_velocity` (partial) | Same — consumption signal, not demand signal |
| `Completion Rate` | *(new)* | Not currently in the engine. Indicates content quality/engagement. |
| `Sub. Acquisition Lift` | *(new)* | Not in engine. Indicates commercial platform value. |
| `Ad Yield` | `budget_fit` (partial) | Could inform pricing/commercial viability |
| `Top Market 1-4` | Territory demand weighting | Could strengthen territory-specific demand features |
| `Age/Gender/City-Tier` | *(new)* | Audience demographic segmentation — not in current engine |

---

## 6. Demand Signals Audit (`7. Demand Signals.csv`)

**30 rows, T01-T30 (2 are N/A: T08, T20).** Headers (row 4):
`Title ID, Title Name, Pre-Release Buzz / Search Interest (0-100), Social Media Buzz Intensity, Trailer/Teaser Reception, Box-Office Tier, OTT / Streaming Pull, Demand Signal Score (0-100)`

### Mapping to `DemandFeature` / `DemandSignal`

| Demand Signals Column | DB Target | Classification |
|----------------------|-----------|----------------|
| `Title ID` | `DemandFeature.title_id` (via join) | **TRANSFORM** — T01→integer |
| `Pre-Release Buzz (0-100)` | `DemandSignal.value` (source="search_interest") | **TRANSFORM** — normalize 0-100 to 0.0-1.0 |
| `Social Media Buzz Intensity` | `DemandSignal.value` (source="social_media") | **TRANSFORM** — categorical ("Very High", "High", "Medium") must be mapped to numeric |
| `Trailer/Teaser Reception` | *(free text)* | **NOT DIRECTLY MAPPABLE** — qualitative description, not numeric |
| `Box-Office Tier` | *(free text)* | **NOT DIRECTLY MAPPABLE** — categorical |
| `OTT / Streaming Pull` | `DemandSignal.value` (source="ott_pull") | **TRANSFORM** — categorical to numeric |
| `Demand Signal Score (0-100)` | `DemandFeature.composite_demand_score` | **TRANSFORM** — normalize 0-100 to 0.0-1.0 |

> [!WARNING]
> **Territory dimension is MISSING from Demand Signals.**
> The `DemandFeature` table requires `territory_code` as part of its composite key: `(title_id, territory_code, computed_date)`.
> The Demand Signals file provides only a GLOBAL score per title, with no territory breakdown.
> We must either:
> 1. Use `Content Performance.Top Market 1-4` to synthesize territory-weighted demand, or
> 2. Ingest the global score as a single "GLOBAL" territory entry and fall back to it for all territories.

---

## 7. Summary by Title (`5. Summary by Title.csv`)

**Verdict: This is a DERIVED/ROLLUP file computed from the Deal History.** It provides:
- Total deal value across all windows
- Highest single deal value
- Deal count per title
- Total deal value as % of box office

**This is useful for validation but should NOT be ingested as a primary data source.** It can be recomputed from the Deal History at any time.

---

## 8. Content Analysis (`6. content analysis.csv`)

**30 rows, T01-T30.** Contains deep narrative/cultural analysis per title including:
- Story Arc Type, Conflict Category, Emotional Valence
- Cultural Transferability scores by geography (India, GCC, SEA, Western Europe)
- Similarity Anchors (comparable titles)
- Strategic Conclusion
- Full multi-paragraph movie analysis text

### Mapping to Engine

| Content Analysis Column | Engine Use | Classification |
|------------------------|-----------|----------------|
| `Genre` | `genres` enrichment | Confirms Title Master genre |
| `Lead Cast` | `cast_names` enrichment | Confirms Title Master cast |
| `CT: India (0-100)` | Territory demand weighting | **NEW** — Cultural Transferability score, could weight territory demand |
| `CT: GCC / Middle East (0-100)` | Territory demand weighting | **NEW** |
| `CT: Southeast Asia (0-100)` | Territory demand weighting | **NEW** |
| `CT: Western Europe (0-100)` | Territory demand weighting | **NEW** |
| `Similarity Anchors` | Semantic similarity validation | Could validate embedding relationships |
| `movies analysis` (full text) | **Embedding source** | **CRITICAL** — This rich text could be used as the embedding source text instead of just the title+synopsis, dramatically improving semantic match quality |

> [!TIP]
> The `movies analysis` column contains 1000-3000 word professional analysis per title. Using this as the embedding source text (instead of sparse title+genre) would massively improve the semantic matching quality of the recommendation engine.

---

## 9. Answers to Required Questions

### A. Which files are the authoritative real datasets?

| File | Status |
|------|--------|
| `1. Title Master.csv` | **AUTHORITATIVE** — 30 titles |
| `2. X Rights Registry.csv` | **AUTHORITATIVE** — 258 rights grants |
| `3. X Deal History .csv` | **AUTHORITATIVE** — 382 deals |
| `4. Content Performance.csv` | **AUTHORITATIVE** — 30 performance records |
| `6. content analysis.csv` | **AUTHORITATIVE** — 30 analysis records |
| `7. Demand Signals.csv` | **AUTHORITATIVE** — 28 demand scores (2 N/A) |
| `5. Summary by Title.csv` | **DERIVED** — rollup of Deal History |

### B. Which files are only schema/header reference versions?

| File | Status |
|------|--------|
| `2. Rights Registery Actual Head.csv` | **SCHEMA REFERENCE ONLY** — single record for "Tez" (not in catalog) |
| `3. Deal History Actual Headers.csv` | **SCHEMA REFERENCE ONLY** — single record for "KANY" (not in catalog) |

### C. Should the X Rights Registry be mapped into the CRM Rights schema?

**YES, but with explicit transformations and acknowledged data losses.** The X Rights Registry is the only source of rights data for the 30 titles. The CRM schema remains the canonical target. Fields that cannot be mapped must be preserved in supplementary columns or JSONB metadata. The critical gap (no explicit `Rights From`/`Rights To` dates) must be explicitly handled.

### D. Should the X Deal History be mapped into the CRM Deal schema?

**YES, but with explicit transformations and acknowledged data losses.** The X Deal History is the only source of deal data. The CRM schema remains the canonical target. Year-only dates, combined Buyer/Platform fields, and new provenance columns must be handled explicitly.

### E. What exact transformations are required?

See Sections 2B and 3B above for complete field-by-field mappings.

**Critical transformations:**
1. Release Year: Strip commas ("2,024" → 2024)
2. Rights window dates: Synthesize from Release Year + Duration(yrs) or mark as demo-active
3. Territory names: Map human-readable regions to territory codes
4. Platform names: Map detailed platform strings to platform codes
5. Price: Convert ₹ Crores to base currency amount
6. Demand scores: Normalize 0-100 to 0.0-1.0
7. Categorical demand fields: Map "Very High"/"High"/"Medium" to numeric
8. Genre: Split slash-separated strings into JSONB arrays
9. Cast/Director: Split comma-separated strings into JSONB arrays
10. Title ID: Preserve T01-T30 join key throughout all tables

### F. Usable record counts entering the system

| Entity | Count | Notes |
|--------|-------|-------|
| Titles | **30** | 2 unreleased (T08, T20) |
| Rights grants | **258** | From X Rights Registry |
| Deal records | **382** | From X Deal History |
| Content Performance | **30** | All estimated except 2 TV premiere figures |
| Demand Signals | **28** | T08 and T20 are N/A |
| Content Analysis | **30** | Rich text for embeddings |

### G. What data is still MISSING for recommendation-quality validation?

1. **Explicit rights window dates** (`Rights From` / `Rights To`) — CRITICAL for rights eligibility
2. **Territory-level demand breakdown** — current demand data is global only
3. **Buyer account history** — no pre-existing buyer profiles in the data
4. **Contract status** — X Rights has no status field (Active/Sold/Held/Expired)
5. **Subtitle/dubbing language lists** per rights grant
6. **TMDB/IMDb IDs** — needed for external enrichment pipeline
7. **Synopsis/overview text** — not in Title Master (but Content Analysis provides rich alternatives)
8. **Star power scores** — not pre-computed (must be derived from cast names + external API or set to neutral)

### H. Which existing algorithm factors can now use REAL data?

| Factor | Current State | After Ingestion |
|--------|--------------|-----------------|
| `semantic_match` | Mock (10 titles, sparse embeddings) | **REAL** — 30 titles with rich content analysis text for embeddings |
| `genre_match` | Mock | **REAL** — actual genres from Title Master |
| `language_match` | Mock | **REAL** — actual languages from Title Master |
| `demand_velocity` | Mock (seeded 0.5 neutral) | **PARTIALLY REAL** — global demand scores available, but no territory breakdown |
| `budget_fit` | Mock (no prices) | **REAL** — actual deal prices in ₹ Cr available from Rights + Deals |
| Rights eligibility | Mock (10 hardcoded contracts) | **REAL** — 258 rights grants across 30 titles × multiple territories/platforms |

### I. Which factors will still remain mock/neutral?

| Factor | Reason |
|--------|--------|
| `star_power` | No pre-computed star power scores. Must be derived externally or set to neutral (0.5). |
| `asset_readiness` | No subtitle/dubbing availability data in X Rights. Default to neutral. |
| `buyer_fit` | No pre-existing buyer accounts/profiles in the data. Cold-start (0.5) for all buyers. |
| `demand_velocity` (per territory) | Global score only; no territory-specific demand. Will use global as fallback. |

### J. Join-Key Problems That Could Corrupt Recommendations

> [!CAUTION]
> **Title ID is the universal join key (T01-T30) but does NOT exist in the recommendation engine's DB schema.**
> 
> The `titles` table uses auto-increment `id` (integer). Every other file references titles by `Title ID` (string like "T01").
> 
> **If Title ID mapping is lost or inconsistent during ingestion, ALL cross-table relationships break:**
> - Rights cannot be linked to titles
> - Deals cannot be linked to titles  
> - Demand scores cannot be linked to titles
> - Performance metrics cannot be linked to titles
> 
> **Mitigation:** The ingestion script MUST:
> 1. Ingest Title Master FIRST
> 2. Build a deterministic `{Title ID → DB id}` lookup map
> 3. Use this map for ALL subsequent file ingestions
> 4. Fail hard if any Title ID in Rights/Deals/Demand is not found in the map

> [!WARNING]
> **Territory name normalization is a second join-key risk.**
> The X files use descriptive territory names: "India (Domestic)", "Middle East/GCC", "USA/Canada (NRI)", "UK (NRI)", "Rest of World (Digital)", "SEA (Singapore/Malaysia)".
> The recommendation engine's `territories` table uses ISO 3166-1 alpha-2 codes (IN, AE, US, GB, etc.).
> 
> A territory mapping table must be built and validated BEFORE ingestion. Any unmapped territory must halt ingestion, not be silently dropped.

---

## 10. Recommendation: Next Steps

1. **DO NOT** use the "Actual Head" files for ingestion — they are schema references only.
2. **DO** use the "X" files as the authoritative bulk datasets.
3. Build a territory name → code mapping table and validate it covers all unique territory values in the X files.
4. Build a platform/rights type → code mapping table.
5. Decide on rights window date synthesis strategy (Release Year + Duration, or treat-as-active).
6. Preserve ALL new columns (Window, Holdback, Buyer, Data Type, Source) — do not discard.
7. Use Content Analysis `movies analysis` text as the embedding source for dramatically better semantic matching.
8. Ingest in strict order: Titles → Rights → Deals → Demand → Performance.
9. Validate join-key integrity at every step.
