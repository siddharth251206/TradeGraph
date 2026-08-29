import requests, json
from datetime import date
payload = {
    "brief_text": "Urgent window starting immediately in US SVOD.",
    "territory": "US", "platform": "SVOD", 
    "window_start": str(date.today())
}
res = requests.post("http://localhost:8000/api/v1/recommend", json=payload)
print(json.dumps(res.json(), indent=2))
