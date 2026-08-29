import json
import time
import requests
from datetime import date, timedelta

API_URL = "http://localhost:8000/api/v1/recommend"

# 15 realistic B2B licensing briefs to send to the live recommendation API
scenarios = [
    {
        "name": "1. Blockbuster SVOD US",
        "payload": {
            "brief_text": "Looking for big action movies for SVOD in USA. Must have recognizable talent.",
            "territory": "US", "platform": "SVOD", "max_titles": 5, "genres": ["Action"]
        }
    },
    {
        "name": "2. High Budget UK Exclusive",
        "payload": {
            "brief_text": "Need UK LINEAR exclusive rights. No horror. Budget up to 50k EUR.",
            "territory": "UK", "platform": "LINEAR", 
            "budget_max": 50000.0, "budget_currency": "EUR", "budget_type": "hard_budget_cap",
            "negative_preferences": ["Horror"]
        }
    },
    {
        "name": "3. Bollywood Stars in IN",
        "payload": {
            "brief_text": "Indian territory SVOD, need top stars like Alia Bhatt or Ram Charan.",
            "territory": "IN", "platform": "SVOD", "requested_talent": ["Ram Charan", "Alia Bhatt"]
        }
    },
    {
        "name": "4. Low Budget Package US",
        "payload": {
            "brief_text": "Small SVOD package for US under 15k limit.",
            "territory": "US", "platform": "SVOD", 
            "budget_max": 15000.0, "budget_currency": "USD", "budget_type": "hard_budget_cap"
        }
    },
    {
        "name": "5. Urgent Rights Window",
        "payload": {
            "brief_text": "Urgent window starting immediately in US SVOD.",
            "territory": "US", "platform": "SVOD", 
            "window_start": str(date.today())
        }
    },
    {
        "name": "6. Demand-Driven IN SVOD",
        "payload": {
            "brief_text": "Just give me what's trending and highly demanded in India right now.",
            "territory": "IN", "platform": "SVOD"
        }
    },
    {
        "name": "7. Sci-Fi Semantic Match",
        "payload": {
            "brief_text": "Action packed sci-fi adventure with space travel.",
            "territory": "US", "platform": "SVOD",
            "content_preferences": "Space, aliens, futuristic"
        }
    },
    {
        "name": "8. Heavy Negative Constraints",
        "payload": {
            "brief_text": "Family friendly only, no action, drama or thriller.",
            "territory": "US", "platform": "SVOD",
            "negative_preferences": ["Action", "Drama", "Thriller"]
        }
    },
    {
        "name": "9. Bundle Strategy US",
        "payload": {
            "brief_text": "Strategic bundle for US, maximum $150k.",
            "territory": "US", "platform": "SVOD",
            "budget_max": 150000.0, "budget_currency": "USD", "budget_type": "hard_budget_cap",
            "max_titles": 8
        }
    },
    {
        "name": "10. Near-Impossible Exact",
        "payload": {
            "brief_text": "US SVOD rights, releasing in 2028, budget $100.",
            "territory": "US", "platform": "SVOD",
            "release_year_min": 2028, "budget_max": 100.0, "budget_currency": "USD"
        }
    },
    {
        "name": "11. AVOD UK General",
        "payload": {
            "brief_text": "AVOD content for UK, looking for solid filler titles.",
            "territory": "UK", "platform": "AVOD"
        }
    },
    {
        "name": "12. Specific Language (Spanish/Dub)",
        "payload": {
            "brief_text": "SVOD for Mexico. Need Spanish audio or dubbing required.",
            "territory": "MX", "platform": "SVOD", "dubbing_required": ["Spanish"]
        }
    },
    {
        "name": "13. LINEAR Free TV Broadcaster",
        "payload": {
            "brief_text": "Linear free TV for Australia, needs family programming.",
            "territory": "AU", "platform": "LINEAR", "genres": ["Family"]
        }
    },
    {
        "name": "14. Horror/Thriller Demand",
        "payload": {
            "brief_text": "Brazil SVOD - Need heavy horror or thriller titles.",
            "territory": "BR", "platform": "SVOD", "genres": ["Horror", "Thriller"]
        }
    },
    {
        "name": "15. Historical Drama Focus",
        "payload": {
            "brief_text": "Period dramas and historical pieces for UK SVOD.",
            "territory": "UK", "platform": "SVOD", "genres": ["Drama"], "content_preferences": "historical, period piece, royalty"
        }
    }
]

def main():
    print("Waiting for API to be ready...")
    for _ in range(30):
        try:
            res = requests.get("http://localhost:8000/health")
            if res.status_code == 200:
                print("API is UP!\n")
                break
        except requests.exceptions.ConnectionError:
            pass
        time.sleep(1)
    else:
        print("API failed to start in time.")
        return

    md_output = ["# Live API Recommendation Engine Benchmark (15 Scenarios)\n\n"]
    
    for i, s in enumerate(scenarios, 1):
        print(f"Running Scenario {i}: {s['name']}...")
        md_output.append(f"## {i}. {s['name']}\n")
        md_output.append(f"**Brief:** {s['payload']['brief_text']}\n")
        
        try:
            start_time = time.time()
            resp = requests.post(API_URL, json=s['payload'], headers={"Content-Type": "application/json"})
            resp.raise_for_status()
            data = resp.json()
            latency = (time.time() - start_time) * 1000
            
            meta = data.get("metadata", {})
            titles = []
            if data.get("bundle") and data["bundle"].get("titles"):
                titles = data["bundle"]["titles"]
            elif data.get("slate"):
                titles = data["slate"]
                
            md_output.append(f"- **API Latency**: {latency:.0f}ms\n")
            md_output.append(f"- **Rights Evaluated**: {meta.get('titles_after_rights_filter')}\n")
            md_output.append(f"- **Post-Semantic**: {meta.get('titles_after_semantic_search')}\n")
            md_output.append(f"- **Titles Recommended**: {len(titles)}\n\n")
            
            if titles:
                md_output.append("**Top 3 Recommendations:**\n")
                for t in titles[:3]:
                    headline = t.get("headline", "No headline")
                    price = t.get("price", "N/A")
                    currency = t.get("currency", "")
                    md_output.append(f"1. **{t['title']}** (Score: {t['final_score']:.2f}, Price: {price} {currency})  \n   *{headline}*\n")
            else:
                md_output.append("**Recommendations:** *None (Zero matches based on constraints)*\n")
            
            # Record warnings / diagnostic failures
            if meta.get("semantic_fallback"):
                md_output.append("\n**WARNING**: Semantic Fallback was active!\n")
                
        except Exception as e:
            md_output.append(f"**API Request Failed:** {e}\n")
            
        md_output.append("\n---\n\n")

    report_path = "reports/live_api_benchmark_15.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("".join(md_output))
        
    print(f"\nLive API benchmark complete! Report saved to {report_path}")

if __name__ == "__main__":
    main()
