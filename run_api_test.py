import urllib.request
import json
import urllib.error
import time

url = 'http://127.0.0.1:8000/api/v1/recommend'
data = {
  'brief_text': 'Buyer wants a massive pan-India action blockbuster for Indian SVOD.',
  'territory': 'IN',
  'platform': 'SVOD',
  'genres': ['Action', 'Period Action', 'Pan-India'],
  'audience_description': 'huge pan-India action movie something massive',
  'requested_talent': ['Prabhas', 'N.T. Rama Rao Jr.'],
  'talent_match_type': 'ANY',
  'negative_preferences': ['Mythological', 'mythological stuff'],
  'positive_preferences': ['best options'],
  'bundle_intent': True,
  'budget_max': 300000,
  'budget_currency': 'USD',
  'budget_type': 'hard_budget_cap',
  'max_titles': 5
}
req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), headers={'Content-Type': 'application/json'})

try:
    print('Sending request to', url)
    start = time.time()
    with urllib.request.urlopen(req) as f:
        resp = json.loads(f.read().decode('utf-8'))
        print(f'Done in {time.time()-start:.2f}s')
        print('Total Price from API:', resp.get('bundle_metadata', {}).get('total_price'))
        print('Stop Reason:', resp.get('bundle_metadata', {}).get('bundle_stop_reason'))
        print('Titles:')
        total_sum = 0
        for t in resp.get('slate', []):
            p_val = float(t.get('price') or 0.0)
            print(f" - {t.get('title')} (Price: {p_val})")
            total_sum += p_val
        print('Calculated sum:', total_sum)
except urllib.error.HTTPError as e:
    print('HTTPError:', e.code, e.read().decode('utf-8'))
except Exception as e:
    print('Error:', e)
