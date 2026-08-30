import requests
import time
from sqlalchemy import text
from src.db.session import SessionLocal

db = SessionLocal()

def get_counts():
    return {
        "RightsEvaluationLog": db.execute(text("SELECT COUNT(*) FROM rights_evaluation_log")).scalar(),
        "RecommendationRequest": db.execute(text("SELECT COUNT(*) FROM recommendation_requests")).scalar(),
        "RecommendationResult": db.execute(text("SELECT COUNT(*) FROM recommendation_results")).scalar(),
        "Conversation": db.execute(text("SELECT COUNT(*) FROM conversations")).scalar(),
    }

counts_before = get_counts()
print(f"Before: {counts_before}")

payload = {
  "brief_text": "Buyer wants a massive pan-India action blockbuster for Indian SVOD.",
  "territory": "IN",
  "platform": "SVOD",
  "genres": ["Action", "Period Action", "Pan-India"],
  "budget_max": 300000,
  "budget_currency": "USD",
  "budget_type": "hard_budget_cap",
  "bundle_intent": True
}

# Wait a second in case uvicorn is still booting
time.sleep(3)

print("Sending POST /api/v1/recommend")
try:
    resp = requests.post("http://127.0.0.1:8000/api/v1/recommend", json=payload, timeout=20)
    print(f"Status: {resp.status_code}")
    if resp.status_code == 200:
        data = resp.json()
        print(f"Latency: {data.get('pipeline_ms')}ms")
        print(f"Request ID: {data.get('request_id')}")
        slate = data.get('slate', [])
        for i, t in enumerate(slate[:3]):
            print(f"  Title {i+1}: {t.get('title_name')} (ID: {t.get('title_id')})")
    else:
        print(resp.text)
except Exception as e:
    print(f"Error: {e}")

counts_after = get_counts()
print(f"After: {counts_after}")

print("Differences:")
for k in counts_before:
    print(f"  {k}: {counts_after[k] - counts_before[k]}")

