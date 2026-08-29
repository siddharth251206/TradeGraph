with open('src/engine/bundle_optimizer.py', encoding='windows-1252') as f:
    code = f.read()
code = code.replace('\"reason\": \"max_titles_reached\"', '\"reason\": f\"Max titles limit ({max_titles}) reached by higher-ranked items\"')
code = code.replace('\"reason\": \"currency_mismatch\"', '\"reason\": f\"Currency mismatch (engine expects {brief.budget_currency})\"')
code = code.replace('\"reason\": \"aggregate HARD_CAP exceeded\"', '\"reason\": f\"Adding this would exceed the budget cap of {budget_cap} {brief.budget_currency}\"')
code = code.replace('\"reason\": \"genre_limit_exceeded\"', '\"reason\": f\"Maximum allowed allocation for genre {primary_genre} was reached\"')
code = code.replace('\"reason\": \"lower ranking\"', '\"reason\": f\"Excluded because max titles ({max_titles}) was reached by higher-scoring titles\"')
with open('src/engine/bundle_optimizer.py', 'w', encoding='windows-1252') as f:
    f.write(code)
