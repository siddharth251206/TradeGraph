import uvicorn
from fastapi import FastAPI, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.orm import Session
import json
import traceback

from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief
from src.engine.stage4_demand_intelligence import ScoringConfig

from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import time
import asyncio
from src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Loading embedding model...")
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, load_embedding_model)
    with SessionLocal() as db:
        await loop.run_in_executor(None, load_title_embeddings, db)
    print("Embedding model loaded.")
    yield

app = FastAPI(title="Recommendation Engine Local UI", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

HTML_CONTENT = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Rec Engine Brain Test</title>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; margin: 0; padding: 20px; background-color: #f5f5f5; color: #333; display: flex; flex-direction: column; height: 100vh; }
        .header { margin-bottom: 20px; }
        .container { display: flex; flex: 1; gap: 20px; min-height: 0; }
        .left-col { flex: 1; display: flex; flex-direction: column; background: #fff; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        .right-col { flex: 2; display: flex; flex-direction: column; background: #fff; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); overflow-y: auto; }
        textarea { flex: 1; font-family: monospace; font-size: 14px; padding: 10px; border: 1px solid #ccc; border-radius: 4px; resize: none; margin-bottom: 10px; }
        .presets { display: flex; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }
        button { background: #0066cc; color: white; border: none; padding: 10px 15px; border-radius: 4px; cursor: pointer; font-weight: bold; }
        button:hover { background: #005bb5; }
        .preset-btn { background: #e0e0e0; color: #333; font-weight: normal; }
        .preset-btn:hover { background: #d0d0d0; }
        .slate-item { border: 1px solid #eee; padding: 15px; margin-bottom: 15px; border-radius: 6px; background: #fafafa; }
        .slate-item h3 { margin-top: 0; margin-bottom: 5px; color: #0066cc; }
        .badge { display: inline-block; padding: 3px 8px; border-radius: 12px; font-size: 12px; font-weight: bold; margin-right: 5px; margin-bottom: 5px; }
        .bg-role { background: #e3f2fd; color: #0066cc; }
        .bg-score { background: #e8f5e9; color: #2e7d32; }
        .bg-price { background: #fff8e1; color: #2e7d32; border: 1px solid #c8e6c9;}
        .bg-rights { border: 1px solid #ccc; background: #fff; }
        .bg-demand { background: #f3e5f5; color: #1b5e20; }
        .explanations { font-size: 14px; margin-top: 10px; padding-left: 20px; }
        .fallback { color: #d32f2f; font-weight: bold; }
        .mock { color: #f57c00; font-weight: bold; }
        .debug-section { background: #2b2b2b; color: #a9b7c6; padding: 15px; font-family: monospace; font-size: 12px; border-radius: 6px; margin-top: 20px; white-space: pre-wrap; overflow-x: auto; }
        .debug-section h4 { color: #cc7832; margin-top: 0; }
        .summary-box { background: #e3f2fd; padding: 15px; border-radius: 6px; margin-bottom: 20px; border-left: 4px solid #0066cc; }
    </style>
</head>
<body>
    <div class="header">
        <h1>Rec Engine Brain Test</h1>
        <p>Direct pipeline injection (StructuredBrief &rarr; Seller Output). Bypasses Stage 1 LLM. Live DB execution.</p>
    </div>

    <div class="container">
        <div class="left-col">
            <h3>StructuredBrief JSON</h3>
            <div class="presets" id="presets-container">
            </div>
            <textarea id="brief-input" spellcheck="false"></textarea>
            <button onclick="runPipeline()">Run Pipeline</button>
        </div>

        <div class="right-col" id="output-col">
            <h3 style="color:#888; text-align:center; margin-top:100px;">Results will appear here</h3>
        </div>
    </div>

    <script>
        const presets = {
            "Exact Fit": {
                territory: "US", platform: "SVOD", genres: ["Action"], exclusivity: "Non-Exclusive"
            },
            "Restrictive": {
                territory: "AE", platform: "LINEAR", exclusivity: "Exclusive", budget_max: 1000.0, budget_currency: "USD", budget_type: "HARD_CAP"
            },
            "Strategic Bundle": {
                territory: "AE", platform: "SVOD", bundle_intent: true, budget_max: 50000.0, budget_currency: "USD", max_titles: 5
            },
            "Negative Pref": {
                territory: "US", platform: "SVOD", negative_preferences: ["Action", "Horror"]
            },
            "No Platform (Discovery)": {
                territory: "IN"
            }
        };

        const presetsContainer = document.getElementById('presets-container');
        for (const [name, data] of Object.entries(presets)) {
            const btn = document.createElement('button');
            btn.className = 'preset-btn';
            btn.textContent = name;
            btn.onclick = () => {
                document.getElementById('brief-input').value = JSON.stringify(data, null, 2);
            };
            presetsContainer.appendChild(btn);
        }

        document.getElementById('brief-input').value = JSON.stringify(presets["Exact Fit"], null, 2);

        async function runPipeline() {
            const outputCol = document.getElementById('output-col');
            outputCol.innerHTML = '<h3 style="text-align:center; margin-top:50px;">Running...</h3>';

            try {
                const textValue = document.getElementById('brief-input').value;
                const briefData = JSON.parse(textValue);
                const res = await fetch('/run', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(briefData)
                });

                const data = await res.json();

                if (!res.ok) {
                    outputCol.innerHTML = `<h3>Error</h3><pre style="color:red;">${JSON.stringify(data, null, 2)}</pre>`;
                    return;
                }

                renderResults(data);
            } catch (err) {
                outputCol.innerHTML = `<h3>Error</h3><pre style="color:red;">${err.message}</pre>`;
            }
        }

        function renderResults(data) {
            const slate = data.slate || [];

            let html = `
                <div class="summary-box">
                    <strong>Slate:</strong> ${slate.length} titles |
                    <strong>Eligible:</strong> ${data.debug.titles_after_rights} |
                    <strong>Bundle Mode:</strong> ${data.debug.bundle_selection_mode || 'none'}
                    ${data.fallback_warning ? `<br><br><span class="fallback">WARNING: ${data.fallback_warning}</span>` : ''}
                </div>
            `;

            if (slate.length === 0) {
                html += `<h3>No recommendations found</h3>`;
            }

            slate.forEach((item, i) => {
                const isMock = item.rights_data_type && item.rights_data_type.includes("Mock");

                html += `
                    <div class="slate-item">
                        <h3>#${i+1}. ${item.title_name} <span style="font-size:12px; color:#666; font-weight:normal;">(ID: ${item.title_id})</span></h3>

                        <div>
                            <span class="badge bg-score">Score: ${(item.final_score).toFixed(3)}</span>
                            <span class="badge bg-role">Role: ${item.slate_role}</span>
                            <span class="badge bg-price">${item.price !== null ? item.price : '?'} ${item.currency || ''}</span>
                            <span class="badge bg-rights">${item.rights_timing_status} ${isMock ? '<span class="mock">[MOCK]</span>' : ''}</span>
                            <span class="badge bg-demand">Demand: ${(item.demand_velocity).toFixed(2)}</span>
                        </div>

                        <div style="margin-top: 10px; font-weight: bold; font-size: 15px;">
                            ${item.headline || ''}
                        </div>

                        <ul class="explanations">
                            ${item.explanations.map(e => {
                                let cls = '';
                                if (e.includes("fallback") || e.includes("unavailable") || e.includes("Low confidence")) cls = 'fallback';
                                if (e.includes("[MOCK")) cls = 'mock';
                                return `<li class="${cls}">${e}</li>`;
                            }).join('')}
                        </ul>

                        <div style="font-size:11px; margin-top:10px; color:#888;">
                            Flags: SemanticFB=${item.semantic_fallback} | DemandFB=${item.demand_is_fallback} | BuyerFB=${item.buyer_fit_is_fallback}
                        </div>
                    </div>
                `;
            });

            html += `
                <div class="debug-section">
                    <h4>DEBUG / TRACE</h4>
                    ${JSON.stringify(data.debug, null, 2)}
                </div>
            `;

            document.getElementById('output-col').innerHTML = html;
        }
    </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
def read_root():
    with open("seller_panel.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/verify", response_class=HTMLResponse)
def read_verify_panel():
    with open("verification_panel.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/seller", response_class=HTMLResponse)
def read_seller_panel():
    with open("seller_panel.html", "r", encoding="utf-8") as f:
        return f.read()

@app.post("/run")
async def run_pipeline(request: Request, db: Session = Depends(get_db)):
    try:
        data = await request.json()
        brief = StructuredBrief(**data)

        scoring_config = ScoringConfig(yaml_path=None)
        pipeline = RecommendationPipeline(db_session=db, scoring_config=scoring_config)

        result = pipeline.recommend_now(brief=brief, buyer_account_id=buyer_account_id)
        s = result.slate

        titles = []
        for c in s.titles:
            titles.append({
                "title_id": c.title_id,
                "title_name": c.title_name,
                "final_score": c.final_score,
                "slate_role": c.slate_role,
                "price": float(c.price) if c.price else None,
                "currency": c.currency,
                "demand_velocity": c.demand_velocity,
                "rights_timing_status": c.rights_timing_status,
                "rights_data_type": c.rights_data_type,
                "headline": c.headline,
                "explanations": c.explanations,
                "seller_pitch": getattr(c, "seller_pitch", []),
                "semantic_fallback": getattr(c, "semantic_fallback", False),
                "demand_is_fallback": getattr(c, "demand_is_fallback", False),
                "buyer_fit_is_fallback": getattr(c, "buyer_fit_is_fallback", False)
            })

        return JSONResponse({
            "slate": titles,
            "fallback_warning": s.fallback_warning,
            "debug": {
                "titles_after_rights": s.titles_after_rights,
                "titles_after_semantic": s.titles_after_semantic,
                "bundle_selection_mode": s.bundle_selection_mode,
                "evaluation_ms": result.total_ms,
            }
        })
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e), "trace": traceback.format_exc()})

@app.post("/run_with_verification")
async def run_with_verification(request: Request, buyer_account_id: int | None = None, db: Session = Depends(get_db)):
    try:
        data = await request.json()
        brief = StructuredBrief(**data)

        scoring_config = ScoringConfig(yaml_path=None)
        pipeline = RecommendationPipeline(db_session=db, scoring_config=scoring_config)

        result = pipeline.recommend_now(brief=brief, buyer_account_id=buyer_account_id)
        s = result.slate


        

        titles = []
        total_price = 0.0
        for c in s.titles:
            if c.price and c.currency == brief.budget_currency:
                total_price += float(c.price)

        bundle_info = None
        if brief.budget_type == "hard_budget_cap" and brief.budget_max:
            bundle_info = {
                "selection_mode": s.bundle_selection_mode or "greedy_top_n",
                "bundle_intent": brief.bundle_intent if hasattr(brief, 'bundle_intent') else False,
                "titles_count": len(s.titles),
                "total_price": total_price,
                "currency": brief.budget_currency,
                "budget_cap": brief.budget_max
            }
        elif s.bundle_selection_mode:
            bundle_info = {
                "selection_mode": s.bundle_selection_mode,
                "bundle_intent": brief.bundle_intent if hasattr(brief, 'bundle_intent') else False,
                "titles_count": len(s.titles),
                "total_price": total_price,
                "currency": brief.budget_currency,
                "budget_cap": None
            }

        if bundle_info is not None:
            bundle_info["bundle_pitch"] = getattr(s, "bundle_pitch", [])
            bundle_info["rejected_candidates"] = getattr(s, "bundle_rejected_candidates", [])
            bundle_info["stop_reason"] = getattr(s, "bundle_stop_reason", None)

        all_candidates_scores = [(c.title_id, c.final_score) for c in s.titles]
        all_candidates_scores.extend([(r["title_id"], r["final_score"]) for r in getattr(s, "bundle_rejected_candidates", [])])
        all_candidates_scores.sort(key=lambda x: x[1], reverse=True)

        nearest_scores = {}
        for i, (tid, score) in enumerate(all_candidates_scores):
            if i + 1 < len(all_candidates_scores):
                nearest_scores[tid] = all_candidates_scores[i+1][1]
            else:
                nearest_scores[tid] = None

        for c in s.titles:

            title_data = {
                "title_id": c.title_id,
                "title_name": c.title_name,
                "final_score": c.final_score,
                "slate_role": c.slate_role,
                "price": float(c.price) if c.price else None,
                "currency": c.currency,
                "demand_velocity": c.demand_velocity,
                "rights_timing_status": c.rights_timing_status,
                "rights_data_type": c.rights_data_type,
                "headline": c.headline,
                "explanations": c.explanations,
                "seller_pitch": getattr(c, "seller_pitch", []),
                "semantic_fallback": c.semantic_fallback,
                "demand_is_fallback": c.demand_is_fallback,
                "buyer_fit_is_fallback": c.buyer_fit_is_fallback,
                "budget_fit_is_fallback": c.budget_fit_is_fallback,
                "rights_language": c.rights_language,
                "rights_exclusivity": c.rights_exclusivity,
                "rights_source_id": c.rights_source_id,
                "rights_unit_id": c.rights_unit_id,
                "rights_availability_id": c.rights_availability_id,
                "matched_talent": c.matched_talent,
                "unmatched_talent": c.unmatched_talent,
                "talent_requested": getattr(brief, "requested_talent", []),
                "talent_match_type": getattr(brief, "talent_match_type", "ALL"),
                "territory": brief.territory,
                "platform": brief.platform,
                "demand_is_territory_specific": c.demand_is_territory_specific,
                "semantic_match": c.semantic_match,
                "genre_match": c.genre_match,
                "talent_match": c.talent_match,
                "language_match": c.language_match,
                "budget_fit": c.budget_fit,
                "buyer_fit": c.buyer_fit,
                "star_power": c.star_power,
                "asset_readiness": c.asset_readiness,
                # These are hard gates in Stage 2/Stage 4, so any candidate in the final slate passed them
                "rights_passed": True,
                "territory_passed": True,
                "platform_passed": True,
                "exclusivity_passed": True,
                "language_passed": True,
                "budget_passed": True,
                "negative_prefs_passed": True,
                "talent_passed": True,
                "bundle_value": getattr(c, "bundle_value", 0.0),
                "nearest_competitor_score": nearest_scores.get(c.title_id),
                "rank": next((idx+1 for idx, (tid, _) in enumerate(all_candidates_scores) if tid == c.title_id), None)
            }
            titles.append(title_data)

        # End of loop block

        

        return JSONResponse({
            "slate": titles,
            "brief": data,
            "weights": {
                "semantic_match": scoring_config.weights["semantic_match"],
                "genre_match": scoring_config.weights["genre_match"],
                "language_match": scoring_config.weights["language_match"],
                "demand_velocity": scoring_config.weights["demand_velocity"],
                "talent_match": scoring_config.weights["talent_match"],
                "star_power": scoring_config.weights["star_power"],
                "asset_readiness": scoring_config.weights["asset_readiness"],
                "buyer_fit": scoring_config.weights["buyer_fit"],
                "budget_fit": scoring_config.weights["budget_fit"]
            },
            "funnel": {
                "total_catalog": result.total_catalog,
                "titles_after_rights": s.titles_after_rights,
                "titles_after_semantic": s.titles_after_semantic,
                "stage5_rejected_candidates": getattr(s, "stage5_rejected_candidates", []),
            },
            "bundle_info": bundle_info
        })
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e), "trace": traceback.format_exc()})

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8002)
