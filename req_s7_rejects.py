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
    meta = res.get('metadata', {})
    meta_extra = meta.get('raw_llm_output', None)
    # The API doesn't expose stage5_rejected_candidates in metadata, does it?
    # Wait, earlier I outputted it when pipeline was run directly, but not over API.
