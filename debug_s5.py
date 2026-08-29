import requests

API_URL = "http://localhost:8000/api/v1/recommend"

res = requests.post(API_URL, json={
    "brief_text": "Urgent window starting immediately in US SVOD.",
    "territory": "US", "platform": "SVOD", 
    "window_start": "2026-08-29"
})

data = res.json()
print("Metadata:", data.get('metadata'))
print("Slate Empty Reason:", data.get('slate_empty_reason'))
print("Warnings:", data.get('warnings'))

# Scenario 9 too
res9 = requests.post(API_URL, json={
    "brief_text": "Strategic bundle for US, maximum $150k.",
    "territory": "US", "platform": "SVOD",
    "budget_max": 150000.0, "budget_currency": "USD", "budget_type": "hard_budget_cap",
    "max_titles": 8
})
data9 = res9.json()
print("\nS9 Slate empty reason:", data9.get('slate_empty_reason'))
