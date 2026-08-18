import time
import requests
import json
import sys

BASE = 'http://localhost:8000/api/v1'

# The 13 test categories requested
QUERIES = [
    {'cat': '1. Simple Genre', 'brief': 'Indian action movies for UAE, SVOD.'},
    {'cat': '2. Actor Exact Match', 'brief': 'Movies starring Shah Rukh Khan for India streaming.'},
    {'cat': '3. Director Exact Match', 'brief': 'Films directed by S. S. Rajamouli for US linear tv.'},
    {'cat': '4. Actor + Genre', 'brief': 'Comedy movies starring Akshay Kumar for UK SVOD.'},
    {'cat': '5. Missing Territory (Discovery)', 'brief': 'Give me all Shah Rukh Khan movies.'},
    {'cat': '6. Negative Preferences', 'brief': 'Action thrillers for UAE, but no horror or violence.'},
    {'cat': '7. Budget Constraint', 'brief': 'Hindi romance for India SVOD, under 50K max.'},
    {'cat': '8. Language Exact Match', 'brief': 'Telugu drama films for Saudi Arabia pay TV.'},
    {'cat': '9. Exclusivity', 'brief': 'Exclusive Tamil action titles for Singapore.'},
    {'cat': '10. Platform Exclusion', 'brief': 'Action for India, strictly theatrical.'},
    {'cat': '11. Actor Normalization (Case/Spacing)', 'brief': 'Movies with sHah rUkh khan for UAE SVOD.'},
    {'cat': '12. High Demand Priority', 'brief': 'High demand action blockbusters for India OTT.'},
    {'cat': '13. Complex Hybrid', 'brief': 'Looking for an exclusive Hindi comedy starring Ayushmann Khurrana for UK SVOD, budget under 300K, no slapstick.'}
]

def main():
    print('=== GENERALIZED CONTENT-INTENT PIPELINE VALIDATION ===\n')

    for q in QUERIES:
        payload = {'brief_text': q['brief']}
        t0 = time.perf_counter()
        r = requests.post(f'{BASE}/recommend', json=payload, timeout=30)
        elapsed = (time.perf_counter() - t0) * 1000

        print(f"\n--- {q['cat']} ---")
        print(f"Brief: {q['brief']}")
        
        if r.status_code == 200:
            data = r.json()
            meta = data.get('metadata', {})
            slate = data.get('slate', [])
            unresolved = meta.get('unresolved_requirements', [])
            
            print(f"Status: OK ({elapsed:.0f}ms) | Eligible: {meta.get('titles_after_rights_filter')} | Unresolved: {[u['field'] for u in unresolved]}")
            
            if not slate:
                print(f"Result: Empty Slate -> {data.get('slate_empty_reason')}")
            else:
                for i, title in enumerate(slate[:3]):
                    print(f"  #{i+1}: {title['title']} (Score: {title['final_score']:.3f})")
                    score_b = title.get('score_breakdown', {})
                    print(f"      [Sem: {score_b.get('semantic_match', 0):.3f} | Talent: {score_b.get('talent_match', 0):.3f} | Gen: {score_b.get('genre_match', 0):.3f} | Dem: {score_b.get('demand_velocity', 0):.3f}]")
                    exps = title.get('explanations', [])
                    for e in exps[:2]:
                        print(f"      * {e}")
        elif r.status_code == 422:
            detail = r.json().get('detail', r.text[:200])
            print(f"Status: 422 | {detail}")
        else:
            print(f"Status: {r.status_code} | {r.text[:200]}")

if __name__ == "__main__":
    main()
