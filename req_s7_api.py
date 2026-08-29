import requests, json
API_URL = "http://localhost:8000/api/v1/recommend"
payload = {
    "brief_text": "Action packed sci-fi adventure with space travel.",
    "territory": "US", "platform": "SVOD",
    "content_preferences": "Space, aliens, futuristic"
}
resp = requests.post(API_URL, json=payload, headers={"Content-Type": "application/json"})
if resp.status_code == 200:
    res = resp.json()
    print("Recs:", len(res.get('recommendations', [])))
    print("Metadata:", json.dumps(res.get('metadata', {}), indent=2))
else:
    print(resp.status_code, resp.text)
