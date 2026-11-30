"""Embedding service with on-disk vector cache and per-block TF-IDF fallback.

- Model path: loads `intfloat/multilingual-e5-small` (or configured model) via
  `sentence-transformers` with the `"query: "` prefix required by E5 symmetric
  clustering/similarity tasks, and L2-normalizes output vectors.
- Cache: single `.npz` file (`embeddings_cache.npz`) in `EMBEDDING_CACHE_DIR`,
  keyed by SHA-256 of `(model_name + "\\n" + redacted_text)`. Stores vectors only,
  never text.
- Fallback: TF-IDF with character n-grams (`char_wb`, 3-5), used when
  `sentence-transformers` is not installed or fails to load. TF-IDF vectors
  depend on the fitted vocabulary, so they are fitted per block at cluster time
  and are NOT cached.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from app.core.config import get_settings
from app.models.enums import EmbeddingMethod

logger = logging.getLogger(__name__)

_CACHE_FILENAME = "embeddings_cache.npz"
_E5_PREFIX = "query: "
_DEFAULT_BATCH_SIZE = 64


@dataclass(frozen=True)
class EmbeddingResult:
    """Result of embedding a batch of redacted texts."""

    vectors: np.ndarray
    method: EmbeddingMethod
    cache_hits: int
    cache_misses: int


def l2_normalize(vectors: np.ndarray) -> np.ndarray:
    """L2-normalize rows of a 2D float32 array safely."""
    arr = np.asarray(vectors, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    if arr.shape[0] == 0:
        return arr
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms = np.where(norms == 0.0, 1.0, norms)
    return (arr / norms).astype(np.float32)


def compute_cache_key(model_name: str, redacted_text: str) -> str:
    """Compute SHA-256 hex key from model name and redacted text."""
    payload = f"{model_name}\n{redacted_text}".encode()
    return hashlib.sha256(payload).hexdigest()


def _load_cache(cache_path: Path) -> dict[str, np.ndarray]:
    if not cache_path.exists():
        return {}
    try:
        with np.load(cache_path, allow_pickle=False) as data:
            keys = data["keys"]
            vecs = data["vectors"]
            return {str(k): vecs[i] for i, k in enumerate(keys)}
    except Exception:
        logger.warning("Embedding cache unreadable; starting fresh cache")
        return {}


def _save_cache(cache_path: Path, cache: dict[str, np.ndarray]) -> None:
    if not cache:
        return
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    keys = np.array(list(cache.keys()), dtype="<U64")
    vectors = np.vstack(list(cache.values())).astype(np.float32)
    tmp_path = cache_path.with_suffix(".tmp.npz")
    np.savez(tmp_path, keys=keys, vectors=vectors)
    tmp_path.replace(cache_path)


def embed_tfidf(redacted_texts: Sequence[str]) -> np.ndarray:
    """Fit TF-IDF character n-grams on a block of redacted texts (not cached)."""
    if not redacted_texts:
        return np.empty((0, 0), dtype=np.float32)
    vectorizer = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        sublinear_tf=True,
        norm="l2",
    )
    try:
        matrix = vectorizer.fit_transform(redacted_texts)
        return l2_normalize(matrix.toarray())
    except ValueError:
        # Handle edge case where all texts have empty vocabulary
        return np.zeros((len(redacted_texts), 1), dtype=np.float32)


def _default_model_encode(model_name: str, texts: list[str]) -> np.ndarray:
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(model_name)
    prefixed = [f"{_E5_PREFIX}{t}" for t in texts]
    encoded = model.encode(
        prefixed,
        batch_size=_DEFAULT_BATCH_SIZE,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return l2_normalize(np.asarray(encoded, dtype=np.float32))


def is_model_available(model_name: str | None = None) -> bool:
    """Return True if sentence-transformers is installed and the model loads."""
    name = model_name or get_settings().EMBEDDING_MODEL_NAME
    try:
        from sentence_transformers import SentenceTransformer

        SentenceTransformer(name)
        return True
    except Exception:
        return False


def embed_texts(
    redacted_texts: Sequence[str],
    *,
    model_name: str | None = None,
    cache_dir: str | Path | None = None,
    encode_fn: Callable[[list[str]], np.ndarray] | None = None,
) -> EmbeddingResult:
    """Embed redacted texts using the configured model with on-disk cache,
    falling back to TF-IDF character n-grams if the model cannot load.
    """
    texts = list(redacted_texts)
    if not texts:
        return EmbeddingResult(
            vectors=np.empty((0, 0), dtype=np.float32),
            method=EmbeddingMethod.MODEL if encode_fn is not None else EmbeddingMethod.TFIDF,
            cache_hits=0,
            cache_misses=0,
        )

    settings = get_settings()
    resolved_model = model_name or settings.EMBEDDING_MODEL_NAME
    resolved_cache_dir = Path(cache_dir or settings.EMBEDDING_CACHE_DIR)
    cache_path = resolved_cache_dir / _CACHE_FILENAME

    cache = _load_cache(cache_path)
    keys = [compute_cache_key(resolved_model, t) for t in texts]
    missing_indices = [i for i, k in enumerate(keys) if k not in cache]

    cache_hits = len(texts) - len(missing_indices)
    cache_misses = len(missing_indices)

    if missing_indices:
        missing_texts = [texts[i] for i in missing_indices]
        try:
            if encode_fn is not None:
                new_vecs = l2_normalize(encode_fn(missing_texts))
            else:
                new_vecs = _default_model_encode(resolved_model, missing_texts)
        except Exception as exc:
            logger.info(
                "Embedding model unavailable (%s); falling back to tfidf for %d texts",
                type(exc).__name__,
                len(texts),
            )
            tfidf_vecs = embed_tfidf(texts)
            return EmbeddingResult(
                vectors=tfidf_vecs,
                method=EmbeddingMethod.TFIDF,
                cache_hits=0,
                cache_misses=len(texts),
            )

        for idx, vec in zip(missing_indices, new_vecs, strict=True):
            cache[keys[idx]] = vec
        _save_cache(cache_path, cache)

    ordered_vecs = np.vstack([cache[k] for k in keys]).astype(np.float32)
    ordered_vecs = l2_normalize(ordered_vecs)

    logger.info(
        "Embedding complete: method=%s count=%d cache_hits=%d cache_misses=%d",
        EmbeddingMethod.MODEL.value,
        len(texts),
        cache_hits,
        cache_misses,
    )
    return EmbeddingResult(
        vectors=ordered_vecs,
        method=EmbeddingMethod.MODEL,
        cache_hits=cache_hits,
        cache_misses=cache_misses,
    )
