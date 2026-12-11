"""Model-independent embedding contracts and exact cosine retrieval helpers."""

from __future__ import annotations

import hashlib
import math
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import Any, Mapping, Sequence

import numpy as np


class EmbeddingError(RuntimeError):
    """Raised when an adapter or vector violates the embedding contract."""


@dataclass(frozen=True)
class EmbeddingModelInfo:
    adapter_id: str
    model_id: str
    revision: str
    dimension: int
    dtype: str
    max_length: int | None
    pooling: str
    normalization: str
    preprocessing: str
    device: str
    trust_remote_code: bool
    library_versions: Mapping[str, str]

    def __post_init__(self) -> None:
        if not self.adapter_id or not self.model_id or not self.revision:
            raise EmbeddingError("adapter_id, model_id, and revision are required")
        if self.dimension <= 0:
            raise EmbeddingError("embedding dimension must be positive")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def fingerprint(self) -> str:
        import json

        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def validate_and_normalize_vectors(
    vectors: np.ndarray | Sequence[Sequence[float]],
    *,
    expected_rows: int,
    expected_dimension: int,
) -> np.ndarray:
    """Return finite, row-wise L2-normalized float32 vectors."""
    array = np.asarray(vectors, dtype=np.float32)
    if array.shape != (expected_rows, expected_dimension):
        raise EmbeddingError(
            f"embedding shape {array.shape!r} != {(expected_rows, expected_dimension)!r}"
        )
    if not np.isfinite(array).all():
        raise EmbeddingError("embedding output contains NaN or infinity")
    norms = np.linalg.norm(array, axis=1, keepdims=True)
    if np.any(norms <= 1e-12):
        raise EmbeddingError("embedding output contains a zero-norm vector")
    normalized = array / norms
    if not np.allclose(np.linalg.norm(normalized, axis=1), 1.0, atol=1e-5):
        raise EmbeddingError("failed to L2-normalize embedding vectors")
    return np.ascontiguousarray(normalized, dtype=np.float32)


class EmbeddingAdapter(ABC):
    """Stable boundary used by research runners and future product adapters."""

    @property
    @abstractmethod
    def info(self) -> EmbeddingModelInfo:
        raise NotImplementedError

    @abstractmethod
    def _encode_batch(self, source_codes: Sequence[str]) -> np.ndarray:
        raise NotImplementedError

    def encode_batch(self, source_codes: Sequence[str]) -> np.ndarray:
        materialized = tuple(source_codes)
        if not materialized:
            return np.empty((0, self.info.dimension), dtype=np.float32)
        if any(not isinstance(code, str) or not code.strip() for code in materialized):
            raise EmbeddingError("every source code input must be a non-empty string")
        try:
            raw = self._encode_batch(materialized)
        except EmbeddingError:
            raise
        except Exception as exc:
            raise EmbeddingError(
                f"{self.info.adapter_id} failed to encode batch of {len(materialized)}: {exc}"
            ) from exc
        return validate_and_normalize_vectors(
            raw,
            expected_rows=len(materialized),
            expected_dimension=self.info.dimension,
        )

    def encode(self, source_code: str) -> np.ndarray:
        return self.encode_batch((source_code,))[0]


def cosine_similarity(left: np.ndarray, right: np.ndarray) -> float:
    left_array = validate_and_normalize_vectors(
        np.asarray(left).reshape(1, -1),
        expected_rows=1,
        expected_dimension=np.asarray(left).size,
    )[0]
    right_array = validate_and_normalize_vectors(
        np.asarray(right).reshape(1, -1),
        expected_rows=1,
        expected_dimension=left_array.size,
    )[0]
    score = float(np.dot(left_array, right_array))
    if not math.isfinite(score):
        raise EmbeddingError("cosine similarity is not finite")
    return max(-1.0, min(1.0, score))


def exact_cosine_scores(
    query_vector: np.ndarray,
    candidate_ids: Sequence[str],
    candidate_matrix: np.ndarray,
) -> dict[str, float]:
    """Compute exact cosine scores for normalized vectors without an ANN index."""
    if len(candidate_ids) != len(set(candidate_ids)):
        raise EmbeddingError("candidate IDs must be unique")
    matrix = validate_and_normalize_vectors(
        candidate_matrix,
        expected_rows=len(candidate_ids),
        expected_dimension=np.asarray(query_vector).size,
    )
    query = validate_and_normalize_vectors(
        np.asarray(query_vector).reshape(1, -1),
        expected_rows=1,
        expected_dimension=matrix.shape[1],
    )[0]
    values = matrix @ query
    return {candidate_id: float(score) for candidate_id, score in zip(candidate_ids, values)}


class DeterministicFakeAdapter(EmbeddingAdapter):
    """Dependency-light test double. Never a substitute for a model result."""

    def __init__(self, dimension: int = 8, revision: str = "fake-v1") -> None:
        self._info = EmbeddingModelInfo(
            adapter_id="deterministic-fake-test-only",
            model_id="codematch/fake-not-a-model",
            revision=revision,
            dimension=dimension,
            dtype="float32",
            max_length=None,
            pooling="sha256-test-fixture",
            normalization="codematch-l2",
            preprocessing="utf8-source-code",
            device="cpu",
            trust_remote_code=False,
            library_versions={"numpy": np.__version__},
        )

    @property
    def info(self) -> EmbeddingModelInfo:
        return self._info

    def _encode_batch(self, source_codes: Sequence[str]) -> np.ndarray:
        rows: list[list[float]] = []
        for code in source_codes:
            digest = hashlib.sha512(code.encode("utf-8")).digest()
            values = [
                (digest[index % len(digest)] - 127.5) / 127.5
                for index in range(self.info.dimension)
            ]
            rows.append(values)
        return np.asarray(rows, dtype=np.float32)
