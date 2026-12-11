"""Split-isolated hard-negative mining using frozen CodeT5+ 110M + Behavioral Engine v1.5.

Strict isolation guarantees:
- Train mining indexes ONLY ``split == 'train'`` functions.
- Dev mining indexes ONLY ``split == 'dev'`` functions.
- Test split is NEVER indexed, encoded, or inspected during mining.
- CodeT5+ weights remain completely frozen (inference-only).
- A mined candidate becomes a hard negative ONLY when Behavioral Engine v1.5
  observes a genuine worker counterexample on a ``valid_shared_domain`` input.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from .behavioral_v2 import (
    BehavioralEngineV2,
    DatasetV2FixtureRegistry,
    V2CaseFactory,
    v2_domain_relation,
)
from .codet5p_adapter import CodeT5P110MEmbeddingAdapter, run_real_smoke_test
from .dataset import FunctionRecord
from .embedding import EmbeddingAdapter, exact_cosine_scores
from .embedding_cache import EmbeddingCacheKey, load_embedding_cache, save_embedding_cache
from .evaluation import rank_scores
from .model_assets import CODET5P_REVISION, ensure_pinned_snapshot


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_DIR = ROOT / "models" / "codet5p-110m-embedding" / CODET5P_REVISION


def encode_split_functions(
    functions: Sequence[FunctionRecord],
    *,
    split: str,
    adapter: EmbeddingAdapter,
    cache_dir: Path,
    dataset_id: str,
) -> tuple[list[str], np.ndarray, dict[str, Any]]:
    """Encode functions belonging strictly to one split (never 'test' for mining)."""
    if split not in {"train", "dev"}:
        raise ValueError(f"hard-negative mining is forbidden on split {split!r}; only 'train' or 'dev' allowed")
    split_records = sorted(
        (fn for fn in functions if fn.split == split),
        key=lambda fn: fn.function_id,
    )
    if not split_records:
        raise ValueError(f"no functions available in split {split!r}")
    fids = [fn.function_id for fn in split_records]
    corpus_digest = hashlib.sha256(
        "\n".join(f"{fn.function_id}:{fn.content_sha256}" for fn in split_records).encode("utf-8")
    ).hexdigest()
    key = EmbeddingCacheKey.create(
        dataset_id=f"{dataset_id}:{split}",
        corpus_sha256=corpus_digest,
        function_ids=fids,
        model_info=adapter.info,
    )
    split_cache_dir = cache_dir / split
    cached = load_embedding_cache(
        split_cache_dir,
        expected_key=key,
        expected_function_ids=fids,
        expected_dimension=adapter.info.dimension,
    )
    if cached is not None:
        vectors, manifest = cached
        return fids, vectors, {"cache_hit": True, "split": split, "function_count": len(fids), "manifest": manifest}

    sources = [fn.source_code for fn in split_records]
    vectors = adapter.encode_batch(sources)
    manifest = save_embedding_cache(
        split_cache_dir,
        key=key,
        function_ids=fids,
        vectors=vectors,
        model_info=adapter.info,
        extra={"split": split, "frozen_inference_only": True},
    )
    return fids, vectors, {"cache_hit": False, "split": split, "function_count": len(fids), "manifest": manifest}


def mine_hard_negatives_for_split(
    functions: Sequence[FunctionRecord],
    *,
    split: str,
    adapter: EmbeddingAdapter,
    engine: BehavioralEngineV2,
    case_factory: V2CaseFactory,
    registry: DatasetV2FixtureRegistry,
    cache_dir: Path,
    dataset_id: str,
    top_k: int = 12,
    max_candidates_per_anchor: int = 4,
    seed: int = 1506,
) -> dict[str, Any]:
    """Retrieve semantically close same-split candidates via frozen CodeT5+ and verify counterexamples."""
    if split not in {"train", "dev"}:
        raise ValueError(f"mining disallowed on split {split!r}")

    fids, vectors, encode_meta = encode_split_functions(
        functions,
        split=split,
        adapter=adapter,
        cache_dir=cache_dir,
        dataset_id=dataset_id,
    )
    by_id = {fn.function_id: fn for fn in functions if fn.split == split}
    vec_by_id = dict(zip(fids, vectors))

    # Anchors: primary equivalent_1 of each family in this split
    anchors = sorted(
        (
            fn
            for fn in by_id.values()
            if fn.metadata.get("role") == "equivalent_1" and registry.is_allowed(fn.function_id)
        ),
        key=lambda fn: fn.function_id,
    )

    candidate_pool_ids = [fid for fid in fids if registry.is_allowed(fid)]
    candidate_matrix = np.stack([vec_by_id[fid] for fid in candidate_pool_ids], axis=0)

    selected_pairs: list[tuple[FunctionRecord, FunctionRecord, float, int]] = []
    pair_case_bundles: list[tuple[str, str, tuple[Any, ...]]] = []

    for anchor in anchors:
        # Exclude self from ranking
        other_indices = [i for i, cid in enumerate(candidate_pool_ids) if cid != anchor.function_id]
        other_ids = [candidate_pool_ids[i] for i in other_indices]
        other_vecs = candidate_matrix[other_indices]
        scores = exact_cosine_scores(vec_by_id[anchor.function_id], other_ids, other_vecs)
        ranked = rank_scores(scores)

        picked = 0
        for rank_pos, cand_id in enumerate(ranked[:top_k], 1):
            cand = by_id[cand_id]
            # Do not mine declared equivalent implementations of the same family as negatives
            if cand.family_id == anchor.family_id and str(cand.metadata.get("role", "")).startswith("equivalent"):
                continue
            if len(anchor.parameters) != len(cand.parameters):
                continue
            rel = v2_domain_relation(anchor, cand)
            if rel not in {"same_declared_domain", "different_declared_domains"}:
                continue
            cases = case_factory.generate_pair_cases(anchor, cand, seed=seed)
            if not any(case.in_domain for case in cases):
                continue
            selected_pairs.append((anchor, cand, float(scores[cand_id]), rank_pos))
            pair_case_bundles.append((anchor.function_id, cand.function_id, cases))
            picked += 1
            if picked >= max_candidates_per_anchor:
                break

    batch_results = engine.compare_pairs_batched(pair_case_bundles) if pair_case_bundles else []

    verified_negatives: list[dict[str, Any]] = []
    mined_evidence_rows: list[dict[str, Any]] = []
    observable_diffs = {
        "execution_status",
        "exception_type",
        "return_type",
        "return_value",
        "input_mutation",
        "observable_input_state",
    }

    for (anchor, cand, cos_score, rank_pos), (_, _, cases), res in zip(
        selected_pairs, pair_case_bundles, batch_results
    ):
        case_lookup = {c.case_id: c for c in cases}
        counterexamples = []
        for comp in res.comparisons:
            case = case_lookup[comp.case_id]
            mined_evidence_rows.append(
                {
                    "source_stage": f"codet5p_hard_negative_mining_{split}",
                    "query_function_id": anchor.function_id,
                    "candidate_function_id": cand.function_id,
                    "case_id": comp.case_id,
                    "case_status": comp.status,
                    "differences": list(comp.differences),
                    "input_domain_status": case.metadata.get("input_domain_status"),
                    "query_result": comp.query_result.to_dict(),
                    "candidate_result": comp.candidate_result.to_dict(),
                    "counterexample": comp.counterexample,
                }
            )
            if (
                comp.counterexample
                and case.metadata.get("input_domain_status") == "valid_shared_domain"
                and observable_diffs.intersection(comp.differences)
            ):
                ev_id = "negcx:" + hashlib.sha256(
                    f"{anchor.function_id}|{cand.function_id}|{comp.case_id}".encode("utf-8")
                ).hexdigest()[:18]
                cx = dict(comp.counterexample)
                cx["evidence_id"] = ev_id
                cx["input_domain_status"] = "valid_shared_domain"
                counterexamples.append(cx)

        if counterexamples:
            verified_negatives.append(
                {
                    "query_function_id": anchor.function_id,
                    "candidate_function_id": cand.function_id,
                    "query_name": anchor.name,
                    "candidate_name": cand.name,
                    "query_family_id": anchor.family_id,
                    "candidate_family_id": cand.family_id,
                    "split": split,
                    "same_family": anchor.family_id == cand.family_id,
                    "negative_source": "codet5p_frozen_hard_negative_mining",
                    "codet5p_cosine_similarity": round(cos_score, 6),
                    "codet5p_rank_in_split": rank_pos,
                    "model_id": adapter.info.model_id,
                    "model_revision": adapter.info.revision,
                    "declared_domain_relation": v2_domain_relation(anchor, cand),
                    "counterexample_count": len(counterexamples),
                    "evidence_id": counterexamples[0]["evidence_id"],
                    "counterexamples": counterexamples,
                    "source_hashes": {
                        anchor.function_id: anchor.content_sha256,
                        cand.function_id: cand.content_sha256,
                    },
                }
            )

    return {
        "split": split,
        "indexed_function_ids": fids,
        "anchor_count": len(anchors),
        "evaluated_candidate_pair_count": len(selected_pairs),
        "verified_hard_negative_pair_count": len(verified_negatives),
        "cross_family_hard_negative_count": sum(1 for row in verified_negatives if not row["same_family"]),
        "same_family_hard_negative_count": sum(1 for row in verified_negatives if row["same_family"]),
        "encoding_metadata": encode_meta,
        "verified_negatives": verified_negatives,
        "evidence_rows": mined_evidence_rows,
    }


def load_frozen_codet5p_adapter(model_dir: Path = DEFAULT_MODEL_DIR) -> tuple[CodeT5P110MEmbeddingAdapter, dict[str, Any]]:
    """Load the pinned local CodeT5+ 110M snapshot and run real smoke verification."""
    pinned = ensure_pinned_snapshot(model_dir, allow_download=False)
    adapter = CodeT5P110MEmbeddingAdapter(pinned, batch_size=16, device="cpu")
    smoke = run_real_smoke_test(adapter)
    return adapter, smoke
