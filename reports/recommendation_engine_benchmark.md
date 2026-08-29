# Recommendation Engine Benchmark (12-Point Comprehensive Telemetry)

## Scenario 1: 1. Broad commercial request

**Brief JSON**:
```json
{
  "territory": "US",
  "platform": "RightsType.SVOD",
  "max_titles": "5",
  "provenance": "{}"
}
```

**1. FULL FUNNEL**

- Stage 2 Eligible: 66

- Post-Semantic / Scored: 66

- Final Slate Size: 5


**2. RIGHTS**

- Kalki 2898 AD: unit_id=5574, avail_id=5464, from=2026-02-25, to=2026-10-01, status=EXPIRING_SOON

- Stree 2: unit_id=5484, avail_id=5374, from=2026-02-04, to=2026-10-22, status=EXPIRING_SOON

- Tiger 3: unit_id=7644, avail_id=7534, from=2026-01-29, to=2026-10-28, status=EXPIRING_SOON

- Fighter: unit_id=7599, avail_id=7489, from=2026-02-01, to=2026-10-25, status=EXPIRING_SOON

- The Odyssey: unit_id=7779, avail_id=7669, from=2025-12-24, to=2026-12-03, status=AVAILABLE_NOW



**3. HARD GATES**

- Rejected in Stage 5: 0



**4. TALENT**

- Kalki 2898 AD: talent_match=0.5 (eligible=True, matched=[])

- Stree 2: talent_match=0.5 (eligible=True, matched=[])

- Tiger 3: talent_match=0.5 (eligible=True, matched=[])

- Fighter: talent_match=0.5 (eligible=True, matched=[])

- The Odyssey: talent_match=0.5 (eligible=True, matched=[])



**5. DEMAND**

- Kalki 2898 AD: demand=0.92, fallback=False, territory_specific=False

- Stree 2: demand=0.90, fallback=False, territory_specific=False

- Tiger 3: demand=0.82, fallback=False, territory_specific=False

- Fighter: demand=0.76, fallback=False, territory_specific=False

- The Odyssey: demand=0.87, fallback=False, territory_specific=False



**6. SEMANTIC**

- Kalki 2898 AD: semantic_match=0.50, fallback=True

- Stree 2: semantic_match=0.50, fallback=True

- Tiger 3: semantic_match=0.50, fallback=True

- Fighter: semantic_match=0.50, fallback=True

- The Odyssey: semantic_match=0.50, fallback=True



**7. SCORING (Breakdown)**

- Kalki 2898 AD: final=0.59 (semantic=0.50, demand=0.92, budget=0.80, buyer=0.50)

- Stree 2: final=0.58 (semantic=0.50, demand=0.90, budget=0.80, buyer=0.50)

- Tiger 3: final=0.57 (semantic=0.50, demand=0.82, budget=0.80, buyer=0.50)

- Fighter: final=0.55 (semantic=0.50, demand=0.76, budget=0.80, buyer=0.50)

- The Odyssey: final=0.54 (semantic=0.50, demand=0.87, budget=0.80, buyer=0.50)



**8. RANKING**

1. Kalki 2898 AD (role=partial_match)

2. Stree 2 (role=partial_match)

3. Tiger 3 (role=partial_match)

4. Fighter (role=partial_match)

5. The Odyssey (role=partial_match)



**9. BUDGET**

- No hard budget cap specified.



**10. STRATEGIC BUNDLE**

- Bundle Selection Mode: greedy_top_n

- Bundle Name: Recommended Bundle

- Titles Contained: 5

- Bundle Stop Reason: max_titles_reached



**11. SELLER EXPLAINABILITY**

**Status**: FAIL (Exception: 'Slate' object has no attribute 'explanations')

## Scenario 2: 2. Highly constrained request

**Brief JSON**:
```json
{
  "territory": "UK",
  "platform": "RightsType.LINEAR",
  "exclusivity": "ExclusivityType.EXCLUSIVE",
  "subtitles_required": "['English']",
  "requested_talent": "['Tom Cruise']",
  "negative_preferences": "['Horror']",
  "budget_max": "50000.0",
  "budget_currency": "EUR",
  "budget_type": "BudgetConstraintType.HARD_CAP",
  "provenance": "{}"
}
```

**1. FULL FUNNEL**

- Stage 2 Eligible: 0

- Post-Semantic / Scored: 0

- Final Slate Size: 0


**2. RIGHTS**

- No titles to show rights for.



**3. HARD GATES**

- Rejected in Stage 5: 0



**4. TALENT**

- No talent matching details.



**5. DEMAND**



**6. SEMANTIC**



**7. SCORING (Breakdown)**



**8. RANKING**



**9. BUDGET**

- Hard Cap: 50000.0 EUR

- Aggregate Cost: 0 EUR

- Passed Verification: YES



**10. STRATEGIC BUNDLE**

- No bundle generated.



**11. SELLER EXPLAINABILITY**

**Status**: FAIL (Exception: 'Slate' object has no attribute 'explanations')

## Scenario 3: 3. Exact talent-driven request

**Brief JSON**:
```json
{
  "territory": "DE",
  "platform": "RightsType.PAY_TV",
  "requested_talent": "['Christopher Nolan', 'Leonardo DiCaprio']",
  "talent_match_type": "ANY",
  "provenance": "{}"
}
```

**1. FULL FUNNEL**

- Stage 2 Eligible: 0

- Post-Semantic / Scored: 0

- Final Slate Size: 0


**2. RIGHTS**

- No titles to show rights for.



**3. HARD GATES**

- Rejected in Stage 5: 0



**4. TALENT**

- No talent matching details.



**5. DEMAND**



**6. SEMANTIC**



**7. SCORING (Breakdown)**



**8. RANKING**



**9. BUDGET**

- No hard budget cap specified.



**10. STRATEGIC BUNDLE**

- No bundle generated.



**11. SELLER EXPLAINABILITY**

**Status**: FAIL (Exception: 'Slate' object has no attribute 'explanations')

## Scenario 4: 4. Budget-constrained request

**Brief JSON**:
```json
{
  "territory": "US",
  "platform": "RightsType.SVOD",
  "budget_max": "15000.0",
  "budget_currency": "USD",
  "budget_type": "BudgetConstraintType.HARD_CAP",
  "max_titles": "3",
  "provenance": "{}"
}
```

**1. FULL FUNNEL**

- Stage 2 Eligible: 66

- Post-Semantic / Scored: 66

- Final Slate Size: 1


**2. RIGHTS**

- Mock Title 1: unit_id=6399, avail_id=6289, from=2026-02-07, to=2026-10-19, status=EXPIRING_SOON



**3. HARD GATES**

- Rejected in Stage 5: 62

  - Title 541: zero_score

  - Title 94: zero_score

  - Title 184: zero_score

  - Title 544: zero_score

  - Title 187: zero_score



**4. TALENT**

- Mock Title 1: talent_match=0.5 (eligible=True, matched=[])



**5. DEMAND**

- Mock Title 1: demand=0.50, fallback=True, territory_specific=False



**6. SEMANTIC**

- Mock Title 1: semantic_match=0.50, fallback=True



**7. SCORING (Breakdown)**

- Mock Title 1: final=0.48 (semantic=0.50, demand=0.50, budget=1.00, buyer=0.50)



**8. RANKING**

1. Mock Title 1 (role=partial_match)



**9. BUDGET**

- Hard Cap: 15000.0 USD

- Aggregate Cost: 14000.00 USD

- Passed Verification: YES



**10. STRATEGIC BUNDLE**

- Bundle Selection Mode: greedy_top_n

- Bundle Name: Recommended Bundle

- Titles Contained: 1

- Bundle Stop Reason: exhausted_eligible_list



**11. SELLER EXPLAINABILITY**

**Status**: FAIL (Exception: 'Slate' object has no attribute 'explanations')

## Scenario 5: 5. Rights/urgency request

**Brief JSON**:
```json
{
  "territory": "US",
  "platform": "RightsType.SVOD",
  "provenance": "{}"
}
```

**1. FULL FUNNEL**

- Stage 2 Eligible: 66

- Post-Semantic / Scored: 66

- Final Slate Size: 10


**2. RIGHTS**

- Kalki 2898 AD: unit_id=5574, avail_id=5464, from=2026-02-25, to=2026-10-01, status=EXPIRING_SOON

- Stree 2: unit_id=5484, avail_id=5374, from=2026-02-04, to=2026-10-22, status=EXPIRING_SOON

- Tiger 3: unit_id=7644, avail_id=7534, from=2026-01-29, to=2026-10-28, status=EXPIRING_SOON

- Fighter: unit_id=7599, avail_id=7489, from=2026-02-01, to=2026-10-25, status=EXPIRING_SOON

- The Odyssey: unit_id=7779, avail_id=7669, from=2025-12-24, to=2026-12-03, status=AVAILABLE_NOW

- Minions & Monsters: unit_id=7734, avail_id=7624, from=2025-12-27, to=2026-11-30, status=AVAILABLE_NOW

- Supergirl: unit_id=7824, avail_id=7714, from=2025-12-21, to=2026-12-06, status=AVAILABLE_NOW

- Spider-Man: No Way Home: unit_id=7869, avail_id=7759, from=2025-12-18, to=2026-12-09, status=AVAILABLE_NOW

- Backrooms: unit_id=7914, avail_id=7804, from=2025-12-15, to=2026-12-12, status=AVAILABLE_NOW

- Red Destiny 22: unit_id=7374, avail_id=7264, from=2026-02-25, to=2026-10-01, status=EXPIRING_SOON



**3. HARD GATES**

- Rejected in Stage 5: 0



**4. TALENT**

- Kalki 2898 AD: talent_match=0.5 (eligible=True, matched=[])

- Stree 2: talent_match=0.5 (eligible=True, matched=[])

- Tiger 3: talent_match=0.5 (eligible=True, matched=[])

- Fighter: talent_match=0.5 (eligible=True, matched=[])

- The Odyssey: talent_match=0.5 (eligible=True, matched=[])

- Minions & Monsters: talent_match=0.5 (eligible=True, matched=[])

- Supergirl: talent_match=0.5 (eligible=True, matched=[])

- Spider-Man: No Way Home: talent_match=0.5 (eligible=True, matched=[])

- Backrooms: talent_match=0.5 (eligible=True, matched=[])

- Red Destiny 22: talent_match=0.5 (eligible=True, matched=[])



**5. DEMAND**

- Kalki 2898 AD: demand=0.92, fallback=False, territory_specific=False

- Stree 2: demand=0.90, fallback=False, territory_specific=False

- Tiger 3: demand=0.82, fallback=False, territory_specific=False

- Fighter: demand=0.76, fallback=False, territory_specific=False

- The Odyssey: demand=0.87, fallback=False, territory_specific=False

- Minions & Monsters: demand=0.85, fallback=False, territory_specific=False

- Supergirl: demand=0.73, fallback=False, territory_specific=False

- Spider-Man: No Way Home: demand=0.59, fallback=False, territory_specific=False

- Backrooms: demand=0.55, fallback=False, territory_specific=False

- Red Destiny 22: demand=0.50, fallback=True, territory_specific=False



**6. SEMANTIC**

- Kalki 2898 AD: semantic_match=0.50, fallback=True

- Stree 2: semantic_match=0.50, fallback=True

- Tiger 3: semantic_match=0.50, fallback=True

- Fighter: semantic_match=0.50, fallback=True

- The Odyssey: semantic_match=0.50, fallback=True

- Minions & Monsters: semantic_match=0.50, fallback=True

- Supergirl: semantic_match=0.50, fallback=True

- Spider-Man: No Way Home: semantic_match=0.50, fallback=True

- Backrooms: semantic_match=0.50, fallback=True

- Red Destiny 22: semantic_match=0.50, fallback=True



**7. SCORING (Breakdown)**

- Kalki 2898 AD: final=0.59 (semantic=0.50, demand=0.92, budget=0.80, buyer=0.50)

- Stree 2: final=0.58 (semantic=0.50, demand=0.90, budget=0.80, buyer=0.50)

- Tiger 3: final=0.57 (semantic=0.50, demand=0.82, budget=0.80, buyer=0.50)

- Fighter: final=0.55 (semantic=0.50, demand=0.76, budget=0.80, buyer=0.50)

- The Odyssey: final=0.54 (semantic=0.50, demand=0.87, budget=0.80, buyer=0.50)

- Minions & Monsters: final=0.54 (semantic=0.50, demand=0.85, budget=0.80, buyer=0.50)

- Supergirl: final=0.52 (semantic=0.50, demand=0.73, budget=0.80, buyer=0.50)

- Spider-Man: No Way Home: final=0.49 (semantic=0.50, demand=0.59, budget=0.80, buyer=0.50)

- Backrooms: final=0.48 (semantic=0.50, demand=0.55, budget=0.80, buyer=0.50)

- Red Destiny 22: final=0.47 (semantic=0.50, demand=0.50, budget=0.80, buyer=0.50)



**8. RANKING**

1. Kalki 2898 AD (role=partial_match)

2. Stree 2 (role=partial_match)

3. Tiger 3 (role=partial_match)

4. Fighter (role=partial_match)

5. The Odyssey (role=partial_match)

6. Minions & Monsters (role=partial_match)

7. Supergirl (role=partial_match)

8. Spider-Man: No Way Home (role=partial_match)

9. Backrooms (role=partial_match)

10. Red Destiny 22 (role=partial_match)



**9. BUDGET**

- No hard budget cap specified.



**10. STRATEGIC BUNDLE**

- Bundle Selection Mode: greedy_top_n

- Bundle Name: Recommended Bundle

- Titles Contained: 10

- Bundle Stop Reason: max_titles_reached



**11. SELLER EXPLAINABILITY**

**Status**: FAIL (Exception: 'Slate' object has no attribute 'explanations')

## Scenario 6: 6. Demand-driven request

**Brief JSON**:
```json
{
  "territory": "IN",
  "platform": "RightsType.SVOD",
  "provenance": "{}"
}
```

**1. FULL FUNNEL**

- Stage 2 Eligible: 74

- Post-Semantic / Scored: 74

- Final Slate Size: 10


**2. RIGHTS**

- RRR: unit_id=14, avail_id=14, from=2024-05-04, to=2029-05-03, status=AVAILABLE_NOW

- Jawan: unit_id=167, avail_id=167, from=2024-02-05, to=2029-02-03, status=AVAILABLE_NOW

- Kantara: Chapter 1: unit_id=128, avail_id=128, from=2023-07-28, to=2028-07-26, status=AVAILABLE_NOW

- Stree 2: unit_id=275, avail_id=275, from=2024-06-26, to=2027-06-26, status=AVAILABLE_NOW

- Leo: unit_id=138, avail_id=138, from=2024-12-10, to=2026-12-10, status=AVAILABLE_NOW

- Salaar: Part 1 - Ceasefire: unit_id=63, avail_id=63, from=2024-03-15, to=2027-03-15, status=AVAILABLE_NOW

- Gadar 2: unit_id=288, avail_id=288, from=2023-11-14, to=2028-11-12, status=AVAILABLE_NOW

- Spider-Man: Brand New Day: unit_id=7707, avail_id=7597, from=2025-12-29, to=2026-11-28, status=AVAILABLE_NOW

- Tiger 3: unit_id=354, avail_id=354, from=2023-02-18, to=2028-02-17, status=AVAILABLE_NOW

- Devara: Part 1: unit_id=75, avail_id=75, from=2023-04-11, to=2028-04-09, status=AVAILABLE_NOW



**3. HARD GATES**

- Rejected in Stage 5: 0



**4. TALENT**

- RRR: talent_match=0.5 (eligible=True, matched=[])

- Jawan: talent_match=0.5 (eligible=True, matched=[])

- Kantara: Chapter 1: talent_match=0.5 (eligible=True, matched=[])

- Stree 2: talent_match=0.5 (eligible=True, matched=[])

- Leo: talent_match=0.5 (eligible=True, matched=[])

- Salaar: Part 1 - Ceasefire: talent_match=0.5 (eligible=True, matched=[])

- Gadar 2: talent_match=0.5 (eligible=True, matched=[])

- Spider-Man: Brand New Day: talent_match=0.5 (eligible=True, matched=[])

- Tiger 3: talent_match=0.5 (eligible=True, matched=[])

- Devara: Part 1: talent_match=0.5 (eligible=True, matched=[])



**5. DEMAND**

- RRR: demand=0.95, fallback=False, territory_specific=False

- Jawan: demand=0.94, fallback=False, territory_specific=False

- Kantara: Chapter 1: demand=0.90, fallback=False, territory_specific=False

- Stree 2: demand=0.90, fallback=False, territory_specific=False

- Leo: demand=0.89, fallback=False, territory_specific=False

- Salaar: Part 1 - Ceasefire: demand=0.85, fallback=False, territory_specific=False

- Gadar 2: demand=0.84, fallback=False, territory_specific=False

- Spider-Man: Brand New Day: demand=0.98, fallback=False, territory_specific=False

- Tiger 3: demand=0.82, fallback=False, territory_specific=False

- Devara: Part 1: demand=0.74, fallback=False, territory_specific=False



**6. SEMANTIC**

- RRR: semantic_match=0.50, fallback=True

- Jawan: semantic_match=0.50, fallback=True

- Kantara: Chapter 1: semantic_match=0.50, fallback=True

- Stree 2: semantic_match=0.50, fallback=True

- Leo: semantic_match=0.50, fallback=True

- Salaar: Part 1 - Ceasefire: semantic_match=0.50, fallback=True

- Gadar 2: semantic_match=0.50, fallback=True

- Spider-Man: Brand New Day: semantic_match=0.50, fallback=True

- Tiger 3: semantic_match=0.50, fallback=True

- Devara: Part 1: semantic_match=0.50, fallback=True



**7. SCORING (Breakdown)**

- RRR: final=0.59 (semantic=0.50, demand=0.95, budget=0.80, buyer=0.50)

- Jawan: final=0.59 (semantic=0.50, demand=0.94, budget=0.80, buyer=0.50)

- Kantara: Chapter 1: final=0.58 (semantic=0.50, demand=0.90, budget=0.80, buyer=0.50)

- Stree 2: final=0.58 (semantic=0.50, demand=0.90, budget=0.80, buyer=0.50)

- Leo: final=0.58 (semantic=0.50, demand=0.89, budget=0.80, buyer=0.50)

- Salaar: Part 1 - Ceasefire: final=0.57 (semantic=0.50, demand=0.85, budget=0.80, buyer=0.50)

- Gadar 2: final=0.57 (semantic=0.50, demand=0.84, budget=0.80, buyer=0.50)

- Spider-Man: Brand New Day: final=0.57 (semantic=0.50, demand=0.98, budget=0.80, buyer=0.50)

- Tiger 3: final=0.57 (semantic=0.50, demand=0.82, budget=0.80, buyer=0.50)

- Devara: Part 1: final=0.55 (semantic=0.50, demand=0.74, budget=0.80, buyer=0.50)



**8. RANKING**

1. RRR (role=partial_match)

2. Jawan (role=partial_match)

3. Kantara: Chapter 1 (role=partial_match)

4. Stree 2 (role=partial_match)

5. Leo (role=partial_match)

6. Salaar: Part 1 - Ceasefire (role=partial_match)

7. Gadar 2 (role=partial_match)

8. Spider-Man: Brand New Day (role=partial_match)

9. Tiger 3 (role=partial_match)

10. Devara: Part 1 (role=partial_match)



**9. BUDGET**

- No hard budget cap specified.



**10. STRATEGIC BUNDLE**

- Bundle Selection Mode: greedy_top_n

- Bundle Name: Recommended Bundle

- Titles Contained: 10

- Bundle Stop Reason: max_titles_reached



**11. SELLER EXPLAINABILITY**

**Status**: FAIL (Exception: 'Slate' object has no attribute 'explanations')

## Scenario 7: 7. Semantic/content request

**Brief JSON**:
```json
{
  "territory": "US",
  "platform": "RightsType.SVOD",
  "content_preferences": "Space, aliens, futuristic",
  "semantic_intent": "Action packed sci-fi adventure with space travel",
  "provenance": "{}"
}
```

**1. FULL FUNNEL**

- Stage 2 Eligible: 66

- Post-Semantic / Scored: 66

- Final Slate Size: 10


**2. RIGHTS**

- Kalki 2898 AD: unit_id=5574, avail_id=5464, from=2026-02-25, to=2026-10-01, status=EXPIRING_SOON

- Stree 2: unit_id=5484, avail_id=5374, from=2026-02-04, to=2026-10-22, status=EXPIRING_SOON

- Tiger 3: unit_id=7644, avail_id=7534, from=2026-01-29, to=2026-10-28, status=EXPIRING_SOON

- Fighter: unit_id=7599, avail_id=7489, from=2026-02-01, to=2026-10-25, status=EXPIRING_SOON

- The Odyssey: unit_id=7779, avail_id=7669, from=2025-12-24, to=2026-12-03, status=AVAILABLE_NOW

- Minions & Monsters: unit_id=7734, avail_id=7624, from=2025-12-27, to=2026-11-30, status=AVAILABLE_NOW

- Supergirl: unit_id=7824, avail_id=7714, from=2025-12-21, to=2026-12-06, status=AVAILABLE_NOW

- Spider-Man: No Way Home: unit_id=7869, avail_id=7759, from=2025-12-18, to=2026-12-09, status=AVAILABLE_NOW

- Backrooms: unit_id=7914, avail_id=7804, from=2025-12-15, to=2026-12-12, status=AVAILABLE_NOW

- Red Destiny 22: unit_id=7374, avail_id=7264, from=2026-02-25, to=2026-10-01, status=EXPIRING_SOON



**3. HARD GATES**

- Rejected in Stage 5: 0



**4. TALENT**

- Kalki 2898 AD: talent_match=0.5 (eligible=True, matched=[])

- Stree 2: talent_match=0.5 (eligible=True, matched=[])

- Tiger 3: talent_match=0.5 (eligible=True, matched=[])

- Fighter: talent_match=0.5 (eligible=True, matched=[])

- The Odyssey: talent_match=0.5 (eligible=True, matched=[])

- Minions & Monsters: talent_match=0.5 (eligible=True, matched=[])

- Supergirl: talent_match=0.5 (eligible=True, matched=[])

- Spider-Man: No Way Home: talent_match=0.5 (eligible=True, matched=[])

- Backrooms: talent_match=0.5 (eligible=True, matched=[])

- Red Destiny 22: talent_match=0.5 (eligible=True, matched=[])



**5. DEMAND**

- Kalki 2898 AD: demand=0.92, fallback=False, territory_specific=False

- Stree 2: demand=0.90, fallback=False, territory_specific=False

- Tiger 3: demand=0.82, fallback=False, territory_specific=False

- Fighter: demand=0.76, fallback=False, territory_specific=False

- The Odyssey: demand=0.87, fallback=False, territory_specific=False

- Minions & Monsters: demand=0.85, fallback=False, territory_specific=False

- Supergirl: demand=0.73, fallback=False, territory_specific=False

- Spider-Man: No Way Home: demand=0.59, fallback=False, territory_specific=False

- Backrooms: demand=0.55, fallback=False, territory_specific=False

- Red Destiny 22: demand=0.50, fallback=True, territory_specific=False



**6. SEMANTIC**

- Kalki 2898 AD: semantic_match=0.50, fallback=True

- Stree 2: semantic_match=0.50, fallback=True

- Tiger 3: semantic_match=0.50, fallback=True

- Fighter: semantic_match=0.50, fallback=True

- The Odyssey: semantic_match=0.50, fallback=True

- Minions & Monsters: semantic_match=0.50, fallback=True

- Supergirl: semantic_match=0.50, fallback=True

- Spider-Man: No Way Home: semantic_match=0.50, fallback=True

- Backrooms: semantic_match=0.50, fallback=True

- Red Destiny 22: semantic_match=0.50, fallback=True



**7. SCORING (Breakdown)**

- Kalki 2898 AD: final=0.59 (semantic=0.50, demand=0.92, budget=0.80, buyer=0.50)

- Stree 2: final=0.58 (semantic=0.50, demand=0.90, budget=0.80, buyer=0.50)

- Tiger 3: final=0.57 (semantic=0.50, demand=0.82, budget=0.80, buyer=0.50)

- Fighter: final=0.55 (semantic=0.50, demand=0.76, budget=0.80, buyer=0.50)

- The Odyssey: final=0.54 (semantic=0.50, demand=0.87, budget=0.80, buyer=0.50)

- Minions & Monsters: final=0.54 (semantic=0.50, demand=0.85, budget=0.80, buyer=0.50)

- Supergirl: final=0.52 (semantic=0.50, demand=0.73, budget=0.80, buyer=0.50)

- Spider-Man: No Way Home: final=0.49 (semantic=0.50, demand=0.59, budget=0.80, buyer=0.50)

- Backrooms: final=0.48 (semantic=0.50, demand=0.55, budget=0.80, buyer=0.50)

- Red Destiny 22: final=0.47 (semantic=0.50, demand=0.50, budget=0.80, buyer=0.50)



**8. RANKING**

1. Kalki 2898 AD (role=partial_match)

2. Stree 2 (role=partial_match)

3. Tiger 3 (role=partial_match)

4. Fighter (role=partial_match)

5. The Odyssey (role=partial_match)

6. Minions & Monsters (role=partial_match)

7. Supergirl (role=partial_match)

8. Spider-Man: No Way Home (role=partial_match)

9. Backrooms (role=partial_match)

10. Red Destiny 22 (role=partial_match)



**9. BUDGET**

- No hard budget cap specified.



**10. STRATEGIC BUNDLE**

- Bundle Selection Mode: greedy_top_n

- Bundle Name: Recommended Bundle

- Titles Contained: 10

- Bundle Stop Reason: max_titles_reached



**11. SELLER EXPLAINABILITY**

**Status**: FAIL (Exception: 'Slate' object has no attribute 'explanations')

## Scenario 8: 8. Negative-preference request

**Brief JSON**:
```json
{
  "territory": "US",
  "platform": "RightsType.LINEAR",
  "negative_preferences": "['Comedy', 'Romance', 'Documentary']",
  "provenance": "{}"
}
```

**1. FULL FUNNEL**

- Stage 2 Eligible: 9

- Post-Semantic / Scored: 9

- Final Slate Size: 8


**2. RIGHTS**

- Pathaan: unit_id=5290, avail_id=5180, from=2026-02-07, to=2026-10-19, status=EXPIRING_SOON

- Salaar: Part 1 - Ceasefire: unit_id=5005, avail_id=4895, from=2026-02-19, to=2026-10-07, status=EXPIRING_SOON

- Singham Again: unit_id=5050, avail_id=4940, from=2026-02-16, to=2026-10-10, status=EXPIRING_SOON

- Thug Life: unit_id=5245, avail_id=5135, from=2026-02-10, to=2026-10-16, status=EXPIRING_SOON

- The Sheep Detectives: unit_id=4930, avail_id=4820, from=2026-02-25, to=2026-10-01, status=EXPIRING_SOON

- Scary Movie: unit_id=4975, avail_id=4865, from=2026-02-22, to=2026-10-04, status=EXPIRING_SOON

- The Avengers: unit_id=5095, avail_id=4985, from=2026-02-19, to=2026-10-07, status=EXPIRING_SOON

- Mock Title 1: unit_id=5065, avail_id=4955, from=2026-01-29, to=2026-10-28, status=EXPIRING_SOON



**3. HARD GATES**

- Rejected in Stage 5: 1

  - Title 114: zero_score



**4. TALENT**

- Pathaan: talent_match=0.5 (eligible=True, matched=[])

- Salaar: Part 1 - Ceasefire: talent_match=0.5 (eligible=True, matched=[])

- Singham Again: talent_match=0.5 (eligible=True, matched=[])

- Thug Life: talent_match=0.5 (eligible=True, matched=[])

- The Sheep Detectives: talent_match=0.5 (eligible=True, matched=[])

- Scary Movie: talent_match=0.5 (eligible=True, matched=[])

- The Avengers: talent_match=0.5 (eligible=True, matched=[])

- Mock Title 1: talent_match=0.5 (eligible=True, matched=[])



**5. DEMAND**

- Pathaan: demand=0.96, fallback=False, territory_specific=False

- Salaar: Part 1 - Ceasefire: demand=0.85, fallback=False, territory_specific=False

- Singham Again: demand=0.76, fallback=False, territory_specific=False

- Thug Life: demand=0.65, fallback=False, territory_specific=False

- The Sheep Detectives: demand=0.50, fallback=True, territory_specific=False

- Scary Movie: demand=0.50, fallback=True, territory_specific=False

- The Avengers: demand=0.50, fallback=True, territory_specific=False

- Mock Title 1: demand=0.50, fallback=True, territory_specific=False



**6. SEMANTIC**

- Pathaan: semantic_match=0.50, fallback=True

- Salaar: Part 1 - Ceasefire: semantic_match=0.50, fallback=True

- Singham Again: semantic_match=0.50, fallback=True

- Thug Life: semantic_match=0.50, fallback=True

- The Sheep Detectives: semantic_match=0.50, fallback=True

- Scary Movie: semantic_match=0.50, fallback=True

- The Avengers: semantic_match=0.50, fallback=True

- Mock Title 1: semantic_match=0.50, fallback=True



**7. SCORING (Breakdown)**

- Pathaan: final=0.59 (semantic=0.50, demand=0.96, budget=0.80, buyer=0.50)

- Salaar: Part 1 - Ceasefire: final=0.57 (semantic=0.50, demand=0.85, budget=0.80, buyer=0.50)

- Singham Again: final=0.55 (semantic=0.50, demand=0.76, budget=0.80, buyer=0.50)

- Thug Life: final=0.53 (semantic=0.50, demand=0.65, budget=0.80, buyer=0.50)

- The Sheep Detectives: final=0.47 (semantic=0.50, demand=0.50, budget=0.80, buyer=0.50)

- Scary Movie: final=0.47 (semantic=0.50, demand=0.50, budget=0.80, buyer=0.50)

- The Avengers: final=0.47 (semantic=0.50, demand=0.50, budget=0.80, buyer=0.50)

- Mock Title 1: final=0.47 (semantic=0.50, demand=0.50, budget=0.80, buyer=0.50)



**8. RANKING**

1. Pathaan (role=partial_match)

2. Salaar: Part 1 - Ceasefire (role=partial_match)

3. Singham Again (role=partial_match)

4. Thug Life (role=partial_match)

5. The Sheep Detectives (role=partial_match)

6. Scary Movie (role=partial_match)

7. The Avengers (role=partial_match)

8. Mock Title 1 (role=partial_match)



**9. BUDGET**

- No hard budget cap specified.



**10. STRATEGIC BUNDLE**

- Bundle Selection Mode: greedy_top_n

- Bundle Name: Recommended Bundle

- Titles Contained: 8

- Bundle Stop Reason: exhausted_eligible_list



**11. SELLER EXPLAINABILITY**

**Status**: FAIL (Exception: 'Slate' object has no attribute 'explanations')

## Scenario 9: 9. Strategic bundle request

**Brief JSON**:
```json
{
  "territory": "FR",
  "platform": "RightsType.SVOD",
  "budget_max": "100000.0",
  "budget_currency": "EUR",
  "budget_type": "BudgetConstraintType.HARD_CAP",
  "max_titles": "4",
  "bundle_intent": "True",
  "provenance": "{}"
}
```

**1. FULL FUNNEL**

- Stage 2 Eligible: 67

- Post-Semantic / Scored: 67

- Final Slate Size: 0


**2. RIGHTS**

- No titles to show rights for.



**3. HARD GATES**

- Rejected in Stage 5: 67

  - Title 360: zero_score

  - Title 540: zero_score

  - Title 363: zero_score

  - Title 183: zero_score

  - Title 1353: zero_score



**4. TALENT**

- No talent matching details.



**5. DEMAND**



**6. SEMANTIC**



**7. SCORING (Breakdown)**



**8. RANKING**



**9. BUDGET**

- Hard Cap: 100000.0 EUR

- Aggregate Cost: 0 EUR

- Passed Verification: YES



**10. STRATEGIC BUNDLE**

- Bundle Selection Mode: strategic_value_function

- Bundle Name: Recommended Bundle

- Titles Contained: 0

- Bundle Stop Reason: no_candidates



**11. SELLER EXPLAINABILITY**

**Status**: FAIL (Exception: 'Slate' object has no attribute 'explanations')

## Scenario 10: 10. No/weak-match scenario

**Brief JSON**:
```json
{
  "territory": "US",
  "platform": "RightsType.SVOD",
  "exclusivity": "ExclusivityType.EXCLUSIVE",
  "budget_max": "100.0",
  "budget_currency": "USD",
  "budget_type": "BudgetConstraintType.HARD_CAP",
  "release_year_min": "2028",
  "provenance": "{}"
}
```

**1. FULL FUNNEL**

- Stage 2 Eligible: 261

- Post-Semantic / Scored: 0

- Final Slate Size: 0


**2. RIGHTS**

- No titles to show rights for.



**3. HARD GATES**

- Rejected in Stage 5: 0



**4. TALENT**

- No talent matching details.



**5. DEMAND**



**6. SEMANTIC**



**7. SCORING (Breakdown)**



**8. RANKING**



**9. BUDGET**

- Hard Cap: 100.0 USD

- Aggregate Cost: 0 USD

- Passed Verification: YES



**10. STRATEGIC BUNDLE**

- No bundle generated.



**11. SELLER EXPLAINABILITY**

**Status**: FAIL (Exception: 'Slate' object has no attribute 'explanations')
