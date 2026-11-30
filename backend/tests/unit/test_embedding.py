from pathlib import Path

import numpy as np
import pytest

from app.models.enums import EmbeddingMethod
from app.services.embedding import (
    compute_cache_key,
    embed_texts,
    embed_tfidf,
    is_model_available,
)


def test_embedding_l2_normalized_and_cache_hits(tmp_path: Path) -> None:
    calls = 0

    def fake_encode(texts: list[str]) -> np.ndarray:
        nonlocal calls
        calls += 1
        out = []
        for t in texts:
            out.append([float(len(t)), 1.0, 2.0])
        return np.array(out, dtype=np.float32)

    texts = ["no water in ward 1", "garbage delay in ward 2", "no water in ward 1"]
    res1 = embed_texts(
        texts,
        model_name="test-model-v1",
        cache_dir=tmp_path,
        encode_fn=fake_encode,
    )
    assert res1.method == EmbeddingMethod.MODEL
    assert calls == 1
    assert res1.cache_hits == 0
    assert res1.cache_misses == 3
    norms = np.linalg.norm(res1.vectors, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-5)
    assert np.allclose(res1.vectors[0], res1.vectors[2])

    # Second call with same texts and model -> 100% cache hit, encode_fn not called
    res2 = embed_texts(
        texts,
        model_name="test-model-v1",
        cache_dir=tmp_path,
        encode_fn=fake_encode,
    )
    assert calls == 1
    assert res2.cache_hits == 3
    assert res2.cache_misses == 0
    assert np.allclose(res2.vectors, res1.vectors)

    # Different model name -> cache miss
    assert compute_cache_key("m1", "abc") != compute_cache_key("m2", "abc")
    res3 = embed_texts(
        texts,
        model_name="test-model-v2",
        cache_dir=tmp_path,
        encode_fn=fake_encode,
    )
    assert calls == 2
    assert res3.cache_misses == 3

    # Cache file holds no raw/redacted text
    cache_bytes = (tmp_path / "embeddings_cache.npz").read_bytes()
    assert b"no water in ward 1" not in cache_bytes
    assert b"garbage delay" not in cache_bytes


def test_embedding_falls_back_to_tfidf_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_encode(_texts: list[str]) -> np.ndarray:
        raise ImportError("sentence-transformers missing")

    res = embed_texts(
        ["water supply stopped", "water supply cut off", "pension delayed"],
        model_name="intfloat/multilingual-e5-small",
        cache_dir=tmp_path,
        encode_fn=failing_encode,
    )
    assert res.method == EmbeddingMethod.TFIDF
    assert res.vectors.shape[0] == 3
    norms = np.linalg.norm(res.vectors, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-5)

    # Direct TF-IDF helper produces L2-normalized vectors
    tfidf_vecs = embed_tfidf(["alpha beta", "alpha gamma"])
    assert np.allclose(np.linalg.norm(tfidf_vecs, axis=1), 1.0, atol=1e-5)


@pytest.mark.skipif(
    not is_model_available(),
    reason="sentence-transformers or model not available in environment",
)
def test_optional_real_model_embedding(tmp_path: Path) -> None:
    res = embed_texts(["Water supply stopped in Ward 1"], cache_dir=tmp_path)
    assert res.method == EmbeddingMethod.MODEL
    assert res.vectors.shape[0] == 1
