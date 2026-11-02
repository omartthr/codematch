"""Interactive, read-only recommendation service for the CodeMatch demo.

The service never executes user supplied code. It parses one Python function,
embeds its source with the pinned CodeT5+ adapter, retrieves candidates from the
frozen Experiment 02 corpus, and optionally applies the Experiment 04 hybrid
reranker selected on the development split.
"""

from __future__ import annotations

import ast
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np

from .dataset import FunctionRecord, load_validated_dataset
from .embedding import EmbeddingAdapter, exact_cosine_scores, validate_and_normalize_vectors
from .evaluation import rank_scores
from .normalizer import normalized_ast
from .parser import FunctionInfo, ParseError, parse_python
from .similarity import sequence_similarity, structural_similarity
from .static_features import StaticFunctionFeatures, extract_static_features, static_similarity


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET_DIR = ROOT / "datasets" / "experiment_02" / "expanded_v1"
DEFAULT_MODEL_DIR = (
    ROOT
    / "models"
    / "codet5p-110m-embedding"
    / "d9f3a534af4252f04b10cd9f78e05037542d10f6"
)
DEFAULT_CACHE_DIR = ROOT / "results" / "experiment_03_embedding_v1" / "cache"
DEFAULT_WEIGHT_FILE = ROOT / "results" / "experiment_04_hybrid_v1" / "dev_weight_selection.json"
MAX_SOURCE_CHARACTERS = 30_000
HYBRID_CANDIDATE_K = 20
HYBRID_CHANNELS = frozenset({"embedding", "ast", "operator_api", "io_side_effect"})


class RecommendationError(ValueError):
    """Raised for invalid input or an unavailable trusted recommendation runtime."""


@dataclass(frozen=True)
class RecommendationItem:
    rank: int
    function_id: str
    name: str
    family_id: str
    source_code: str
    input_contract: str | None
    output_contract: str | None
    assumptions: str | None
    embedding_cosine: float
    embedding_score: float
    raw_ast_score: float
    normalized_ast_score: float
    operator_api_score: float
    io_side_effect_score: float
    hybrid_score: float
    unknown_static_components: tuple[str, ...]


@dataclass(frozen=True)
class RecommendationResult:
    query_name: str
    method: str
    corpus_size: int
    duration_seconds: float
    query_token_count: int | None
    query_truncated: bool
    items: tuple[RecommendationItem, ...]


def _select_top_level_function(source_code: str) -> tuple[FunctionInfo, bytes]:
    if not isinstance(source_code, str) or not source_code.strip():
        raise RecommendationError("Fonksiyon kodu boş olamaz.")
    if len(source_code) > MAX_SOURCE_CHARACTERS:
        raise RecommendationError(
            f"Kaynak kod {MAX_SOURCE_CHARACTERS:,} karakter sınırını aşıyor."
        )
    try:
        python_tree = ast.parse(source_code)
    except SyntaxError as exc:
        location = f"satır {exc.lineno}, sütun {exc.offset}" if exc.lineno else "bilinmeyen konum"
        raise RecommendationError(f"Python sözdizimi hatası: {location}: {exc.msg}") from exc
    top_level = [
        node
        for node in python_tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    if len(top_level) != 1:
        raise RecommendationError(
            "Tam olarak bir üst-seviye Python fonksiyonu girilmelidir. "
            "Fonksiyon gövdesi çalıştırılmaz."
        )
    try:
        parsed = parse_python(source_code)
    except ParseError as exc:
        raise RecommendationError(str(exc)) from exc
    wanted_name = top_level[0].name
    function = next(
        (item for item in parsed.functions if item.identifier == wanted_name),
        None,
    )
    if function is None:
        raise RecommendationError("Üst-seviye fonksiyon Tree-sitter ile çıkarılamadı.")
    return function, parsed.source


class RecommendationEngine:
    """In-process retrieval engine shared by Streamlit and automated tests."""

    def __init__(
        self,
        *,
        adapter: EmbeddingAdapter,
        functions: Sequence[FunctionRecord],
        corpus_vectors: np.ndarray,
        hybrid_weights: Mapping[str, float],
        runtime_status: Mapping[str, object] | None = None,
    ) -> None:
        self.adapter = adapter
        self.functions = tuple(functions)
        if not self.functions:
            raise RecommendationError("Corpus en az bir fonksiyon içermelidir.")
        self.function_ids = tuple(item.function_id for item in self.functions)
        if len(self.function_ids) != len(set(self.function_ids)):
            raise RecommendationError("Corpus fonksiyon kimlikleri benzersiz olmalıdır.")
        self.corpus_vectors = validate_and_normalize_vectors(
            corpus_vectors,
            expected_rows=len(self.functions),
            expected_dimension=adapter.info.dimension,
        )
        if set(hybrid_weights) != HYBRID_CHANNELS:
            raise RecommendationError("Hibrit ağırlık kanalları Experiment 04 ile uyuşmuyor.")
        if any(float(value) < 0 for value in hybrid_weights.values()):
            raise RecommendationError("Hibrit ağırlıklar negatif olamaz.")
        total_weight = sum(float(value) for value in hybrid_weights.values())
        if total_weight <= 0:
            raise RecommendationError("En az bir hibrit ağırlık pozitif olmalıdır.")
        self.hybrid_weights = {
            name: float(value) / total_weight for name, value in hybrid_weights.items()
        }
        self.runtime_status = dict(runtime_status or {})

        self._parsed: dict[str, tuple[FunctionInfo, bytes]] = {}
        self._normalized = {}
        self._static: dict[str, StaticFunctionFeatures] = {}
        for record in self.functions:
            function, source = _select_top_level_function(record.source_code)
            self._parsed[record.function_id] = (function, source)
            self._normalized[record.function_id] = normalized_ast(function, source)
            self._static[record.function_id] = extract_static_features(record.source_code)

    @classmethod
    def from_project_artifacts(
        cls,
        *,
        dataset_dir: Path = DEFAULT_DATASET_DIR,
        model_dir: Path = DEFAULT_MODEL_DIR,
        cache_dir: Path = DEFAULT_CACHE_DIR,
        weight_file: Path = DEFAULT_WEIGHT_FILE,
        batch_size: int = 8,
    ) -> "RecommendationEngine":
        """Load only pinned, hash-validated model/dataset/cache artifacts."""
        from .codet5p_adapter import CodeT5P110MEmbeddingAdapter, run_real_smoke_test
        from .embedding_cache import EmbeddingCacheKey, load_embedding_cache
        from .embedding_experiment import assert_frozen_dataset
        from .model_assets import build_model_manifest, ensure_pinned_snapshot

        dataset_manifest = assert_frozen_dataset(dataset_dir)
        functions, _, _ = load_validated_dataset(dataset_dir)
        function_ids = [item.function_id for item in functions]

        ensure_pinned_snapshot(model_dir, allow_download=False)
        model_manifest = build_model_manifest(model_dir)
        security_review = model_manifest["security"]["custom_code_review"]
        if not security_review["approved_for_pinned_local_experiment"]:
            raise RecommendationError("Sabitlenmiş model güvenlik incelemesini geçemedi.")

        adapter = CodeT5P110MEmbeddingAdapter(
            model_dir,
            batch_size=batch_size,
            max_length=360,
            device="cpu",
        )
        smoke = run_real_smoke_test(adapter)
        if not smoke.get("passed") or not smoke.get("real_model"):
            raise RecommendationError("Gerçek CodeT5+ smoke testi başarısız.")

        cache_key = EmbeddingCacheKey.create(
            dataset_id=dataset_manifest["dataset_id"],
            corpus_sha256=dataset_manifest["artifacts"]["corpus.jsonl"],
            function_ids=function_ids,
            model_info=adapter.info,
        )
        cached = load_embedding_cache(
            cache_dir,
            expected_key=cache_key,
            expected_function_ids=function_ids,
            expected_dimension=adapter.info.dimension,
        )
        if cached is None:
            raise RecommendationError(
                "Experiment 03 corpus embedding cache'i bulunamadı veya mevcut ortamla uyuşmuyor."
            )
        vectors, cache_manifest = cached

        try:
            selection = json.loads(weight_file.read_text(encoding="utf-8"))[
                "full_hybrid_weighted"
            ]
            if selection.get("test_used_for_selection") is not False:
                raise RecommendationError("Hibrit ağırlık seçiminde test split kullanılmış görünüyor.")
            weights = selection["weights"]
        except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
            raise RecommendationError(f"Experiment 04 ağırlıkları yüklenemedi: {exc}") from exc

        return cls(
            adapter=adapter,
            functions=functions,
            corpus_vectors=vectors,
            hybrid_weights=weights,
            runtime_status={
                "real_model": True,
                "fake_adapter_used": False,
                "model_id": adapter.info.model_id,
                "model_revision": adapter.info.revision,
                "dimension": adapter.info.dimension,
                "smoke_test_passed": True,
                "cache_hash_validated": True,
                "cache_vector_sha256": cache_manifest["vector_file_sha256"],
                "dataset_id": dataset_manifest["dataset_id"],
                "corpus_size": len(functions),
                "hybrid_weights": dict(weights),
                "user_code_execution": False,
            },
        )

    def recommend(
        self,
        source_code: str,
        *,
        top_k: int = 5,
        method: str = "hybrid",
        exclude_function_ids: Sequence[str] = (),
    ) -> RecommendationResult:
        if not isinstance(top_k, int) or isinstance(top_k, bool) or not 1 <= top_k <= 20:
            raise RecommendationError("top_k 1 ile 20 arasında bir tam sayı olmalıdır.")
        if method not in {"embedding", "hybrid"}:
            raise RecommendationError("Yöntem 'embedding' veya 'hybrid' olmalıdır.")
        excluded = set(exclude_function_ids)
        unknown_exclusions = excluded.difference(self.function_ids)
        if unknown_exclusions:
            raise RecommendationError(
                f"Corpus dışında dışlama kimliği: {sorted(unknown_exclusions)!r}"
            )

        started = time.perf_counter()
        query_function, query_source = _select_top_level_function(source_code)
        try:
            query_static = extract_static_features(source_code)
        except (SyntaxError, ValueError) as exc:
            raise RecommendationError(f"Statik özellikler çıkarılamadı: {exc}") from exc
        query_normalized = normalized_ast(query_function, query_source)
        query_vector = self.adapter.encode(source_code)
        run_stats = dict(getattr(self.adapter, "last_run_stats", {}))

        cosine_scores = exact_cosine_scores(
            query_vector,
            self.function_ids,
            self.corpus_vectors,
        )
        embedding_rank = [
            candidate_id
            for candidate_id in rank_scores(cosine_scores)
            if candidate_id not in excluded
        ]
        candidate_scores: dict[str, dict[str, object]] = {}
        for record in self.functions:
            candidate_id = record.function_id
            candidate_function, _ = self._parsed[candidate_id]
            raw_score = sequence_similarity(
                query_function.node_types,
                candidate_function.node_types,
            )
            normalized_score = structural_similarity(
                query_normalized,
                self._normalized[candidate_id],
            )
            static = static_similarity(query_static, self._static[candidate_id])
            embedding_score = (cosine_scores[candidate_id] + 1.0) / 2.0
            ast_score = (raw_score + normalized_score) / 2.0
            hybrid_score = (
                self.hybrid_weights["embedding"] * embedding_score
                + self.hybrid_weights["ast"] * ast_score
                + self.hybrid_weights["operator_api"] * static.operator_api_score
                + self.hybrid_weights["io_side_effect"] * static.io_side_effect_score
            )
            candidate_scores[candidate_id] = {
                "embedding_score": embedding_score,
                "raw_ast_score": raw_score,
                "normalized_ast_score": normalized_score,
                "operator_api_score": static.operator_api_score,
                "io_side_effect_score": static.io_side_effect_score,
                "hybrid_score": hybrid_score,
                "unknown_static_components": static.unknown_components,
            }

        if method == "hybrid":
            head_ids = embedding_rank[:HYBRID_CANDIDATE_K]
            reranked_head = rank_scores(
                {
                    candidate_id: float(candidate_scores[candidate_id]["hybrid_score"])
                    for candidate_id in head_ids
                }
            )
            ordered_ids = reranked_head + embedding_rank[HYBRID_CANDIDATE_K:]
        else:
            ordered_ids = embedding_rank

        by_id = {item.function_id: item for item in self.functions}
        items: list[RecommendationItem] = []
        for rank, candidate_id in enumerate(ordered_ids[:top_k], 1):
            record = by_id[candidate_id]
            scores = candidate_scores[candidate_id]
            items.append(
                RecommendationItem(
                    rank=rank,
                    function_id=candidate_id,
                    name=record.name,
                    family_id=record.family_id,
                    source_code=record.source_code,
                    input_contract=record.input_contract,
                    output_contract=record.output_contract,
                    assumptions=record.assumptions,
                    embedding_cosine=float(cosine_scores[candidate_id]),
                    embedding_score=float(scores["embedding_score"]),
                    raw_ast_score=float(scores["raw_ast_score"]),
                    normalized_ast_score=float(scores["normalized_ast_score"]),
                    operator_api_score=float(scores["operator_api_score"]),
                    io_side_effect_score=float(scores["io_side_effect_score"]),
                    hybrid_score=float(scores["hybrid_score"]),
                    unknown_static_components=tuple(scores["unknown_static_components"]),
                )
            )

        token_counts = run_stats.get("token_count_max")
        truncated_count = int(run_stats.get("truncated_count", 0))
        return RecommendationResult(
            query_name=query_function.name,
            method=method,
            corpus_size=len(self.functions),
            duration_seconds=time.perf_counter() - started,
            query_token_count=int(token_counts) if token_counts is not None else None,
            query_truncated=truncated_count > 0,
            items=tuple(items),
        )
