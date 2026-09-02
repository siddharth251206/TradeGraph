# DB-Grounded Recommendation Scenarios

## 1. Database Inventory Summary

- Titles: 261
- Rights Units: 4547
- Demand Records: 296

## 2. Scenario Matrix

| Scenario | Territory | Platform | Expected | Result |
|---|---|---|---|---|
| Scenario A - Strong Direct Match (Indian Action SVOD) | IN | RightsType.SVOD | DIRECT_SUCCESS | DIRECT_SUCCESS |
| Scenario B - Semantic Match (Espionage / Spy) | AE | RightsType.SVOD | DIRECT_SUCCESS | COMMERCIAL_FALLBACK |
| Scenario C - Similarity Title (Like RRR) | US | RightsType.SVOD | DIRECT_SUCCESS | DIRECT_SUCCESS |
| Scenario D - Talent (Shah Rukh Khan) | IN | RightsType.SVOD | DIRECT_SUCCESS | DIRECT_SUCCESS |
| Scenario E - Commercial Fallback (True Crime US SVOD) | US | RightsType.SVOD | COMMERCIAL_FALLBACK | COMMERCIAL_FALLBACK |
| Scenario F - Localization (French titles) | FR | RightsType.SVOD | DIRECT_SUCCESS | NO_MATCH |
| Scenario G - Budget & Bundle (US Theatrical Mythological) | None | RightsType.THEATRICAL | DIRECT_SUCCESS | DIRECT_SUCCESS |
| Scenario H - Negative Preference (GB LINEAR Drama) | GB | RightsType.LINEAR | DIRECT_SUCCESS | COMMERCIAL_FALLBACK |
| Scenario I - Demand Driven (Global Hits) | CA | RightsType.SVOD | DIRECT_SUCCESS | NO_MATCH |
| Scenario J - Future Window (Q4 2026) | IN | RightsType.SVOD | DIRECT_SUCCESS | DIRECT_SUCCESS |


## 10. Final Assessment
- Direct Recommendations (DIRECT_SUCCESS): 5
- Commercial Alternatives (COMMERCIAL_FALLBACK): 3
- No Match (NO_MATCH): 2
- Extraction Failures: 0
- Engine Failures: 0


## Scenario A - Strong Direct Match (Indian Action SVOD)
**Transcript:**
```
Buyer: We are an Indian streaming service looking to expand our SVOD catalog. We have a budget of about 4,000,000,000 INR. We specifically want big Action blockbusters with proven commercial success.
Seller: We have several massive action films available for India right now.
```
**Extracted Brief:**
```json
{
  "buyer_name": null,
  "requested_by": null,
  "territory": "IN",
  "platform": "SVOD",
  "channel_name": null,
  "rights_start": null,
  "rights_end": null,
  "exclusivity": null,
  "sublicensing_required": null,
  "language": null,
  "subtitles_required": null,
  "dubbing_required": null,
  "genres": [
    "Action"
  ],
  "content_preferences": "Big Action blockbusters with proven commercial success",
  "positive_preferences": [
    "blockbusters",
    "proven commercial success"
  ],
  "requested_talent": [],
  "talent_match_type": "ALL",
  "negative_preferences": [],
  "budget_max": 4000000000.0,
  "budget_currency": "INR",
  "budget_type": "soft_budget_target",
  "title_requirements": null,
  "release_year_min": null,
  "release_year_max": null,
  "episode_from": null,
  "episode_to": null,
  "max_titles": 10,
  "audience_description": null,
  "similarity_titles": [],
  "semantic_intent": "big Action blockbusters with proven commercial success",
  "unresolved_notes": [],
  "urgency": null,
  "rights_expiry_interest": false,
  "future_availability_ok": false,
  "bundle_intent": false,
  "bundle_size_preference": null,
  "include_buyer_history": false,
  "provenance": {
    "territory": "inferred",
    "platform": "explicit",
    "genres": "explicit",
    "budget_max": "explicit",
    "language": "unknown",
    "include_buyer_history": "unknown",
    "rights_start": "unknown",
    "rights_end": "unknown",
    "content_preferences": "explicit",
    "negative_preferences": "unknown",
    "audience_description": "unknown",
    "exclusivity": "unknown",
    "buyer_name": "unknown",
    "budget_type": "unknown",
    "release_year_min": "unknown",
    "release_year_max": "unknown",
    "positive_preferences": "explicit",
    "similarity_titles": "unknown",
    "urgency": "unknown",
    "semantic_intent": "explicit",
    "bundle_intent": "unknown",
    "rights_expiry_interest": "unknown"
  }
}
```
**Result:** DIRECT_SUCCESS
### RRR (Score: 0.6012, Role: partial_match)
- **Rights Evidence:** Unit 14, Available: Available now
- **Demand Evidence:** Velocity 0.9500
- **Semantic Evidence:** Match 0.3749, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Period Action.
### Leo (Score: 0.5982, Role: partial_match)
- **Rights Evidence:** Unit 138, Available: Available now
- **Demand Evidence:** Velocity 0.8900
- **Semantic Evidence:** Match 0.4345, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action.
### Jawan (Score: 0.5971, Role: partial_match)
- **Rights Evidence:** Unit 167, Available: Available now
- **Demand Evidence:** Velocity 0.9400
- **Semantic Evidence:** Match 0.3605, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action.
### Salaar: Part 1 - Ceasefire (Score: 0.5738, Role: partial_match)
- **Rights Evidence:** Unit 63, Available: Available now
- **Demand Evidence:** Velocity 0.8500
- **Semantic Evidence:** Match 0.3254, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action.
### Gadar 2 (Score: 0.5721, Role: partial_match)
- **Rights Evidence:** Unit 288, Available: Available now
- **Demand Evidence:** Velocity 0.8400
- **Semantic Evidence:** Match 0.3275, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action Drama.
### Tiger 3 (Score: 0.5665, Role: partial_match)
- **Rights Evidence:** Unit 354, Available: Available now
- **Demand Evidence:** Velocity 0.8200
- **Semantic Evidence:** Match 0.3168, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action.
### Devara: Part 1 (Score: 0.5563, Role: partial_match)
- **Rights Evidence:** Unit 75, Available: Available now
- **Demand Evidence:** Velocity 0.7400
- **Semantic Evidence:** Match 0.3553, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action.
### Game Changer (Score: 0.5334, Role: partial_match)
- **Rights Evidence:** Unit 210, Available: Available now
- **Demand Evidence:** Velocity 0.6800
- **Semantic Evidence:** Match 0.2829, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Political Action.
### AA22xA6 (Working Title) (Score: 0.5304, Role: partial_match)
- **Rights Evidence:** Unit 5322, Available: Expiring soon (2026-10-20)
- **Demand Evidence:** Velocity 0.5000
- **Semantic Evidence:** Match 0.5026, Genre Match 1.0000
- **WHY THIS:** Good structural fit for the buyer's IN SVOD request because it matches Action.
### Stree 2 (Score: 0.4982, Role: partial_match)
- **Rights Evidence:** Unit 275, Available: Available now
- **Demand Evidence:** Velocity 0.9000
- **Semantic Evidence:** Match 0.4211, Genre Match 0.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it aligns with the request.

**Rejected Candidates (WHY NOT):**
- Munjya: Excluded because max titles (10) was reached by higher-scoring titles
- Thug Life: Excluded because max titles (10) was reached by higher-scoring titles
- Sam Bahadur: Excluded because max titles (10) was reached by higher-scoring titles
---

## Scenario B - Semantic Match (Espionage / Spy)
**Transcript:**
```
Buyer: We are building our SVOD service in the UAE. We need suspenseful spy thrillers, espionage content, or undercover agent films. Doesn't have to be English.
Seller: I can definitely pull together some espionage thrillers for the UAE market.
```
**Extracted Brief:**
```json
{
  "buyer_name": null,
  "requested_by": null,
  "territory": "AE",
  "platform": "SVOD",
  "channel_name": null,
  "rights_start": null,
  "rights_end": null,
  "exclusivity": null,
  "sublicensing_required": null,
  "language": null,
  "subtitles_required": null,
  "dubbing_required": null,
  "genres": [
    "Thriller",
    "Spy Thriller",
    "Espionage"
  ],
  "content_preferences": "Suspenseful spy thrillers, espionage content, or undercover agent films. Non-English content is acceptable.",
  "positive_preferences": [
    "spy thrillers",
    "espionage",
    "undercover agent",
    "suspense"
  ],
  "requested_talent": [],
  "talent_match_type": "ALL",
  "negative_preferences": [],
  "budget_max": null,
  "budget_currency": "USD",
  "budget_type": "unknown",
  "title_requirements": null,
  "release_year_min": null,
  "release_year_max": null,
  "episode_from": null,
  "episode_to": null,
  "max_titles": 10,
  "audience_description": null,
  "similarity_titles": [],
  "semantic_intent": "Suspenseful spy thrillers, espionage content, or undercover agent films. Open to non-English languages.",
  "unresolved_notes": [],
  "urgency": null,
  "rights_expiry_interest": false,
  "future_availability_ok": false,
  "bundle_intent": false,
  "bundle_size_preference": null,
  "include_buyer_history": false,
  "provenance": {
    "territory": "explicit",
    "platform": "explicit",
    "genres": "explicit",
    "budget_max": "unknown",
    "language": "unknown",
    "include_buyer_history": "unknown",
    "rights_start": "unknown",
    "rights_end": "unknown",
    "content_preferences": "explicit",
    "negative_preferences": "unknown",
    "audience_description": "unknown",
    "exclusivity": "unknown",
    "buyer_name": "unknown",
    "budget_type": "unknown",
    "release_year_min": "unknown",
    "release_year_max": "unknown",
    "positive_preferences": "explicit",
    "similarity_titles": "unknown",
    "urgency": "unknown",
    "semantic_intent": "explicit",
    "bundle_intent": "unknown",
    "rights_expiry_interest": "unknown"
  }
}
```
**Result:** COMMERCIAL_FALLBACK
### Pushpa 2: The Rule (Score: 0.4997, Role: commercial_alternative)
- **Rights Evidence:** Unit 4875, Available: Expiring soon (2026-10-04)
- **Demand Evidence:** Velocity 0.9600
- **Semantic Evidence:** Match 0.2114, Genre Match 0.0000
- **WHY THIS:** No direct Thriller + Spy Thriller + Espionage inventory was available. This alternative is surfaced because of strong commercial demand.
### Coolie (Score: 0.4951, Role: commercial_alternative)
- **Rights Evidence:** Unit 5220, Available: Expiring soon (2026-10-13)
- **Demand Evidence:** Velocity 0.8800
- **Semantic Evidence:** Match 0.2871, Genre Match 0.0000
- **WHY THIS:** No direct Thriller + Spy Thriller + Espionage inventory was available. This alternative is surfaced because of strong commercial demand.
### The Greatest of All Time (GOAT) (Score: 0.4935, Role: commercial_alternative)
- **Rights Evidence:** Unit 5265, Available: Expiring soon (2026-10-16)
- **Demand Evidence:** Velocity 0.8000
- **Semantic Evidence:** Match 0.3835, Genre Match 0.0000
- **WHY THIS:** No direct Thriller + Spy Thriller + Espionage inventory was available. This alternative is surfaced because of strong commercial demand.
### Devara: Part 1 (Score: 0.4576, Role: commercial_alternative)
- **Rights Evidence:** Unit 5025, Available: Expiring soon (2026-10-07)
- **Demand Evidence:** Velocity 0.7400
- **Semantic Evidence:** Match 0.2243, Genre Match 0.0000
- **WHY THIS:** No direct Thriller + Spy Thriller + Espionage inventory was available. This alternative is surfaced because of strong commercial demand.

**Rejected Candidates (WHY NOT):**
- Spider-Man: Semantic match below minimum threshold
- X-Men: Semantic match below minimum threshold
- Spider-Man 2: Semantic match below minimum threshold
---

## Scenario C - Similarity Title (Like RRR)
**Transcript:**
```
Buyer: We're looking for something with the exact same epic scale and feel as RRR for our SVOD platform in the US. Huge budget, period action if possible.
Seller: Absolutely, we have a few epic action films that capture that exact same scale for the US.
```
**Extracted Brief:**
```json
{
  "buyer_name": null,
  "requested_by": null,
  "territory": "US",
  "platform": "SVOD",
  "channel_name": null,
  "rights_start": null,
  "rights_end": null,
  "exclusivity": null,
  "sublicensing_required": null,
  "language": null,
  "subtitles_required": null,
  "dubbing_required": null,
  "genres": [
    "Action"
  ],
  "content_preferences": "Epic scale and feel, period action with huge production value",
  "positive_preferences": [
    "epic scale",
    "period setting",
    "huge budget production"
  ],
  "requested_talent": [],
  "talent_match_type": "ALL",
  "negative_preferences": [],
  "budget_max": null,
  "budget_currency": "USD",
  "budget_type": "unknown",
  "title_requirements": null,
  "release_year_min": null,
  "release_year_max": null,
  "episode_from": null,
  "episode_to": null,
  "max_titles": 10,
  "audience_description": null,
  "similarity_titles": [
    "RRR"
  ],
  "semantic_intent": "epic scale and feel, huge budget period action",
  "unresolved_notes": [],
  "urgency": null,
  "rights_expiry_interest": false,
  "future_availability_ok": false,
  "bundle_intent": false,
  "bundle_size_preference": null,
  "include_buyer_history": false,
  "provenance": {
    "territory": "explicit",
    "platform": "explicit",
    "genres": "explicit",
    "budget_max": "unknown",
    "language": "unknown",
    "include_buyer_history": "unknown",
    "rights_start": "unknown",
    "rights_end": "unknown",
    "content_preferences": "explicit",
    "negative_preferences": "unknown",
    "audience_description": "unknown",
    "exclusivity": "unknown",
    "buyer_name": "unknown",
    "budget_type": "unknown",
    "release_year_min": "unknown",
    "release_year_max": "unknown",
    "positive_preferences": "explicit",
    "similarity_titles": "explicit",
    "urgency": "unknown",
    "semantic_intent": "explicit",
    "bundle_intent": "unknown",
    "rights_expiry_interest": "unknown"
  }
}
```
**Result:** DIRECT_SUCCESS
### Fighter (Score: 0.6260, Role: direct_match)
- **Rights Evidence:** Unit 7599, Available: Expiring soon (2026-10-25)
- **Demand Evidence:** Velocity 0.7600
- **Semantic Evidence:** Match 0.6532, Genre Match 1.0000
- **WHY THIS:** Strong thematic fit for the buyer's US SVOD request because it matches Action.
### Tiger 3 (Score: 0.6189, Role: partial_match)
- **Rights Evidence:** Unit 7644, Available: Expiring soon (2026-10-28)
- **Demand Evidence:** Velocity 0.8200
- **Semantic Evidence:** Match 0.5258, Genre Match 1.0000
- **WHY THIS:** Good structural fit for the buyer's US SVOD request because it matches Action.
### Kalki 2898 AD (Score: 0.5735, Role: partial_match)
- **Rights Evidence:** Unit 5574, Available: Expiring soon (2026-10-01)
- **Demand Evidence:** Velocity 0.9200
- **Semantic Evidence:** Match 0.7566, Genre Match 0.0000
- **WHY THIS:** Strong thematic fit for the buyer's US SVOD request because it aligns with the request.
### Stree 2 (Score: 0.5599, Role: partial_match)
- **Rights Evidence:** Unit 5484, Available: Expiring soon (2026-10-22)
- **Demand Evidence:** Velocity 0.9000
- **Semantic Evidence:** Match 0.6928, Genre Match 0.0000
- **WHY THIS:** Strong thematic fit for the buyer's US SVOD request because it aligns with the request.

**Rejected Candidates (WHY NOT):**
- Mortal Kombat II: Semantic match below minimum threshold
- Red Destiny 22: Semantic match below minimum threshold
- Deadpool & Wolverine: Semantic match below minimum threshold
---

## Scenario D - Talent (Shah Rukh Khan)
**Transcript:**
```
Buyer: Our SVOD subscribers in India are huge Shah Rukh Khan fans. We want any Action movies featuring him.
Seller: Great, we have a couple of his biggest action hits available for India SVOD.
```
**Extracted Brief:**
```json
{
  "buyer_name": null,
  "requested_by": null,
  "territory": "IN",
  "platform": "SVOD",
  "channel_name": null,
  "rights_start": null,
  "rights_end": null,
  "exclusivity": null,
  "sublicensing_required": null,
  "language": null,
  "subtitles_required": null,
  "dubbing_required": null,
  "genres": [
    "Action"
  ],
  "content_preferences": "Action movies featuring Shah Rukh Khan",
  "positive_preferences": [],
  "requested_talent": [
    "Shah Rukh Khan"
  ],
  "talent_match_type": "ANY",
  "negative_preferences": [],
  "budget_max": null,
  "budget_currency": "USD",
  "budget_type": "unknown",
  "title_requirements": null,
  "release_year_min": null,
  "release_year_max": null,
  "episode_from": null,
  "episode_to": null,
  "max_titles": 10,
  "audience_description": "Subscribers in India who are huge Shah Rukh Khan fans",
  "similarity_titles": [],
  "semantic_intent": null,
  "unresolved_notes": [],
  "urgency": null,
  "rights_expiry_interest": false,
  "future_availability_ok": false,
  "bundle_intent": false,
  "bundle_size_preference": null,
  "include_buyer_history": false,
  "provenance": {
    "territory": "explicit",
    "platform": "explicit",
    "genres": "explicit",
    "budget_max": "unknown",
    "language": "unknown",
    "include_buyer_history": "unknown",
    "rights_start": "unknown",
    "rights_end": "unknown",
    "content_preferences": "explicit",
    "negative_preferences": "unknown",
    "audience_description": "explicit",
    "exclusivity": "unknown",
    "buyer_name": "unknown",
    "budget_type": "unknown",
    "release_year_min": "unknown",
    "release_year_max": "unknown",
    "positive_preferences": "unknown",
    "similarity_titles": "unknown",
    "urgency": "unknown",
    "semantic_intent": "unknown",
    "bundle_intent": "unknown",
    "rights_expiry_interest": "unknown"
  }
}
```
**Result:** DIRECT_SUCCESS
### Jawan (Score: 0.6775, Role: direct_match)
- **Rights Evidence:** Unit 167, Available: Available now
- **Demand Evidence:** Velocity 0.9400
- **Semantic Evidence:** Match 0.4236, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action and features Shah Rukh Khan.

**Rejected Candidates (WHY NOT):**
- RRR: RRR: ranked below slate cutoff (score: 0.58 < cutoff: 0.68)
- Leo: Leo: ranked below slate cutoff (score: 0.57 < cutoff: 0.68)
- Gadar 2: Gadar 2: ranked below slate cutoff (score: 0.56 < cutoff: 0.68)
---

## Scenario E - Commercial Fallback (True Crime US SVOD)
**Transcript:**
```
Buyer: We're expanding our US SVOD platform. We really want True Crime documentaries. Budget is 50,000 USD.
Seller: Let me check what we have available for US SVOD in that genre.
```
**Extracted Brief:**
```json
{
  "buyer_name": null,
  "requested_by": null,
  "territory": "US",
  "platform": "SVOD",
  "channel_name": null,
  "rights_start": null,
  "rights_end": null,
  "exclusivity": null,
  "sublicensing_required": null,
  "language": null,
  "subtitles_required": null,
  "dubbing_required": null,
  "genres": [
    "Documentary",
    "True Crime"
  ],
  "content_preferences": "True Crime documentaries",
  "positive_preferences": [],
  "requested_talent": [],
  "talent_match_type": "ALL",
  "negative_preferences": [],
  "budget_max": 50000.0,
  "budget_currency": "USD",
  "budget_type": "hard_budget_cap",
  "title_requirements": null,
  "release_year_min": null,
  "release_year_max": null,
  "episode_from": null,
  "episode_to": null,
  "max_titles": 10,
  "audience_description": null,
  "similarity_titles": [],
  "semantic_intent": "True Crime documentaries",
  "unresolved_notes": [],
  "urgency": null,
  "rights_expiry_interest": false,
  "future_availability_ok": false,
  "bundle_intent": false,
  "bundle_size_preference": null,
  "include_buyer_history": false,
  "provenance": {
    "territory": "explicit",
    "platform": "explicit",
    "genres": "explicit",
    "budget_max": "explicit",
    "language": "unknown",
    "include_buyer_history": "unknown",
    "rights_start": "unknown",
    "rights_end": "unknown",
    "content_preferences": "explicit",
    "negative_preferences": "unknown",
    "audience_description": "unknown",
    "exclusivity": "unknown",
    "buyer_name": "unknown",
    "budget_type": "unknown",
    "release_year_min": "unknown",
    "release_year_max": "unknown",
    "positive_preferences": "unknown",
    "similarity_titles": "unknown",
    "urgency": "unknown",
    "semantic_intent": "explicit",
    "bundle_intent": "unknown",
    "rights_expiry_interest": "unknown"
  }
}
```
**Result:** COMMERCIAL_FALLBACK
### Stree 2 (Score: 0.4803, Role: commercial_alternative)
- **Rights Evidence:** Unit 5484, Available: Expiring soon (2026-10-22)
- **Demand Evidence:** Velocity 0.9000
- **Semantic Evidence:** Match 0.3020, Genre Match 0.0000
- **WHY THIS:** No direct Documentary + True Crime inventory was available. This alternative is surfaced because of strong commercial demand.
### Tiger 3 (Score: 0.4636, Role: commercial_alternative)
- **Rights Evidence:** Unit 7644, Available: Expiring soon (2026-10-28)
- **Demand Evidence:** Velocity 0.8200
- **Semantic Evidence:** Match 0.2972, Genre Match 0.0000
- **WHY THIS:** No direct Documentary + True Crime inventory was available. This alternative is surfaced because of strong commercial demand.
### Fighter (Score: 0.4472, Role: commercial_alternative)
- **Rights Evidence:** Unit 7599, Available: Expiring soon (2026-10-25)
- **Demand Evidence:** Velocity 0.7600
- **Semantic Evidence:** Match 0.2682, Genre Match 0.0000
- **WHY THIS:** No direct Documentary + True Crime inventory was available. This alternative is surfaced because of strong commercial demand.

**Rejected Candidates (WHY NOT):**
- Mortal Kombat II: Semantic match below minimum threshold
- Kalki 2898 AD: Semantic match below minimum threshold
- Red Destiny 22: Semantic match below minimum threshold
---

## Scenario F - Localization (French titles)
**Transcript:**
```
Buyer: We're a French streaming service (FR SVOD). We want a package of original French language titles. We can spend about 500,000 EUR for the bundle.
Seller: We have a great catalog of original French content available for SVOD.
```
**Extracted Brief:**
```json
{
  "buyer_name": null,
  "requested_by": null,
  "territory": "FR",
  "platform": "SVOD",
  "channel_name": null,
  "rights_start": null,
  "rights_end": null,
  "exclusivity": null,
  "sublicensing_required": null,
  "language": "French",
  "subtitles_required": null,
  "dubbing_required": null,
  "genres": [],
  "content_preferences": "Original French language titles",
  "positive_preferences": [],
  "requested_talent": [],
  "talent_match_type": "ALL",
  "negative_preferences": [],
  "budget_max": 500000.0,
  "budget_currency": "EUR",
  "budget_type": "soft_budget_target",
  "title_requirements": null,
  "release_year_min": null,
  "release_year_max": null,
  "episode_from": null,
  "episode_to": null,
  "max_titles": 10,
  "audience_description": null,
  "similarity_titles": [],
  "semantic_intent": null,
  "unresolved_notes": [],
  "urgency": null,
  "rights_expiry_interest": false,
  "future_availability_ok": false,
  "bundle_intent": true,
  "bundle_size_preference": null,
  "include_buyer_history": false,
  "provenance": {
    "territory": "explicit",
    "platform": "explicit",
    "genres": "unknown",
    "budget_max": "explicit",
    "language": "explicit",
    "include_buyer_history": "unknown",
    "rights_start": "unknown",
    "rights_end": "unknown",
    "content_preferences": "explicit",
    "negative_preferences": "unknown",
    "audience_description": "unknown",
    "exclusivity": "unknown",
    "buyer_name": "unknown",
    "budget_type": "unknown",
    "release_year_min": "unknown",
    "release_year_max": "unknown",
    "positive_preferences": "unknown",
    "similarity_titles": "unknown",
    "urgency": "unknown",
    "semantic_intent": "unknown",
    "bundle_intent": "explicit",
    "rights_expiry_interest": "unknown"
  }
}
```
**Result:** NO_MATCH

**Rejected Candidates (WHY NOT):**
- Spider-Man 2: Semantic match below minimum threshold
- Young Washington: Semantic match below minimum threshold
- Hidden Mission 93: Semantic match below minimum threshold
---

## Scenario G - Budget & Bundle (US Theatrical Mythological)
**Transcript:**
```
Buyer: We're a US distributor looking to pick up North American theatrical rights for Indian mythological films. We can spend around 2,000,000 USD for a package.
Seller: We have some massive mythological films open for US theatrical.
```
**Extracted Brief:**
```json
{
  "buyer_name": null,
  "requested_by": null,
  "territory": null,
  "platform": "THEATRICAL",
  "channel_name": null,
  "rights_start": null,
  "rights_end": null,
  "exclusivity": null,
  "sublicensing_required": null,
  "language": null,
  "subtitles_required": null,
  "dubbing_required": null,
  "genres": [],
  "content_preferences": "Indian mythological films",
  "positive_preferences": [
    "Indian mythological films"
  ],
  "requested_talent": [],
  "talent_match_type": "ALL",
  "negative_preferences": [],
  "budget_max": 2000000.0,
  "budget_currency": "USD",
  "budget_type": "soft_budget_target",
  "title_requirements": null,
  "release_year_min": null,
  "release_year_max": null,
  "episode_from": null,
  "episode_to": null,
  "max_titles": 10,
  "audience_description": null,
  "similarity_titles": [],
  "semantic_intent": "Indian mythological films",
  "unresolved_notes": [],
  "urgency": null,
  "rights_expiry_interest": false,
  "future_availability_ok": false,
  "bundle_intent": true,
  "bundle_size_preference": null,
  "include_buyer_history": false,
  "provenance": {
    "territory": "unknown",
    "platform": "explicit",
    "genres": "unknown",
    "budget_max": "explicit",
    "language": "unknown",
    "include_buyer_history": "unknown",
    "rights_start": "unknown",
    "rights_end": "unknown",
    "content_preferences": "explicit",
    "negative_preferences": "unknown",
    "audience_description": "unknown",
    "exclusivity": "unknown",
    "buyer_name": "unknown",
    "budget_type": "unknown",
    "release_year_min": "unknown",
    "release_year_max": "unknown",
    "positive_preferences": "explicit",
    "similarity_titles": "unknown",
    "urgency": "unknown",
    "semantic_intent": "explicit",
    "bundle_intent": "explicit",
    "rights_expiry_interest": "unknown"
  }
}
```
**Result:** DIRECT_SUCCESS
### Kalki 2898 AD (Score: 0.5740, Role: partial_match)
- **Rights Evidence:** Unit None, Available: 
- **Demand Evidence:** Velocity 0.9200
- **Semantic Evidence:** Match 0.5664, Genre Match 0.5000
- **WHY THIS:** Good structural fit for the buyer's this market THEATRICAL request because it aligns with the request.
### RRR (Score: 0.5756, Role: partial_match)
- **Rights Evidence:** Unit None, Available: 
- **Demand Evidence:** Velocity 0.9500
- **Semantic Evidence:** Match 0.5373, Genre Match 0.5000
- **WHY THIS:** Good structural fit for the buyer's this market THEATRICAL request because it aligns with the request.
### Kantara: Chapter 1 (Score: 0.5662, Role: partial_match)
- **Rights Evidence:** Unit None, Available: 
- **Demand Evidence:** Velocity 0.9000
- **Semantic Evidence:** Match 0.5413, Genre Match 0.5000
- **WHY THIS:** Good structural fit for the buyer's this market THEATRICAL request because it aligns with the request.
### Baahubali 2: The Conclusion (Score: 0.5687, Role: partial_match)
- **Rights Evidence:** Unit None, Available: 
- **Demand Evidence:** Velocity 0.9800
- **Semantic Evidence:** Match 0.4512, Genre Match 0.5000
- **WHY THIS:** Good structural fit for the buyer's this market THEATRICAL request because it aligns with the request.
### Stree 2 (Score: 0.5578, Role: partial_match)
- **Rights Evidence:** Unit None, Available: 
- **Demand Evidence:** Velocity 0.9000
- **Semantic Evidence:** Match 0.4853, Genre Match 0.5000
- **WHY THIS:** Good structural fit for the buyer's this market THEATRICAL request because it aligns with the request.
### KGF: Chapter 2 (Score: 0.5554, Role: partial_match)
- **Rights Evidence:** Unit None, Available: 
- **Demand Evidence:** Velocity 0.9300
- **Semantic Evidence:** Match 0.4291, Genre Match 0.5000
- **WHY THIS:** Eligible recommendation for the buyer's this market THEATRICAL request because it aligns with the request.
### Pushpa 2: The Rule (Score: 0.5558, Role: partial_match)
- **Rights Evidence:** Unit None, Available: 
- **Demand Evidence:** Velocity 0.9600
- **Semantic Evidence:** Match 0.3920, Genre Match 0.5000
- **WHY THIS:** Eligible recommendation for the buyer's this market THEATRICAL request because it aligns with the request.
### Leo (Score: 0.5436, Role: partial_match)
- **Rights Evidence:** Unit None, Available: 
- **Demand Evidence:** Velocity 0.8900
- **Semantic Evidence:** Match 0.4041, Genre Match 0.5000
- **WHY THIS:** Eligible recommendation for the buyer's this market THEATRICAL request because it aligns with the request.
### Salaar: Part 1 - Ceasefire (Score: 0.5389, Role: partial_match)
- **Rights Evidence:** Unit None, Available: 
- **Demand Evidence:** Velocity 0.8500
- **Semantic Evidence:** Match 0.4259, Genre Match 0.5000
- **WHY THIS:** Eligible recommendation for the buyer's this market THEATRICAL request because it aligns with the request.
### 2.0 (Score: 0.5404, Role: partial_match)
- **Rights Evidence:** Unit None, Available: 
- **Demand Evidence:** Velocity 0.8800
- **Semantic Evidence:** Match 0.3958, Genre Match 0.5000
- **WHY THIS:** Eligible recommendation for the buyer's this market THEATRICAL request because it aligns with the request.

**Rejected Candidates (WHY NOT):**
- Jawan: Max titles limit (10) reached by higher-ranked items
- Munjya: Max titles limit (10) reached by higher-ranked items
- Gadar 2: Max titles limit (10) reached by higher-ranked items
---

## Scenario H - Negative Preference (GB LINEAR Drama)
**Transcript:**
```
Buyer: We're programming a UK linear channel (GB LINEAR) and need some premium Drama titles. We don't want any action or horror.
Seller: Understood. Pure dramas for UK linear.
```
**Extracted Brief:**
```json
{
  "buyer_name": null,
  "requested_by": null,
  "territory": "GB",
  "platform": "LINEAR",
  "channel_name": null,
  "rights_start": null,
  "rights_end": null,
  "exclusivity": null,
  "sublicensing_required": null,
  "language": null,
  "subtitles_required": null,
  "dubbing_required": null,
  "genres": [
    "Drama"
  ],
  "content_preferences": "Premium Drama titles",
  "positive_preferences": [],
  "requested_talent": [],
  "talent_match_type": "ALL",
  "negative_preferences": [
    "action",
    "horror"
  ],
  "budget_max": null,
  "budget_currency": "USD",
  "budget_type": "unknown",
  "title_requirements": null,
  "release_year_min": null,
  "release_year_max": null,
  "episode_from": null,
  "episode_to": null,
  "max_titles": 10,
  "audience_description": null,
  "similarity_titles": [],
  "semantic_intent": "Premium drama titles for linear broadcast",
  "unresolved_notes": [],
  "urgency": null,
  "rights_expiry_interest": false,
  "future_availability_ok": false,
  "bundle_intent": false,
  "bundle_size_preference": null,
  "include_buyer_history": false,
  "provenance": {
    "territory": "explicit",
    "platform": "explicit",
    "genres": "explicit",
    "budget_max": "unknown",
    "language": "unknown",
    "include_buyer_history": "unknown",
    "rights_start": "unknown",
    "rights_end": "unknown",
    "content_preferences": "explicit",
    "negative_preferences": "explicit",
    "audience_description": "unknown",
    "exclusivity": "unknown",
    "buyer_name": "unknown",
    "budget_type": "unknown",
    "release_year_min": "unknown",
    "release_year_max": "unknown",
    "positive_preferences": "unknown",
    "similarity_titles": "unknown",
    "urgency": "unknown",
    "semantic_intent": "explicit",
    "bundle_intent": "unknown",
    "rights_expiry_interest": "unknown"
  }
}
```
**Result:** COMMERCIAL_FALLBACK
### Kalki 2898 AD (Score: 0.5105, Role: commercial_alternative)
- **Rights Evidence:** Unit 5584, Available: Expiring soon (2026-10-02)
- **Demand Evidence:** Velocity 0.9200
- **Semantic Evidence:** Match 0.3368, Genre Match 0.0000
- **WHY THIS:** No direct Drama inventory was available. This alternative is surfaced because of strong commercial demand.

**Rejected Candidates (WHY NOT):**
- Mortal Kombat II: Semantic match below minimum threshold
- Don't Say Good Luck: Semantic match below minimum threshold
- Red Destiny 22: Semantic match below minimum threshold
---

## Scenario I - Demand Driven (Global Hits)
**Transcript:**
```
Buyer: We need the biggest global hits you have for SVOD in Canada. We don't care about the genre, we just want the highest global demand and star power possible.
Seller: We can definitely provide our top-performing global blockbusters for Canadian SVOD.
```
**Extracted Brief:**
```json
{
  "buyer_name": null,
  "requested_by": null,
  "territory": "CA",
  "platform": "SVOD",
  "channel_name": null,
  "rights_start": null,
  "rights_end": null,
  "exclusivity": null,
  "sublicensing_required": null,
  "language": null,
  "subtitles_required": null,
  "dubbing_required": null,
  "genres": [],
  "content_preferences": "Biggest global hits with highest global demand and star power",
  "positive_preferences": [
    "global hits",
    "high global demand",
    "star power"
  ],
  "requested_talent": [],
  "talent_match_type": "ALL",
  "negative_preferences": [],
  "budget_max": null,
  "budget_currency": "USD",
  "budget_type": "unknown",
  "title_requirements": null,
  "release_year_min": null,
  "release_year_max": null,
  "episode_from": null,
  "episode_to": null,
  "max_titles": 10,
  "audience_description": null,
  "similarity_titles": [],
  "semantic_intent": "Top-performing global hits with maximum global demand and star power regardless of genre",
  "unresolved_notes": [],
  "urgency": null,
  "rights_expiry_interest": false,
  "future_availability_ok": false,
  "bundle_intent": false,
  "bundle_size_preference": null,
  "include_buyer_history": false,
  "provenance": {
    "territory": "explicit",
    "platform": "explicit",
    "genres": "unknown",
    "budget_max": "unknown",
    "language": "unknown",
    "include_buyer_history": "unknown",
    "rights_start": "unknown",
    "rights_end": "unknown",
    "content_preferences": "explicit",
    "negative_preferences": "unknown",
    "audience_description": "unknown",
    "exclusivity": "unknown",
    "buyer_name": "unknown",
    "budget_type": "unknown",
    "release_year_min": "unknown",
    "release_year_max": "unknown",
    "positive_preferences": "explicit",
    "similarity_titles": "unknown",
    "urgency": "unknown",
    "semantic_intent": "explicit",
    "bundle_intent": "unknown",
    "rights_expiry_interest": "unknown"
  }
}
```
**Result:** NO_MATCH

**Rejected Candidates (WHY NOT):**
---

## Scenario J - Future Window (Q4 2026)
**Transcript:**
```
Buyer: We are planning our Q4 2026 SVOD slate for India. We want Action blockbusters that become available after September 2026.
Seller: I'll filter our action slate for titles with rights starting late 2026.
```
**Extracted Brief:**
```json
{
  "buyer_name": null,
  "requested_by": null,
  "territory": "IN",
  "platform": "SVOD",
  "channel_name": null,
  "rights_start": "2026-10-01",
  "rights_end": null,
  "exclusivity": null,
  "sublicensing_required": null,
  "language": null,
  "subtitles_required": null,
  "dubbing_required": null,
  "genres": [
    "Action"
  ],
  "content_preferences": null,
  "positive_preferences": [
    "blockbusters"
  ],
  "requested_talent": [],
  "talent_match_type": "ALL",
  "negative_preferences": [],
  "budget_max": null,
  "budget_currency": "USD",
  "budget_type": "unknown",
  "title_requirements": null,
  "release_year_min": null,
  "release_year_max": null,
  "episode_from": null,
  "episode_to": null,
  "max_titles": 10,
  "audience_description": null,
  "similarity_titles": [],
  "semantic_intent": "Action blockbusters",
  "unresolved_notes": [],
  "urgency": null,
  "rights_expiry_interest": false,
  "future_availability_ok": true,
  "bundle_intent": false,
  "bundle_size_preference": null,
  "include_buyer_history": false,
  "provenance": {
    "territory": "explicit",
    "platform": "explicit",
    "genres": "explicit",
    "budget_max": "unknown",
    "language": "unknown",
    "include_buyer_history": "unknown",
    "rights_start": "inferred",
    "rights_end": "unknown",
    "content_preferences": "unknown",
    "negative_preferences": "unknown",
    "audience_description": "unknown",
    "exclusivity": "unknown",
    "buyer_name": "unknown",
    "budget_type": "unknown",
    "release_year_min": "unknown",
    "release_year_max": "unknown",
    "positive_preferences": "explicit",
    "similarity_titles": "unknown",
    "urgency": "unknown",
    "semantic_intent": "explicit",
    "bundle_intent": "unknown",
    "rights_expiry_interest": "unknown"
  }
}
```
**Result:** DIRECT_SUCCESS
### RRR (Score: 0.6090, Role: partial_match)
- **Rights Evidence:** Unit 14, Available: Available now
- **Demand Evidence:** Velocity 0.9500
- **Semantic Evidence:** Match 0.2867, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Period Action.
### Jawan (Score: 0.6090, Role: partial_match)
- **Rights Evidence:** Unit 167, Available: Available now
- **Demand Evidence:** Velocity 0.9400
- **Semantic Evidence:** Match 0.2997, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action.
### Leo (Score: 0.6064, Role: partial_match)
- **Rights Evidence:** Unit 138, Available: Available now
- **Demand Evidence:** Velocity 0.8900
- **Semantic Evidence:** Match 0.3494, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action.
### Salaar: Part 1 - Ceasefire (Score: 0.5884, Role: partial_match)
- **Rights Evidence:** Unit 63, Available: Available now
- **Demand Evidence:** Velocity 0.8500
- **Semantic Evidence:** Match 0.2825, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action.
### Tiger 3 (Score: 0.5858, Role: partial_match)
- **Rights Evidence:** Unit 354, Available: Available now
- **Demand Evidence:** Velocity 0.8200
- **Semantic Evidence:** Match 0.3054, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action.
### Gadar 2 (Score: 0.5856, Role: partial_match)
- **Rights Evidence:** Unit 288, Available: Available now
- **Demand Evidence:** Velocity 0.8400
- **Semantic Evidence:** Match 0.2771, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action Drama.
### Devara: Part 1 (Score: 0.5692, Role: partial_match)
- **Rights Evidence:** Unit 75, Available: Available now
- **Demand Evidence:** Velocity 0.7400
- **Semantic Evidence:** Match 0.3012, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action.
### Vikram Vedha (Hindi remake) (Score: 0.5514, Role: partial_match)
- **Rights Evidence:** Unit 7677, Available: Available from 2026-10-15
- **Demand Evidence:** Velocity 0.6500
- **Semantic Evidence:** Match 0.3028, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action Thriller.
### Game Changer (Score: 0.5466, Role: partial_match)
- **Rights Evidence:** Unit 210, Available: Available now
- **Demand Evidence:** Velocity 0.6800
- **Semantic Evidence:** Match 0.2304, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Political Action.
### AA22xA6 (Working Title) (Score: 0.5346, Role: partial_match)
- **Rights Evidence:** Unit 5322, Available: Expiring soon (2026-10-20)
- **Demand Evidence:** Velocity 0.5000
- **Semantic Evidence:** Match 0.3909, Genre Match 1.0000
- **WHY THIS:** Eligible recommendation for the buyer's IN SVOD request because it matches Action.

**Rejected Candidates (WHY NOT):**
- Stree 2: Excluded because max titles (10) was reached by higher-scoring titles
- Munjya: Excluded because max titles (10) was reached by higher-scoring titles
- Thug Life: Excluded because max titles (10) was reached by higher-scoring titles
---


