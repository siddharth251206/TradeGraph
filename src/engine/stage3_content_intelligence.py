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
    from sentence_transformers import SentenceTransformer

    logger.info("Loading embedding model", model=model_name)
    _embedding_model = SentenceTransformer(model_name)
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
        if vec.ndim != 1 or vec.size == 0:
            continue
        if expected_dim is None:
            expected_dim = vec.size
        elif vec.size != expected_dim:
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
    _embedding_matrix = np.stack(vectors)
    _title_names_map = names_map

    norms = np.linalg.norm(_embedding_matrix, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1, norms)
    _embedding_matrix = _embedding_matrix / norms

    logger.info("Title embeddings loaded", count=len(ids))
    return len(ids)


def embed_brief(text: str, similarity_titles: list[str] = None) -> np.ndarray:
    if _embedding_model is None:
        raise RuntimeError("Embedding model not loaded. Call load_embedding_model() at startup.")

    normalized = " ".join(text.lower().split())
    vector = _embedding_model.encode(normalized, normalize_embeddings=True)
    vector = vector.astype(np.float32)

    # Iteration 3: similarity_titles blending
    if similarity_titles and _embedding_matrix is not None:
        blend_vectors = []
        for t in similarity_titles:
            norm_name = str(t).strip().lower()
            idx = _title_names_map.get(norm_name)
            if idx is not None:
                blend_vectors.append(_embedding_matrix[idx])
        
        if blend_vectors:
            # We average the text vector and the reference titles vectors
            avg_refs = np.mean(blend_vectors, axis=0)
            # Blend 50% text, 50% references (or adjust as needed)
            vector = 0.5 * vector + 0.5 * avg_refs
            # Re-normalize
            v_norm = np.linalg.norm(vector)
            if v_norm > 0:
                vector = vector / v_norm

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

    idx_array = np.array(indices)
    sub_matrix = _embedding_matrix[idx_array]
    sub_ids = [_title_ids[i] for i in indices]

    similarities = sub_matrix @ brief_embedding

    n_semantic = max(1, int(top_k * (1 - exploration_fraction)))
    n_explore = top_k - n_semantic

    sorted_indices = np.argsort(similarities)[::-1]

    semantic_results = [
        (sub_ids[i], float(similarities[i]))
        for i in sorted_indices[:n_semantic]
    ]

    explore_pool = list(sorted_indices[n_semantic:])
    if explore_pool and n_explore > 0:
        import random
        n_sample = min(n_explore, len(explore_pool))
        explore_indices = random.sample(explore_pool, n_sample)
        explore_results = [
            (sub_ids[i], float(similarities[i]))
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
        top_score=float(similarities[sorted_indices[0]]) if len(sorted_indices) > 0 else 0,
    )

    return results

