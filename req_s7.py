import requests, json
API_URL = "http://localhost:8000/api/v1/recommend"
from src.engine.brief import StructuredBrief
b7 = StructuredBrief(territory="US", platform="SVOD", 
    content_preferences="Space, aliens, futuristic",
    semantic_intent="Action packed sci-fi adventure with space travel."
)
req = {k: str(v) for k, v in b7.model_dump(exclude_unset=True).items()}
resp = requests.post(API_URL, json=req, headers={"Content-Type": "application/json"})
if resp.status_code == 200:
    res = resp.json()
    print("Recs:", len(res.get('recommendations', [])))
    print("Scores:")
    for r in res.get('recommendations', []):
        print(r['title_name'], r.get('final_score'), r.get('semantic_match'))
else:
    print(resp.status_code, resp.text)
