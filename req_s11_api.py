import requests, json
payload = {
    "brief_text": "AVOD content for UK, looking for solid filler titles.",
    "territory": "UK", "platform": "AVOD"
}
res = requests.post("http://localhost:8000/api/v1/recommend", json=payload)
print(json.dumps(res.json(), indent=2))
