import requests, json
payload = {
    "brief_text": "Linear free TV for Australia, needs family programming.",
    "territory": "AU", "platform": "LINEAR", "genres": ["Family"]
}
res = requests.post("http://localhost:8000/api/v1/recommend", json=payload)
print(json.dumps(res.json(), indent=2))
