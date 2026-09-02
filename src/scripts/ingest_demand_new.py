"""
Ingest and embed new demand data from data/demand_new.

Pipeline:
1. Parse the standardized 12-column files from data/demand_new.
2. Generate 384-dimensional embeddings for all unique demand entities using all-MiniLM-L6-v2.
3. Store entities in demand_entities and compute cosine similarity against catalog titles for entity resolution.
4. Normalize and insert raw metrics into demand_signals.
5. Materialize territory-specific demand features into demand_features.
"""

import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import re
import sys
import math
from datetime import datetime, date
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

# Ensure repository root is on PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from src.db.session import SessionLocal, engine, Base
from src.db.models import Title, DemandSignal, DemandFeature, DemandEntity

SIMILARITY_THRESHOLD = 0.78  # Threshold for semantic match to catalog title

def normalize_metric(metric_name: str, value: float, unit: str) -> float:
    """Normalize metric values to a standard [0.0, 1.0] scale."""
    if pd.isna(value):
        return 0.5
    try:
        val = float(value)
    except (ValueError, TypeError):
        return 0.5

    m_lower = str(metric_name).lower()
    u_lower = str(unit).lower()

    if "rank" in m_lower or u_lower == "rank":
        # 1 = best (1.0), 50 = 0.02, >50 = 0.0
        return max(0.0, min(1.0, 1.0 - (val - 1.0) / 50.0))

    if "index_0_100" in u_lower or "percent" in u_lower or "critic_score" in m_lower:
        return max(0.0, min(1.0, val / 100.0))

    if "rating" in m_lower:
        if val <= 10.0:
            return max(0.0, min(1.0, val / 10.0))
        return max(0.0, min(1.0, val / 100.0))

    if "vote_weight" in m_lower or "view_count" in m_lower:
        # Logarithmic scale for high counts
        if val <= 0:
            return 0.0
        return max(0.0, min(1.0, math.log10(val + 1) / 8.0))

    if "remittance" in m_lower:
        # Macro index: normalized between $50B and $150B
        return max(0.0, min(1.0, (val - 50e9) / 100e9))

    return max(0.0, min(1.0, val))


def clean_entity_name(name: str) -> str:
    """Clean video/trailer metadata to isolate core title."""
    s = str(name).strip()
    # Remove common trailer suffixes
    s = re.sub(r'\|.*$', '', s)
    s = re.sub(r'\(.*?\)', '', s)
    s = re.sub(r'\[.*?\]', '', s)
    s = re.sub(r'#.*$', '', s)
    s = re.sub(r'\b(official trailer|official teaser|trailer|teaser|special look)\b', '', s, flags=re.IGNORECASE)
    return s.strip()


def run_ingestion():
    demand_new_dir = os.path.abspath("data/demand_new")
    if not os.path.exists(demand_new_dir):
        print(f"Error: Directory {demand_new_dir} does not exist.")
        return

    db = SessionLocal()
    Base.metadata.create_all(bind=engine, tables=[DemandEntity.__table__])

    print("=" * 60)
    print("STEP 1: Loading Catalog Titles & Initializing Embeddings")
    print("=" * 60)
    titles = db.query(Title).all()
    print(f"Found {len(titles)} catalog titles.")

    model = SentenceTransformer("all-MiniLM-L6-v2")

    # Encode catalog titles
    catalog_names = [t.title for t in titles]
    catalog_embeddings = model.encode(catalog_names, normalize_embeddings=True)
    catalog_map = {idx: titles[idx] for idx in range(len(titles))}

    # Step 2: Read files and collect unique entities
    print("\n" + "=" * 60)
    print("STEP 2: Reading Files & Collecting Unique Entities")
    print("=" * 60)
    files = [f for f in sorted(os.listdir(demand_new_dir)) if f.endswith(".csv") and "summary" not in f]

    unique_entities: dict[str, dict] = {}
    all_data_rows = []

    for f in files:
        path = os.path.join(demand_new_dir, f)
        try:
            df = pd.read_csv(path, encoding="utf-8")
        except:
            df = pd.read_csv(path, encoding="latin1")

        print(f"Loaded {f}: {len(df)} rows")
        for _, row in df.iterrows():
            e_name = str(row.get("entity_name", "")).strip()
            if not e_name or e_name == "nan":
                continue

            src = str(row.get("source", f.replace(".csv", ""))).strip()
            geo = str(row.get("geography", "GLOBAL")).strip()
            e_id = str(row.get("entity_id", "")).strip()

            key = (e_name, src, geo)
            if key not in unique_entities:
                unique_entities[key] = {
                    "entity_name": e_name,
                    "source": src,
                    "geography": geo,
                    "external_entity_id": e_id,
                }

            all_data_rows.append(row)

    print(f"\nTotal records to process: {len(all_data_rows)}")
    print(f"Total distinct (entity, source, geo) triplets: {len(unique_entities)}")

    # Step 3: Embed Entities & Perform Semantic Entity Resolution
    print("\n" + "=" * 60)
    print("STEP 3: Generating pgvector Embeddings & Matching Catalog Titles")
    print("=" * 60)
    entity_keys = list(unique_entities.keys())
    entity_texts = [clean_entity_name(k[0]) for k in entity_keys]

    print(f"Encoding {len(entity_texts)} entity names using all-MiniLM-L6-v2...")
    entity_embeddings = model.encode(entity_texts, normalize_embeddings=True)

    resolved_count = 0
    entity_db_records = {}

    for idx, key in enumerate(entity_keys):
        meta = unique_entities[key]
        emb = entity_embeddings[idx]
        raw_name = meta["entity_name"]
        cleaned = entity_texts[idx].lower()

        best_score = 0.0
        best_title = None
        match_method = "unresolved"

        # Check exact string match first
        for cat_idx, c_name in enumerate(catalog_names):
            if c_name.lower() == cleaned or c_name.lower() == raw_name.lower():
                best_score = 1.0
                best_title = catalog_map[cat_idx]
                match_method = "exact"
                break

        # If not exact, check cosine vector similarity
        if not best_title:
            sims = np.dot(catalog_embeddings, emb)
            max_sim_idx = int(np.argmax(sims))
            max_sim = float(sims[max_sim_idx])
            if max_sim >= SIMILARITY_THRESHOLD:
                best_score = max_sim
                best_title = catalog_map[max_sim_idx]
                match_method = "vector_similarity"

        resolved_id = best_title.id if best_title else None
        if resolved_id:
            resolved_count += 1

        # Check if already in DB
        existing_ent = db.query(DemandEntity).filter(
            DemandEntity.entity_name == meta["entity_name"],
            DemandEntity.source == meta["source"]
        ).first()

        if existing_ent:
            existing_ent.embedding_json = emb.tolist()
            existing_ent.resolved_title_id = resolved_id
            existing_ent.match_confidence = best_score
            existing_ent.match_method = match_method
            entity_db_records[key] = existing_ent
        else:
            new_ent = DemandEntity(
                entity_name=meta["entity_name"],
                source=meta["source"],
                geography=meta["geography"],
                external_entity_id=meta["external_entity_id"],
                embedding_json=emb.tolist(),
                resolved_title_id=resolved_id,
                match_confidence=best_score,
                match_method=match_method,
            )
            db.add(new_ent)
            entity_db_records[key] = new_ent

    db.commit()
    print(f"Embedded {len(entity_keys)} entities. Catalog resolved matches: {resolved_count}")

    # Step 4: Ingest Signals
    print("\n" + "=" * 60)
    print("STEP 4: Ingesting Signals into demand_signals Table")
    print("=" * 60)
    signals_added = 0
    today = date.today()

    for row in all_data_rows:
        m_val = row.get("metric_value")
        if pd.isna(m_val):
            continue

        m_name = str(row.get("metric_name", "")).strip()
        e_name = str(row.get("entity_name", "")).strip()
        src = str(row.get("source", "")).strip()
        geo = str(row.get("geography", "GLOBAL")).strip()
        unit = str(row.get("unit", "")).strip()

        # Lookup resolved title
        ent = entity_db_records.get((e_name, src, geo))
        resolved_title_id = ent.resolved_title_id if ent else None

        normalized_val = normalize_metric(m_name, m_val, unit)

        sig = DemandSignal(
            time=datetime.now(),
            title_id=resolved_title_id,
            external_title_key=e_name,
            territory_code=geo,
            source=src,
            metric=m_name,
            value=float(normalized_val),
            unit=unit or "normalized_0_1",
            metadata_extra={
                "raw_value": str(m_val),
                "metric_value_text": str(row.get("metric_value_text", "")),
                "source_ref": str(row.get("source_ref", "")),
                "region_code": str(row.get("region_code", "")),
                "match_confidence": ent.match_confidence if ent else 0.0,
                "match_method": ent.match_method if ent else "unresolved",
            }
        )
        db.add(sig)
        signals_added += 1

    db.commit()
    print(f"Successfully ingested {signals_added} numeric demand signals into demand_signals table.")

    # Step 5: Materialize DemandFeatures for Resolved Titles
    print("\n" + "=" * 60)
    print("STEP 5: Materializing Demand Features")
    print("=" * 60)
    if resolved_count > 0:
        # Group by resolved title and geography
        resolved_signals = db.query(DemandSignal).filter(DemandSignal.title_id.isnot(None)).all()
        from collections import defaultdict
        groups = defaultdict(list)
        for s in resolved_signals:
            groups[(s.title_id, s.territory_code)].append(s.value)

        features_updated = 0
        for (t_id, terr), vals in groups.items():
            avg_score = float(np.mean(vals))
            existing_df = db.query(DemandFeature).filter(
                DemandFeature.title_id == t_id,
                DemandFeature.territory_code == terr,
                DemandFeature.computed_date == today
            ).first()

            if existing_df:
                existing_df.composite_demand_score = avg_score
                existing_df.confidence = 0.85
            else:
                new_df = DemandFeature(
                    title_id=t_id,
                    territory_code=terr,
                    computed_date=today,
                    composite_demand_score=avg_score,
                    data_completeness=1.0,
                    confidence=0.85,
                )
                db.add(new_df)
            features_updated += 1

        db.commit()
        print(f"Materialized {features_updated} DemandFeature rows.")
    else:
        print("No signals directly resolved to catalog titles (all signals stored with title_id=NULL).")

    db.close()
    print("\nIngestion and pgvector embedding complete!")


if __name__ == "__main__":
    run_ingestion()
