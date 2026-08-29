import re

with open('src/engine/bundle_optimizer.py', 'r', encoding='windows-1252') as f:
    text = f.read()

text = text.replace('"reason": "lower ranking"', 
                    '"reason": f"Excluded because it ranked lower, and max_titles cap ({max_titles}) was reached."')
text = text.replace('"reason": "max_titles_reached"', 
                    '"reason": f"Excluded because it ranked lower in bundle value, and max_titles cap ({max_titles}) was reached."')
text = text.replace('"reason": "currency_mismatch"', 
                    '"reason": f"Currency mismatch: Candidate currency ({candidate.currency}) does not match budget currency ({brief.budget_currency})."')
text = text.replace('"reason": "aggregate HARD_CAP exceeded"', 
                    '"reason": f"Adding this candidate (price {candidate.price}) would exceed the aggregate hard budget cap ({budget_cap})."')
text = text.replace('"reason": "genre_limit_exceeded"', 
                    '"reason": f"Genre diversity limit reached. Max {max_allowed_per_genre} titles allowed per genre."')

with open('src/engine/bundle_optimizer.py', 'w', encoding='utf-8') as f:
    f.write(text)
