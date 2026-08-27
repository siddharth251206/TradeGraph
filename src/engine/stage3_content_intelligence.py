"""
Stage 3 — Content Intelligence: Semantic search.

Answers: "What IS it?"

Takes the buyer brief and finds the most semantically similar titles
from the rights-filtered candidate pool.

Two sub-steps:
  A. Embed the buyer brief (MiniLM inference — ~50ms on CPU)
  B. Compute cosine similarity against pre-built title embedding matrix
     (NumPy dot product — <1ms for 100 titles)

With a catalog of 100 movies, we run against the full filtered universe.
No approximate search needed — exact cosine similarity is fast enough.
"""

from __future__ import annotations

import json
import structlog
import numpy as np

logger = structlog.get_logger()

# Lazy-loaded at startup
_embedding_model = None
_title_ids: list[int] = []
_embedding_matrix: np.ndarray | None = None  # shape: (N, 384)


def load_embedding_model(model_name: str = "all-MiniLM-L6-v2") -> None:
    """Load the sentence-transformer model into process memory.

    Called once at startup. Model is kept warm for subsequent requests.
    ~50-100ms per embedding inference after model is loaded.
    """
    global _embedding_model
    from sentence_transformers import SentenceTransformer

    logger.info("Loading embedding model", model=model_name)
    _embedding_model = SentenceTransformer(model_name)
    logger.info("Embedding model loaded", model=model_name)


def load_title_embeddings(db_session) -> int:
    """Load title embeddings from PostgreSQL into a NumPy matrix.

    Called at startup and on catalog change.
    With 100 titles × 384 dimensions = ~154KB — trivially small.

    Returns number of titles loaded.
    """
    global _title_ids, _embedding_matrix
    from src.db.models import Title

    rows = db_session.query(Title.id, Title.embedding_json).filter(
        Title.embedding_json.isnot(None),
        Title.status == "active",
    ).all()

    if not rows:
        logger.warning("No title embeddings found in database")
        _title_ids = []
        _embedding_matrix = None
        return 0

    ids = []
    vectors = []
    expected_dim: int | None = None
    for row in rows:
        raw = row.embedding_json
        if raw is None:
            continue
        # embedding_json is declared JSONB, but historical/mock rows may hold a
        # JSON-encoded *string* ("[0.1, ...]") instead of a native array. Parse both
        # so a single malformed row can never crash startup (fail-safe, skip + log).
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except (ValueError, TypeError):
                logger.warning("Skipping unparseable embedding_json", title_id=row.id)
                continue
        try:
            vec = np.asarray(raw, dtype=np.float32)
        except (ValueError, TypeError):
            logger.warning("Skipping invalid embedding vector", title_id=row.id)
            continue
        if vec.ndim != 1 or vec.size == 0:
            logger.warning("Skipping non-1D/empty embedding", title_id=row.id, shape=tuple(vec.shape))
            continue
        if expected_dim is None:
            expected_dim = vec.size
        elif vec.size != expected_dim:
            logger.warning("Skipping embedding with mismatched dim", title_id=row.id, dim=int(vec.size), expected=expected_dim)
            continue
        ids.append(row.id)
        vectors.append(vec)

    if not vectors:
        logger.warning("No usable title embeddings after parsing")
        _title_ids = []
        _embedding_matrix = None
        return 0

    _title_ids = ids
    _embedding_matrix = np.stack(vectors)  # (N, 384)

    # Normalize rows to unit length for cosine similarity via dot product
    norms = np.linalg.norm(_embedding_matrix, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1, norms)
    _embedding_matrix = _embedding_matrix / norms

    logger.info("Title embeddings loaded", count=len(ids))
    return len(ids)


def embed_brief(text: str) -> np.ndarray:
    """Embed a buyer brief into a 384-dim vector.

    This is the only model inference in the hot path.
    ~50ms on CPU with MiniLM.

    The brief is normalized before embedding:
    - Lowercase
    - Strip extra whitespace
    - (Future: extract key terms from transcript)
    """
    if _embedding_model is None:
        raise RuntimeError("Embedding model not loaded. Call load_embedding_model() at startup.")

    normalized = " ".join(text.lower().split())
    vector = _embedding_model.encode(normalized, normalize_embeddings=True)
    return vector.astype(np.float32)


def semantic_search(
    brief_embedding: np.ndarray,
    available_title_ids: list[int],
    top_k: int = 50,
    exploration_fraction: float = 0.10,
) -> list[tuple[int, float]]:
    """Find the most semantically similar titles to the buyer brief.

    Args:
        brief_embedding: 384-dim normalized brief embedding
        available_title_ids: Title IDs that passed rights filter (Stage 2)
        top_k: Number of candidates to return (default 50 for 100-title catalog)
        exploration_fraction: Fraction of results to fill with random exploration

    Returns:
        List of (title_id, similarity_score) sorted by score descending.
        Similarity is cosine similarity in range [-1, 1], typically [0, 1].
    """
    if _embedding_matrix is None or not _title_ids:
        logger.warning("Embedding matrix not loaded — returning all available titles")
        return [(tid, 0.5) for tid in available_title_ids[:top_k]]

    # Build mask for available titles
    available_set = set(available_title_ids)
    indices = [i for i, tid in enumerate(_title_ids) if tid in available_set]

    if not indices:
        return []

    idx_array = np.array(indices)
    sub_matrix = _embedding_matrix[idx_array]  # (M, 384) where M = available titles
    sub_ids = [_title_ids[i] for i in indices]

    # Cosine similarity = dot product (both vectors are unit-normalized)
    similarities = sub_matrix @ brief_embedding  # shape: (M,)

    # Sort by similarity descending
    n_semantic = max(1, int(top_k * (1 - exploration_fraction)))
    n_explore = top_k - n_semantic

    sorted_indices = np.argsort(similarities)[::-1]

    # Semantic results
    semantic_results = [
        (sub_ids[i], float(similarities[i]))
        for i in sorted_indices[:n_semantic]
    ]

    # Exploration results — random sample from lower-ranked titles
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
