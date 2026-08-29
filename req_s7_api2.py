import requests, json
payload = {
    "brief_text": "Action packed sci-fi adventure with space travel.",
    "territory": "US", "platform": "SVOD",
    "content_preferences": "Space, aliens, futuristic"
}
res = requests.post("http://localhost:8000/api/v1/recommend", json=payload)
print(json.dumps(res.json(), indent=2))
