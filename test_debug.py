import requests

brief_data = {
    "territory": "AE",
    "platform": "SVOD",
    "bundle_intent": True,
    "max_titles": 3,
    "budget_type": "HARD_CAP",
    "budget_max": 200000.0,
    "budget_currency": "USD"
}

from fastapi.testclient import TestClient
from local_ui import app
client = TestClient(app)
response = client.post("/run_with_verification", json=brief_data)
print(response.status_code)
print(response.json())
