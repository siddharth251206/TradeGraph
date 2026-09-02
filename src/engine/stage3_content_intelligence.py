import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import json
import structlog
import numpy as np

logger = structlog.get_logger()

# Lazy-loaded at startup
_embedding_model = None
_title_ids = []
_embedding_matrix = None
_title_names_map = {}

def load_embedding_model(model_name: str = "all-MiniLM-L6-v2") -> None:
    global _embedding_model
    from sentence_transformers import MultiVectorEncoder

    logger.info("Loading embedding model", model=model_name)
    _embedding_model = MultiVectorEncoder(model_name)
    logger.info("Embedding model loaded", model=model_name)


def load_title_embeddings(db_session) -> int:
    global _title_ids, _embedding_matrix, _title_names_map
    from src.db.models import Title

    rows = db_session.query(Title.id, Title.title, Title.embedding_json).filter(
        Title.embedding_json.isnot(None),
        Title.status == "active",
    ).all()

    if not rows:
        logger.warning("No title embeddings found in database")
        _title_ids = []
        _embedding_matrix = None
        _title_names_map = {}
        return 0

    ids = []
    vectors = []
    names_map = {}
    expected_dim = None

    for row in rows:
        raw = row.embedding_json
        if raw is None:
            continue
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except (ValueError, TypeError):
                continue
        try:
            vec = np.asarray(raw, dtype=np.float32)
        except (ValueError, TypeError):
            continue
        if vec.ndim != 2 or vec.size == 0:
            continue
        if expected_dim is None:
            expected_dim = vec.shape[1]
        elif vec.shape[1] != expected_dim:
            continue
        
        ids.append(row.id)
        vectors.append(vec)
        # Store lowercase normalized name
        names_map[str(row.title).strip().lower()] = len(ids) - 1

    if not vectors:
        _title_ids = []
        _embedding_matrix = None
        _title_names_map = {}
        return 0

    _title_ids = ids
    _embedding_matrix = vectors
    _title_names_map = names_map

    logger.info("Title embeddings loaded", count=len(ids))
    return len(ids)


def embed_brief(text: str, similarity_titles: list[str] = None) -> np.ndarray:
    if _embedding_model is None:
        raise RuntimeError("Embedding model not loaded. Call load_embedding_model() at startup.")

    normalized = " ".join(text.lower().split())

    # Iteration 3: similarity_titles blending (using Option B: text concatenation)
    if similarity_titles:
        valid_titles = []
        for t in similarity_titles:
            norm_name = str(t).strip().lower()
            if norm_name in _title_names_map:
                valid_titles.append(str(t).strip())
        if valid_titles:
            normalized += " " + " ".join(valid_titles)

    vector = _embedding_model.encode(normalized)
    if hasattr(vector, 'cpu'):
        vector = vector.cpu().numpy()
    elif isinstance(vector, list):
        vector = np.array(vector)
    vector = vector.astype(np.float32)

    return vector

def semantic_search(
    brief_embedding: np.ndarray,
    available_title_ids: list[int],
    top_k: int = 50,
    exploration_fraction: float = 0.10,
) -> list[tuple[int, float]]:
    if _embedding_matrix is None or not _title_ids:
        logger.warning("Embedding matrix not loaded - returning all available titles")
        return [(tid, 0.5) for tid in available_title_ids[:top_k]]

    available_set = set(available_title_ids)
    indices = [i for i, tid in enumerate(_title_ids) if tid in available_set]

    if not indices:
        return []

    sub_ids = [_title_ids[i] for i in indices]

    # Compute MaxSim
    similarities = []
    for i in indices:
        doc_emb = _embedding_matrix[i]
        # MaxSim: max similarity over document tokens for each query token, then sum
        sim_matrix = brief_embedding @ doc_emb.T
        raw_score = float(sim_matrix.max(axis=1).sum())
        
        # Normalize to 0-1 scale by dividing by the number of query tokens
        # (Assuming embeddings are L2 normalized, max similarity per token is 1.0)
        num_query_tokens = brief_embedding.shape[0]
        score = max(0.0, min(1.0, raw_score / max(1, num_query_tokens)))
        
        similarities.append(score)
    
    similarities_arr = np.array(similarities)

    n_semantic = max(1, int(top_k * (1 - exploration_fraction)))
    n_explore = top_k - n_semantic

    sorted_indices = np.argsort(similarities_arr)[::-1]

    semantic_results = [
        (sub_ids[i], float(similarities_arr[i]))
        for i in sorted_indices[:n_semantic]
    ]

    explore_pool = list(sorted_indices[n_semantic:])
    if explore_pool and n_explore > 0:
        import random
        n_sample = min(n_explore, len(explore_pool))
        explore_indices = random.sample(explore_pool, n_sample)
        explore_results = [
            (sub_ids[i], float(similarities_arr[i]))
            for i in explore_indices
        ]
    else:
        explore_results = []

    results = semantic_results + explore_results

    logger.debug(
        "Semantic search complete",
        available=len(available_title_ids),
        semantic=len(semantic_results),
        exploration=len(explore_results),
        top_score=float(similarities_arr[sorted_indices[0]]) if len(sorted_indices) > 0 else 0,
    )

    return results

