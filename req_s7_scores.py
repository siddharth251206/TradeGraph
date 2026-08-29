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
    print("Recs:", len(res.get('slate', [])))
    print("Metadata extracted brief:")
    print(json.dumps(res.get('metadata', {}).get('extracted_brief_json'), indent=2))
