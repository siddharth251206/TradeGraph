import requests
import json

payload = {
  "territory": "GB",
  "platform": "SVOD",
  "rights_start": "2026-10-01",
  "rights_end": "2028-10-01",
  "exclusivity": "Non-Exclusive",
  "budget_max": 250000,
  "budget_currency": "USD",
  "genres": [
    "Action",
    "Thriller",
    "Crime"
  ],
  "content_type": [
    "Feature Film"
  ],
  "target_demographics": [
    "18-34",
    "Male Skewing"
  ],
  "talent_preferences": [
    "Liam Neeson",
    "Jason Statham"
  ],
  "creative_tags": [
    "Revenge",
    "Heist",
    "High Octane"
  ]
}

res = requests.post("http://127.0.0.1:8002/run_with_verification", json=payload)
print(res.status_code)
try:
    print(json.dumps(res.json(), indent=2)[:500])
except Exception as e:
    print("Response wasn't JSON:", res.text[:500])
