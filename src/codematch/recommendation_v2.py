"""Interactive read-only recommendation and behavioral verification adapter for Dataset v2.

Provides the same clean interfaces as ``codematch.recommendation`` and
``codematch.behavioral_verification`` for the 600-function ``expanded_v2`` corpus
without modifying any frozen Experiment 01–06B artifact.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

import numpy as np

from .behavioral_comparison import ComparisonPolicy
from .behavioral_runner import BehavioralExecutionPolicy
from .behavioral_v2 import (
    BehavioralEngineV2,
    BehavioralRunnerV2,
    DatasetV2FixtureRegistry,
    V2CaseFactory,
    v2_domain_relation,
)
from .behavioral_verification import (
    BehavioralCandidateResult,
    BehavioralVerificationError,
    BehavioralVerificationResult,
)
from .dataset import FunctionRecord, load_validated_dataset
from .dataset_v2_builder import DEFAULT_V2_OUTPUT
from .dataset_v2_schema import DATASET_V2_ID, DATASET_V2_REVISION, validate_v2_dataset_dir
from .embedding_cache import EmbeddingCacheKey, load_embedding_cache, save_embedding_cache
from .recommendation import (
    DEFAULT_MODEL_DIR,
    DEFAULT_WEIGHT_FILE,
    RecommendationEngine,
    RecommendationError,
)


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_V2_RUNTIME_CACHE = ROOT / ".runtime_cache" / "expanded_v2_embeddings"
EXP06B_SPLIT_CACHE_ROOT = ROOT / "results" / "experiment_06b_dataset_v2_integrity" / "cache"


def _try_load_split_vectors(split_dir: Path) -> dict[str, np.ndarray]:
    """Read already-computed split embedding vectors if available (read-only speedup)."""
    npz_path = split_dir / "embeddings.npz"
    if not npz_path.is_file():
        return {}
    try:
        with np.load(npz_path, allow_pickle=False) as payload:
            fids = payload["function_ids"].tolist()
            vecs = payload["vectors"]
        return {str(fid): np.asarray(vec, dtype=np.float32) for fid, vec in zip(fids, vecs)}
    except Exception:
        return {}


def load_v2_recommendation_engine(
    *,
    dataset_dir: Path = DEFAULT_V2_OUTPUT,
    model_dir: Path = DEFAULT_MODEL_DIR,
    cache_dir: Path = DEFAULT_V2_RUNTIME_CACHE,
    weight_file: Path = DEFAULT_WEIGHT_FILE,
    batch_size: int = 16,
) -> RecommendationEngine:
    """Load the pinned CodeT5+ adapter with the 600-function expanded_v2 corpus."""
    from .codet5p_adapter import CodeT5P110MEmbeddingAdapter, run_real_smoke_test
    from .model_assets import build_model_manifest, ensure_pinned_snapshot

    validation = validate_v2_dataset_dir(dataset_dir)
    if not validation["valid"]:
        raise RecommendationError(f"expanded_v2 doğrulaması başarısız: {validation['errors']}")

    dataset_manifest = json.loads((dataset_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    functions, _, _ = load_validated_dataset(dataset_dir)
    function_ids = [item.function_id for item in functions]

    ensure_pinned_snapshot(model_dir, allow_download=False)
    model_manifest = build_model_manifest(model_dir)
    if not model_manifest["security"]["custom_code_review"]["approved_for_pinned_local_experiment"]:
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
    if cached is not None:
        vectors, cache_manifest = cached
        cache_hit = True
    else:
        # Reuse existing frozen train/dev split vectors if present; encode only missing items.
        reused: dict[str, np.ndarray] = {}
        reused.update(_try_load_split_vectors(EXP06B_SPLIT_CACHE_ROOT / "train"))
        reused.update(_try_load_split_vectors(EXP06B_SPLIT_CACHE_ROOT / "dev"))
        missing_records = [fn for fn in functions if fn.function_id not in reused]
        if missing_records:
            encoded_missing = adapter.encode_batch([fn.source_code for fn in missing_records])
            for fn, vec in zip(missing_records, encoded_missing):
                reused[fn.function_id] = vec
        vectors = np.stack([reused[fid] for fid in function_ids], axis=0)
        cache_manifest = save_embedding_cache(
            cache_dir,
            key=cache_key,
            function_ids=function_ids,
            vectors=vectors,
            model_info=adapter.info,
            extra={
                "dataset_revision": DATASET_V2_REVISION,
                "interactive_demo_cache": True,
                "frozen_inference_only": True,
            },
        )
        cache_hit = False

    try:
        selection = json.loads(weight_file.read_text(encoding="utf-8"))["full_hybrid_weighted"]
        weights = selection["weights"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise RecommendationError(f"Experiment 04 hibrit ağırlıkları yüklenemedi: {exc}") from exc

    runtime_status = {
        "real_model": True,
        "fake_adapter_used": False,
        "smoke_test_passed": True,
        "model_id": adapter.info.model_id,
        "model_revision": adapter.info.revision,
        "dimension": adapter.info.dimension,
        "device": adapter.info.device,
        "dataset_id": DATASET_V2_ID,
        "dataset_revision": DATASET_V2_REVISION,
        "corpus_size": len(functions),
        "family_count": dataset_manifest["counts"]["families"],
        "domain_count": dataset_manifest["counts"]["unique_domains"],
        "corpus_sha256": dataset_manifest["artifacts"]["corpus.jsonl"],
        "cache_hit": cache_hit,
        "cache_vector_sha256": cache_manifest["vector_file_sha256"],
        "hybrid_weights": weights,
        "user_code_executed": False,
    }
    return RecommendationEngine(
        adapter=adapter,
        functions=functions,
        corpus_vectors=vectors,
        hybrid_weights=weights,
        runtime_status=runtime_status,
    )


class RegisteredBehavioralVerifierV2:
    """Interactive Behavioral Engine v1.5 adapter for Dataset v2 (expanded_v2)."""

    def __init__(
        self,
        *,
        dataset_dir: Path = DEFAULT_V2_OUTPUT,
        timeout_seconds: float = 5.0,
        batch_size: int = 32,
        seed: int = 1506,
    ) -> None:
        self.dataset_dir = dataset_dir.resolve()
        self.seed = seed
        functions, _, _ = load_validated_dataset(self.dataset_dir)
        self.functions = tuple(functions)
        self.by_id = {item.function_id: item for item in self.functions}
        self.registry = DatasetV2FixtureRegistry(self.dataset_dir)
        self.factory = V2CaseFactory(self.dataset_dir)
        policy = BehavioralExecutionPolicy(timeout_seconds=timeout_seconds)
        comparison_policy = ComparisonPolicy()
        runner = BehavioralRunnerV2(registry=self.registry, policy=policy, batch_size=batch_size)
        self.engine = BehavioralEngineV2(runner=runner, policy=comparison_policy)
        self.security_policy: dict[str, object] = {
            "default_deny": True,
            "user_source_executed": False,
            "execution_target": "SHA-pinned expanded_v2 registry fixture only",
            "worker": "short-lived CodeMatch Python subprocess (behavioral_worker_v2)",
            "timeout_seconds_per_batch": timeout_seconds,
            "batch_size": batch_size,
            "os_sandbox_claim": False,
            "minimum_in_domain_cases": comparison_policy.minimum_in_domain_cases,
        }

    def match_registered_source(self, source_code: str) -> FunctionRecord:
        if not isinstance(source_code, str) or not source_code.strip():
            raise BehavioralVerificationError("Behavioral doğrulama için kod boş olamaz.")
        normalized = source_code.strip()
        matches = [item for item in self.functions if item.source_code.strip() == normalized]
        if len(matches) != 1:
            raise BehavioralVerificationError(
                "Behavioral Engine v1.5 yalnız expanded_v2 corpusundaki kayıtlı bir "
                "fonksiyonun değişmemiş kaynak kodunu kabul eder. Serbest veya düzenlenmiş "
                "kod çalıştırılmadı."
            )
        record = matches[0]
        if not self.registry.is_allowed(record.function_id):
            reason = record.metadata.get("quarantine_reason") or "default-deny policy"
            raise BehavioralVerificationError(
                f"Registry fonksiyonu reddetti ({record.name}): {reason}"
            )
        return record

    def verify_candidates(
        self,
        query_source: str,
        candidate_ids: Sequence[str],
    ) -> BehavioralVerificationResult:
        query = self.match_registered_source(query_source)
        if len(candidate_ids) != len(set(candidate_ids)):
            raise BehavioralVerificationError("Behavioral aday kimlikleri benzersiz olmalıdır.")

        eligible_bundles: list[tuple[int, FunctionRecord, str, tuple]] = []
        pre_results: dict[int, BehavioralCandidateResult] = {}

        for idx, cid in enumerate(candidate_ids):
            cand = self.by_id.get(cid)
            if cand is None:
                raise BehavioralVerificationError(f"Aday expanded_v2 içinde bulunamadı: {cid}")
            if not self.registry.is_allowed(cid):
                q_reason = cand.metadata.get("quarantine_reason") or "default-deny"
                pre_results[idx] = BehavioralCandidateResult(
                    candidate_id=cid,
                    candidate_name=cand.name,
                    classification="execution_blocked",
                    eligible=False,
                    eligibility_reason=f"Karantina / default-deny engeli: {q_reason}",
                    tested_case_count=0,
                    compatible_case_count=0,
                    failed_case_count=0,
                    blocked_case_count=1,
                    execution_error_count=0,
                    counterexamples=(),
                    case_differences=(),
                )
                continue
            if len(query.parameters) != len(cand.parameters):
                pre_results[idx] = BehavioralCandidateResult(
                    candidate_id=cid,
                    candidate_name=cand.name,
                    classification="insufficient_evidence",
                    eligible=False,
                    eligibility_reason=(
                        f"Parametre sayısı farklı ({len(query.parameters)} vs {len(cand.parameters)})."
                    ),
                    tested_case_count=0,
                    compatible_case_count=0,
                    failed_case_count=0,
                    blocked_case_count=0,
                    execution_error_count=0,
                    counterexamples=(),
                    case_differences=(),
                )
                continue
            rel = v2_domain_relation(query, cand)
            cases = self.factory.generate_pair_cases(query, cand, seed=self.seed)
            if not any(case.in_domain for case in cases):
                pre_results[idx] = BehavioralCandidateResult(
                    candidate_id=cid,
                    candidate_name=cand.name,
                    classification="insufficient_evidence",
                    eligible=False,
                    eligibility_reason=f"Ortak geçerli girdi alanı yok (domain ilişkisi: {rel}).",
                    tested_case_count=0,
                    compatible_case_count=0,
                    failed_case_count=0,
                    blocked_case_count=0,
                    execution_error_count=0,
                    counterexamples=(),
                    case_differences=(),
                )
                continue
            eligible_bundles.append((idx, cand, rel, cases))

        if eligible_bundles:
            batch_pairs = [(query.function_id, cand.function_id, cases) for _, cand, _, cases in eligible_bundles]
            batch_out = self.engine.compare_pairs_batched(batch_pairs)
            for (idx, cand, rel, _), pair in zip(eligible_bundles, batch_out):
                counterexamples = tuple(
                    dict(item.counterexample)
                    for item in pair.comparisons
                    if item.counterexample is not None
                )
                differences = tuple(
                    {
                        "case_id": item.case_id,
                        "status": item.status,
                        "differences": list(item.differences),
                    }
                    for item in pair.comparisons
                    if item.differences
                )
                pre_results[idx] = BehavioralCandidateResult(
                    candidate_id=cand.function_id,
                    candidate_name=cand.name,
                    classification=pair.classification,
                    eligible=True,
                    eligibility_reason=f"Ortak domain ({rel}) üzerinde yürütüldü.",
                    tested_case_count=pair.tested_case_count,
                    compatible_case_count=pair.compatible_case_count,
                    failed_case_count=pair.failed_case_count,
                    blocked_case_count=pair.blocked_case_count,
                    execution_error_count=pair.execution_error_count,
                    counterexamples=counterexamples,
                    case_differences=differences,
                )

        ordered = tuple(pre_results[i] for i in range(len(candidate_ids)))
        return BehavioralVerificationResult(
            query_function_id=query.function_id,
            query_name=query.name,
            candidate_results=ordered,
            security_policy=dict(self.security_policy),
        )
