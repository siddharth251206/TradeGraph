import json
import requests

API_URL = "http://localhost:8000/api/v1/recommend"

# UK vs GB
res_uk = requests.post(API_URL, json={
    "brief_text": "AVOD content for UK, looking for solid filler titles.",
    "territory": "UK", "platform": "AVOD"
})

res_gb = requests.post(API_URL, json={
    "brief_text": "AVOD content for UK, looking for solid filler titles.",
    "territory": "GB", "platform": "AVOD"
})

print("UK metadata:", res_uk.json().get('metadata', {}).get('titles_after_rights_filter'))
print("GB metadata:", res_gb.json().get('metadata', {}).get('titles_after_rights_filter'))
print("Unresolved UK:", res_uk.json().get('metadata', {}).get('unresolved_requirements'))
