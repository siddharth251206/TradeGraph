import pytest
import numpy as np
from src.engine import stage3_content_intelligence

def test_embed_brief_similarity_titles_blending(monkeypatch):
    class MockEmbeddingModel:
        def encode(self, text, normalize_embeddings=True):
            vec = np.ones(384, dtype=np.float32)
            return vec / np.linalg.norm(vec)

    monkeypatch.setattr(stage3_content_intelligence, "_embedding_model", MockEmbeddingModel())
    
    vec_pathaan = np.zeros(384, dtype=np.float32)
    vec_pathaan[0] = 1.0
    
    vec_rrr = np.zeros(384, dtype=np.float32)
    vec_rrr[1] = 1.0

    matrix = np.stack([vec_pathaan, vec_rrr])
    names_map = {"pathaan": 0, "rrr": 1}

    monkeypatch.setattr(stage3_content_intelligence, "_embedding_matrix", matrix)
    monkeypatch.setattr(stage3_content_intelligence, "_title_names_map", names_map)
    monkeypatch.setattr(stage3_content_intelligence, "_title_ids", [101, 102])

    # D. No similarity titles -> text-only behavior
    vec_base = stage3_content_intelligence.embed_brief("some action text")
    vec_base_explicit = stage3_content_intelligence.embed_brief("some action text", similarity_titles=[])
    np.testing.assert_array_equal(vec_base, vec_base_explicit)

    # A. One valid similarity title
    vec_blended_one = stage3_content_intelligence.embed_brief("some action text", similarity_titles=["Pathaan"])
    expected_unnormalized = 0.5 * vec_base + 0.5 * vec_pathaan
    expected_one = expected_unnormalized / np.linalg.norm(expected_unnormalized)
    np.testing.assert_array_almost_equal(vec_blended_one, expected_one, decimal=5)
    
    # B. Multiple valid similarity titles
    vec_blended_multi = stage3_content_intelligence.embed_brief("some action text", similarity_titles=["Pathaan", "RRR"])
    avg_refs = np.mean([vec_pathaan, vec_rrr], axis=0)
    expected_unnormalized_multi = 0.5 * vec_base + 0.5 * avg_refs
    expected_multi = expected_unnormalized_multi / np.linalg.norm(expected_unnormalized_multi)
    np.testing.assert_array_almost_equal(vec_blended_multi, expected_multi, decimal=5)

    # C. Unknown similarity title
    vec_blended_unknown = stage3_content_intelligence.embed_brief("some action text", similarity_titles=["FakeMovie123"])
    np.testing.assert_array_almost_equal(vec_blended_unknown, vec_base, decimal=5)
    
    # Mixed unknown and known
    vec_blended_mixed = stage3_content_intelligence.embed_brief("some action text", similarity_titles=["Pathaan", "FakeMovie123"])
    np.testing.assert_array_almost_equal(vec_blended_mixed, expected_one, decimal=5)

