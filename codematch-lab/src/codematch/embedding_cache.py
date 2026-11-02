"""Hash-bound persistent cache for CodeMatch embedding vectors."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from .embedding import EmbeddingError, EmbeddingModelInfo, validate_and_normalize_vectors


@dataclass(frozen=True)
class EmbeddingCacheKey:
    dataset_id: str
    corpus_sha256: str
    function_ids_sha256: str
    adapter_fingerprint: str

    @classmethod
    def create(
        cls,
        *,
        dataset_id: str,
        corpus_sha256: str,
        function_ids: Sequence[str],
        model_info: EmbeddingModelInfo,
    ) -> "EmbeddingCacheKey":
        id_payload = "\n".join(function_ids).encode("utf-8")
        return cls(
            dataset_id=dataset_id,
            corpus_sha256=corpus_sha256,
            function_ids_sha256=hashlib.sha256(id_payload).hexdigest(),
            adapter_fingerprint=model_info.fingerprint(),
        )

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_embedding_cache(
    cache_dir: Path,
    *,
    key: EmbeddingCacheKey,
    function_ids: Sequence[str],
    vectors: np.ndarray,
    model_info: EmbeddingModelInfo,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    if len(function_ids) != len(set(function_ids)):
        raise EmbeddingError("cannot cache duplicate function IDs")
    normalized = validate_and_normalize_vectors(
        vectors,
        expected_rows=len(function_ids),
        expected_dimension=model_info.dimension,
    )
    cache_dir.mkdir(parents=True, exist_ok=True)
    vector_path = cache_dir / "embeddings.npz"
    temporary = cache_dir / "embeddings.npz.tmp"
    with temporary.open("wb") as handle:
        np.savez_compressed(
            handle,
            function_ids=np.asarray(function_ids, dtype=np.str_),
            vectors=normalized,
        )
    temporary.replace(vector_path)
    manifest = {
        "schema_version": "1.0",
        "cache_key": key.to_dict(),
        "model_info": model_info.to_dict(),
        "function_count": len(function_ids),
        "dimension": model_info.dimension,
        "dtype": str(normalized.dtype),
        "vector_file": vector_path.name,
        "vector_file_sha256": file_sha256(vector_path),
        "extra": dict(extra or {}),
    }
    manifest_path = cache_dir / "embedding_cache_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def load_embedding_cache(
    cache_dir: Path,
    *,
    expected_key: EmbeddingCacheKey,
    expected_function_ids: Sequence[str],
    expected_dimension: int,
) -> tuple[np.ndarray, dict[str, Any]] | None:
    manifest_path = cache_dir / "embedding_cache_manifest.json"
    vector_path = cache_dir / "embeddings.npz"
    if not manifest_path.exists() or not vector_path.exists():
        return None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise EmbeddingError(f"invalid embedding cache manifest: {exc}") from exc
    if manifest.get("cache_key") != expected_key.to_dict():
        return None
    if manifest.get("vector_file_sha256") != file_sha256(vector_path):
        raise EmbeddingError("embedding cache vector hash does not match manifest")
    try:
        with np.load(vector_path, allow_pickle=False) as payload:
            function_ids = payload["function_ids"].tolist()
            vectors = payload["vectors"]
    except (OSError, ValueError, KeyError) as exc:
        raise EmbeddingError(f"invalid embedding vector cache: {exc}") from exc
    if function_ids != list(expected_function_ids):
        return None
    normalized = validate_and_normalize_vectors(
        vectors,
        expected_rows=len(expected_function_ids),
        expected_dimension=expected_dimension,
    )
    return normalized, manifest
