import os
import re
import sys
import pandas as pd
from datetime import datetime, date

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
from src.db.session import SessionLocal
from src.db.models import Title, DemandSignal, DemandFeature

def normalize_rank(rank, max_rank=50):
    try:
        rank = float(rank)
        return max(0.0, 1.0 - (rank - 1.0) / max_rank)
    except:
        return 0.5

def normalize_popularity(pop, max_pop=150.0):
    try:
        return min(float(pop) / max_pop, 1.0)
    except:
        return 0.5

def extract_territory(filename, default="GLOBAL"):
    if "_in" in filename.lower() or "in." in filename.lower(): return "IN"
    if "_us" in filename.lower() or "us." in filename.lower() or "us_" in filename.lower(): return "US"
    if "_uk" in filename.lower() or "uk." in filename.lower(): return "UK"
    if "_es" in filename.lower(): return "ES"
    if "_fr" in filename.lower(): return "FR"
    if "_ae" in filename.lower() or "shahid" in filename.lower() or "mena" in filename.lower(): return "AE"
    return default

def ingest_demand_data():
    demand_dir = "data/demand"
    db = SessionLocal()
    
    # Load catalog for entity resolution
    catalog_titles = db.query(Title).all()
    tmdb_map = {}
    imdb_map = {}
    name_map = {}
    
    name_year_map = {}
    for t in catalog_titles:
        sm = t.source_metadata or {}
        if sm.get("tmdb_id"):
            tmdb_map[str(sm.get("tmdb_id"))] = t.id
        if sm.get("imdb_id"):
            imdb_map[str(sm.get("imdb_id"))] = t.id
        # Safe lowercase string match
        title_lower = t.title.lower().strip()
        name_map[title_lower] = t.id
        if t.release_year:
            name_year_map[(title_lower, str(t.release_year))] = t.id

    stats = {
        "files_processed": 0,
        "rows_read": 0,
        "rows_accepted": 0,
        "rows_rejected": 0,
        "matched_titles": set(),
        "unmatched_external_titles": set(),
        "match_methods": {"tmdb": 0, "imdb": 0, "name_year": 0, "name": 0, "unmatched": 0},
        "geography_coverage": set(),
    }
    
    # Clear existing demand signals from external sources only.
    # Preserve CEO GLOBAL signals (source='ceo_demand_composite') written by ingest_demand.py.
    db.query(DemandSignal).filter(
        DemandSignal.source != "ceo_demand_composite"
    ).delete(synchronize_session=False)
    
    today = date.today()
    
    for f in os.listdir(demand_dir):
        if not (f.endswith(".csv") or f.endswith(".xlsx")): continue
        path = os.path.join(demand_dir, f)
        
        try:
            if f.endswith(".csv"):
                df = pd.read_csv(path)
            else:
                df = pd.read_excel(path)
        except Exception as e:
            print(f"Skipping {f} due to error: {e}")
            continue
            
        stats["files_processed"] += 1
        territory = extract_territory(f)
        
        for idx, row in df.iterrows():
            stats["rows_read"] += 1
            
            # Entity Resolution
            title_name = None
            release_year = None
            tmdb_id = None
            imdb_id = None
            score = None
            metric_name = "composite"
            
            # Extract year generically first if it exists
            if "year" in row: release_year = str(row["year"]).split(".")[0].strip()
            elif "Year" in row: release_year = str(row["Year"]).split(".")[0].strip()
            
            # Source Specific Parsing
            if "google_trending" in f:
                title_name = str(row.get("Title", ""))
                tmdb_id = str(row.get("TMDB_ID", "")).split(".")[0].strip()
                try: score = float(row.get("Trends_Score", 0)) / 100.0
                except: score = None
                metric_name = "search_interest"
                
            elif "justwatch" in f:
                title_name = str(row.get("Title", ""))
                score = normalize_rank(row.get("Rank", 50))
                metric_name = "streaming_rank"
                
            elif "tmdb_trending" in f:
                title_name = str(row.get("Title", ""))
                tmdb_id = str(row.get("TMDB ID", "")).split(".")[0].strip()
                score = normalize_popularity(row.get("Popularity", 0))
                metric_name = "tmdb_popularity"
                
            elif "Trakt" in f:
                title_name = str(row.get("title", ""))
                tmdb_id = str(row.get("tmdb_id", "")).split(".")[0].strip()
                imdb_id = str(row.get("imdb_id", ""))
                score = normalize_rank(row.get("rank", 1000), max_rank=20000)
                metric_name = "trakt_rank"
                
            elif "simkl" in f:
                title_name = str(row.get("title", ""))
                tmdb_id = str(row.get("tmdb_id", "")).split(".")[0].strip()
                imdb_id = str(row.get("imdb_id", ""))
                score = normalize_rank(row.get("rank", 50))
                metric_name = "simkl_rank"
                
            elif "youtube" in f:
                title_name = str(row.get("Video Title", ""))
                score = normalize_rank(row.get("Rank", 50))
                metric_name = "youtube_rank"
                
            elif "mena_demand" in f:
                if "#" in row and pd.notna(row["#"]):
                    title_name = str(row.get("Title", ""))
                    score = normalize_rank(row["#"])
                    metric_name = "shahid_rank"
                else:
                    stats["rows_rejected"] += 1
                    continue
                    
            elif "omdb" in f:
                # Omit omdb ratings if they have no clear demand velocity metric
                stats["rows_rejected"] += 1
                continue
            else:
                # Try generic parsing
                for col in ["Title", "title", "Video Title"]:
                    if col in row: title_name = str(row[col])
                for col in ["Rank", "rank", "#"]:
                    if col in row: score = normalize_rank(row[col])
            
            if not title_name or title_name == "nan":
                stats["rows_rejected"] += 1
                continue
                
            if score is None:
                stats["rows_rejected"] += 1
                continue

            # Matching Logic
            matched_id = None
            match_method = "unmatched"
            
            if tmdb_id and tmdb_id != "nan" and tmdb_id in tmdb_map:
                matched_id = tmdb_map[tmdb_id]
                match_method = "tmdb"
            elif imdb_id and imdb_id != "nan" and imdb_id in imdb_map:
                matched_id = imdb_map[imdb_id]
                match_method = "imdb"
            elif title_name and release_year and release_year != "nan" and (title_name.lower().strip(), release_year) in name_year_map:
                matched_id = name_year_map[(title_name.lower().strip(), release_year)]
                match_method = "name_year"
            elif title_name and title_name.lower().strip() in name_map:
                matched_id = name_map[title_name.lower().strip()]
                match_method = "name"
                
            if matched_id:
                stats["matched_titles"].add(matched_id)
                stats["match_methods"][match_method] += 1
            else:
                stats["unmatched_external_titles"].add(title_name)
                stats["match_methods"]["unmatched"] += 1
                
            # Create Demand Signal
            ext_key = f"TMDB:{tmdb_id}" if tmdb_id and tmdb_id != "nan" else f"Title:{title_name}"
            
            ds = DemandSignal(
                time=datetime.now(),
                title_id=matched_id,
                external_title_key=ext_key,
                territory_code=territory,
                source=f,
                metric=metric_name,
                value=float(score),
                unit="index_0_1",
                metadata_extra={
                    "original_title": title_name,
                    "is_territory_specific": territory != "GLOBAL",
                    "territory_note": f"Source filename indicated {territory}" if territory != "GLOBAL" else "Global signal"
                }
            )
            db.add(ds)
            stats["rows_accepted"] += 1
            stats["geography_coverage"].add(territory)

    db.commit()
    
    # Regenerate DemandFeatures ONLY for resolved catalog titles.
    # Preserve GLOBAL features written by ingest_demand.py (CEO source).
    # Only delete non-GLOBAL territory features so they can be rebuilt from fresh signals.
    db.query(DemandFeature).filter(
        DemandFeature.territory_code != "GLOBAL"
    ).delete(synchronize_session=False)
    
    # We want to aggregate using an explicit time-window policy:
    # 1. For each (title_id, territory_code, source), take the most recent observation.
    # 2. Average those latest source-specific scores into the composite_demand_score.
    
    from sqlalchemy import func, desc, tuple_
    from sqlalchemy.orm import aliased

    # Subquery to find the maximum time for each title, territory, and source
    subq = db.query(
        DemandSignal.title_id,
        DemandSignal.territory_code,
        DemandSignal.source,
        func.max(DemandSignal.time).label("max_time")
    ).filter(
        DemandSignal.title_id.isnot(None)
    ).group_by(
        DemandSignal.title_id,
        DemandSignal.territory_code,
        DemandSignal.source
    ).subquery()
    
    # Join back to get the actual value for that max_time
    latest_signals = db.query(
        DemandSignal.title_id,
        DemandSignal.territory_code,
        DemandSignal.source,
        DemandSignal.value
    ).join(
        subq,
        (DemandSignal.title_id == subq.c.title_id) &
        (DemandSignal.territory_code == subq.c.territory_code) &
        (DemandSignal.source == subq.c.source) &
        (DemandSignal.time == subq.c.max_time)
    ).all()
    
    # Python-side aggregation (average of latest sources per title/territory)
    from collections import defaultdict
    
    agg_map = defaultdict(list)
    for sig in latest_signals:
        agg_map[(sig.title_id, sig.territory_code)].append(sig.value)
        
    for (t_id, terr), scores in agg_map.items():
        avg_score = sum(scores) / len(scores)
        # Upsert: update if row already exists (e.g. CEO GLOBAL feature already written)
        existing = db.query(DemandFeature).filter(
            DemandFeature.title_id == t_id,
            DemandFeature.territory_code == terr,
            DemandFeature.computed_date == today,
        ).first()
        if existing:
            # Only update composite score and completeness if this external data
            # improves completeness over the existing CEO row (more sources = more complete)
            ext_completeness = min(1.0, len(scores) / 5.0)
            if ext_completeness > (existing.data_completeness or 0.0):
                existing.composite_demand_score = avg_score
                existing.data_completeness = ext_completeness
                existing.confidence = 0.8
        else:
            df = DemandFeature(
                title_id=t_id,
                territory_code=terr,
                computed_date=today,
                composite_demand_score=avg_score,
                data_completeness=min(1.0, len(scores) / 5.0),
                confidence=0.8
            )
            db.add(df)
        

    db.commit()

    print("\n" + "="*50)
    print("DEMAND INGESTION & ENTITY RESOLUTION REPORT")
    print("="*50)
    print(f"Files Processed:      {stats['files_processed']}")
    print(f"Rows Read:            {stats['rows_read']}")
    print(f"Rows Accepted:        {stats['rows_accepted']}")
    print(f"Rows Rejected:        {stats['rows_rejected']}")
    print(f"Catalog Titles Match: {len(stats['matched_titles'])} / {len(catalog_titles)}")
    print(f"Unmatched External:   {len(stats['unmatched_external_titles'])}")
    print(f"Geography Coverage:   {', '.join(stats['geography_coverage'])}")
    print("\nMatching Breakdown:")
    for method, count in stats['match_methods'].items():
        print(f"  {method.upper():<12}: {count}")
    print("="*50 + "\n")

if __name__ == "__main__":
    ingest_demand_data()
