import requests, json
from datetime import date
payload = {
    "brief_text": "Strategic bundle for US, maximum $150k.",
    "territory": "US", "platform": "SVOD",
    "budget_max": 150000.0, "budget_currency": "USD", "budget_type": "hard_budget_cap",
    "max_titles": 8
}
res = requests.post("http://localhost:8000/api/v1/recommend", json=payload)
print(json.dumps(res.json(), indent=2))
