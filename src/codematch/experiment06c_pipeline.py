"""End-to-end Experiment 06C pipeline: Multi-Language Dataset v3 (expanded_v3),
split-isolated frozen CodeT5+ hard-negative mining (within- and cross-language),
zero-inflation contrastive triplet export, 7-way leakage audit, and locked
baseline zero-shot multi-language evaluation on the held-out test split.

Run directly from terminal:
    PYTHONPATH=src python -m codematch.experiment06c_pipeline
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
import time
from collections import Counter, defaultdict
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from .dataset import FunctionRecord, QrelRecord, QueryRecord, load_validated_dataset, read_jsonl, write_jsonl
from .dataset_v2_builder import DEFAULT_V2_OUTPUT
from .dataset_v2_schema import sha256_file
from .dataset_v3_builder import (
    DATASET_V3_ID,
    DATASET_V3_REVISION,
    DEFAULT_V3_OUTPUT,
    QualityFilterConfig,
    build_dataset_v3,
)
from .dataset_v3_integrity import audit_v3_split_leakage
from .embedding import EmbeddingAdapter, validate_and_normalize_vectors
from .embedding_cache import EmbeddingCacheKey, load_embedding_cache, save_embedding_cache
from .evaluation import rank_scores
from .hard_negative_mining import (
    DEFAULT_MODEL_DIR,
    load_frozen_codet5p_adapter,
)
from .multilang_acquire import DEFAULT_CACHE_ROOT


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESULTS_DIR = ROOT / "results" / "experiment_06c_multilang_dataset_v3"
DEFAULT_EMBED_CACHE_DIR = ROOT / ".runtime_cache" / "exp06c_embeddings"
DEFAULT_EXP06B_RESULTS = ROOT / "results" / "experiment_06b_dataset_v2_integrity"


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _pkg_version(name: str) -> str | None:
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def _load_v2_verified_evidence(exp06b_results_dir: Path) -> tuple[set[tuple[str, str]], dict[str, list[dict[str, Any]]]]:
    """Load read-only Experiment 06B formal positives and behavioral counterexample negatives."""
    formal_pos_pairs: set[tuple[str, str]] = set()
    pos_path = exp06b_results_dir / "verified_positive_pairs.jsonl"
    if pos_path.exists():
        for _, row in read_jsonl(pos_path):
            q_id = row.get("query_function_id")
            c_id = row.get("candidate_function_id")
            if isinstance(q_id, str) and isinstance(c_id, str):
                a, b = f"v3:py:v2:{q_id}", f"v3:py:v2:{c_id}"
                formal_pos_pairs.add((min(a, b), max(a, b)))

    behav_negs_by_anchor: dict[str, list[dict[str, Any]]] = defaultdict(list)
    neg_path = exp06b_results_dir / "verified_negative_pairs.jsonl"
    if neg_path.exists():
        for _, row in read_jsonl(neg_path):
            q_id = row.get("query_function_id")
            c_id = row.get("candidate_function_id")
            if isinstance(q_id, str) and isinstance(c_id, str):
                a, b = f"v3:py:v2:{q_id}", f"v3:py:v2:{c_id}"
                ev_id = str(row.get("evidence_id") or "")
                cos = row.get("codet5p_cosine_similarity")
                behav_negs_by_anchor[a].append({"negative_id": b, "evidence_id": ev_id, "cosine": cos})
                behav_negs_by_anchor[b].append({"negative_id": a, "evidence_id": ev_id, "cosine": cos})
    return formal_pos_pairs, behav_negs_by_anchor


def _encode_split_length_bucketed_cached(
    functions: Sequence[FunctionRecord],
    *,
    split: str,
    adapter: EmbeddingAdapter,
    cache_dir: Path,
    dataset_id: str,
    allow_test_readonly: bool = False,
    chunk_size: int = 256,
) -> tuple[list[str], np.ndarray, dict[str, Any]]:
    """Encode functions in one split with length-sorted batching and exact cache key compatibility."""
    if split not in {"train", "dev"} and not (allow_test_readonly and split == "test"):
        raise ValueError(f"encoding disallowed on split {split!r}")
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
    cache_ds_id = f"{dataset_id}:test_readonly_eval" if split == "test" else f"{dataset_id}:{split}"
    key = EmbeddingCacheKey.create(
        dataset_id=cache_ds_id,
        corpus_sha256=corpus_digest,
        function_ids=fids,
        model_info=adapter.info,
    )
    sub_name = "test_readonly_eval" if split == "test" else split
    split_cache_dir = cache_dir / sub_name
    cached = load_embedding_cache(
        split_cache_dir,
        expected_key=key,
        expected_function_ids=fids,
        expected_dimension=adapter.info.dimension,
    )
    if cached is not None:
        vectors, manifest = cached
        return fids, vectors, {"cache_hit": True, "split": split, "function_count": len(fids), "manifest": manifest}

    # Length-sort sequences to avoid padding short functions to long batch max_length
    sources = [fn.source_code for fn in split_records]
    order = sorted(range(len(sources)), key=lambda i: (len(sources[i]), i))
    sorted_sources = [sources[i] for i in order]
    chunks: list[np.ndarray] = []
    for start in range(0, len(sorted_sources), chunk_size):
        chunk = sorted_sources[start : start + chunk_size]
        chunks.append(adapter.encode_batch(chunk))
        done = min(start + chunk_size, len(sorted_sources))
        print(f"[exp06c:{split}] encoded {done}/{len(sorted_sources)} functions", flush=True)
    sorted_vectors = np.concatenate(chunks, axis=0)
    vectors = np.empty_like(sorted_vectors)
    for sorted_pos, orig_idx in enumerate(order):
        vectors[orig_idx] = sorted_vectors[sorted_pos]

    manifest = save_embedding_cache(
        split_cache_dir,
        key=key,
        function_ids=fids,
        vectors=vectors,
        model_info=adapter.info,
        extra={"split": split, "frozen_inference_only": True, "length_bucketed": True},
    )
    return fids, vectors, {"cache_hit": False, "split": split, "function_count": len(fids), "manifest": manifest}


def mine_v3_hard_negatives_for_split(
    functions: Sequence[FunctionRecord],
    *,
    split: str,
    adapter: EmbeddingAdapter,
    cache_dir: Path,
    dataset_id: str,
    v2_behavioral_negs: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
    max_same_lang_negs: int = 2,
    max_cross_lang_negs: int = 2,
) -> dict[str, Any]:
    """Strictly split-isolated frozen CodeT5+ hard-negative mining (train or dev ONLY)."""
    if split not in {"train", "dev"}:
        raise ValueError(f"hard-negative mining is forbidden on split {split!r}; only 'train' or 'dev' allowed")

    fids, vectors, encode_meta = _encode_split_length_bucketed_cached(
        functions,
        split=split,
        adapter=adapter,
        cache_dir=cache_dir,
        dataset_id=dataset_id,
    )
    by_id = {fn.function_id: fn for fn in functions if fn.split == split}
    idx_by_id = {fid: idx for idx, fid in enumerate(fids)}

    norm_vectors = validate_and_normalize_vectors(
        vectors,
        expected_rows=len(fids),
        expected_dimension=adapter.info.dimension,
    )
    sim_matrix = norm_vectors @ norm_vectors.T

    mined_by_anchor: dict[str, list[dict[str, Any]]] = {}
    same_lang_mined = 0
    cross_lang_mined = 0
    behavioral_merged = 0

    for anchor_idx, anchor_fid in enumerate(fids):
        anchor = by_id[anchor_fid]
        if anchor.metadata.get("quarantined") or anchor.metadata.get("semantic_role") != "equivalent":
            continue

        scores = sim_matrix[anchor_idx]
        # Sort descending by score, deterministic tie-break by function_id
        order = sorted(range(len(fids)), key=lambda i: (-float(scores[i]), fids[i]))

        anchor_near = anchor.metadata.get("near_clone_cluster_id")
        candidates: list[dict[str, Any]] = []
        seen_neg_ids: set[str] = set()

        # Priority 1: Verified Behavioral Engine v1.5 counterexamples (same split only!)
        if v2_behavioral_negs and anchor_fid in v2_behavioral_negs:
            valid_bnegs = [
                entry
                for entry in v2_behavioral_negs[anchor_fid]
                if entry["negative_id"] in by_id
                and not by_id[entry["negative_id"]].metadata.get("quarantined")
                and by_id[entry["negative_id"]].function_id != anchor_fid
            ]
            # Sort deterministically by actual v3 split cosine descending
            valid_bnegs.sort(
                key=lambda e: (-float(scores[idx_by_id[e["negative_id"]]]), e["negative_id"])
            )
            for entry in valid_bnegs[:2]:
                neg_fid = entry["negative_id"]
                if neg_fid in seen_neg_ids:
                    continue
                seen_neg_ids.add(neg_fid)
                neg_fn = by_id[neg_fid]
                cos_val = round(float(scores[idx_by_id[neg_fid]]), 6)
                candidates.append(
                    {
                        "negative_function_id": neg_fid,
                        "negative_language": neg_fn.language,
                        "negative_family_id": neg_fn.family_id,
                        "negative_pair_kind": "within_language" if neg_fn.language == anchor.language else "cross_language",
                        "negative_evidence_type": "behavioral_worker_counterexample_verified",
                        "negative_evidence_id": entry.get("evidence_id") or f"behav_v2:{anchor_fid}:{neg_fid}",
                        "codet5p_cosine_similarity": cos_val,
                    }
                )
                behavioral_merged += 1

        # Priority 2: Frozen CodeT5+ semantically hardest different-family negatives
        same_added = 0
        cross_added = 0
        for rank_idx, idx in enumerate(order, start=1):
            if same_added >= max_same_lang_negs and cross_added >= max_cross_lang_negs:
                break
            cand_fid = fids[idx]
            if cand_fid == anchor_fid or cand_fid in seen_neg_ids:
                continue
            cand = by_id[cand_fid]
            if cand.metadata.get("quarantined"):
                continue
            # Exclude same family (unless explicit v2 hard_negative!)
            if cand.family_id == anchor.family_id and cand.metadata.get("semantic_role") != "hard_negative":
                continue
            # Exclude accidental cross-family near-clone clusters so we never false-negative a near-clone
            cand_near = cand.metadata.get("near_clone_cluster_id")
            if anchor_near is not None and cand_near == anchor_near:
                continue

            is_same_lang = cand.language == anchor.language
            if is_same_lang and same_added >= max_same_lang_negs:
                continue
            if not is_same_lang and cross_added >= max_cross_lang_negs:
                continue

            cos_val = round(float(scores[idx]), 6)
            ev_type = (
                "v2_declared_hard_negative_codet5p_ranked"
                if cand.family_id == anchor.family_id
                else "codet5p_frozen_hard_negative_distinct_family"
            )
            ev_id = "hn:" + hashlib.sha256(f"{split}|{anchor_fid}|{cand_fid}".encode("utf-8")).hexdigest()[:12]
            candidates.append(
                {
                    "negative_function_id": cand_fid,
                    "negative_language": cand.language,
                    "negative_family_id": cand.family_id,
                    "negative_pair_kind": "within_language" if is_same_lang else "cross_language",
                    "negative_evidence_type": ev_type,
                    "negative_evidence_id": ev_id,
                    "codet5p_cosine_similarity": cos_val,
                    "retrieval_rank": rank_idx,
                }
            )
            seen_neg_ids.add(cand_fid)
            if is_same_lang:
                same_added += 1
                same_lang_mined += 1
            else:
                cross_added += 1
                cross_lang_mined += 1

        if candidates:
            mined_by_anchor[anchor_fid] = candidates

    return {
        "split": split,
        "encode_meta": encode_meta,
        "anchor_count": len(mined_by_anchor),
        "same_lang_mined_count": same_lang_mined,
        "cross_lang_mined_count": cross_lang_mined,
        "behavioral_verified_merged_count": behavioral_merged,
        "mined_by_anchor": mined_by_anchor,
    }


def export_v3_contrastive_triplets(
    functions: Sequence[FunctionRecord],
    *,
    split: str,
    mined_by_anchor: Mapping[str, Sequence[Mapping[str, Any]]],
    v2_formal_positives: set[tuple[str, str]],
    max_triplets_per_family: int = 12,
) -> dict[str, Any]:
    """Build zero-inflation, strictly split-isolated multi-language contrastive triplets.

    Every canonical undirected positive pair ``(min(a,b), max(a,b))`` produces at most ONE
    triplet (no reverse-pair inflation), paired with its highest-priority hard negative
    (behavioral counterexample if available, otherwise alternating hardest same-language
    and cross-language frozen CodeT5+ negative).
    """
    if split not in {"train", "dev"}:
        raise ValueError(f"contrastive triplet export is forbidden on split {split!r}")

    split_fns = [fn for fn in functions if fn.split == split]
    by_id = {fn.function_id: fn for fn in split_fns}
    by_family: dict[str, list[FunctionRecord]] = defaultdict(list)
    for fn in split_fns:
        if not fn.metadata.get("quarantined") and fn.metadata.get("semantic_role") == "equivalent":
            by_family[fn.family_id].append(fn)

    triplets: list[dict[str, Any]] = []
    excluded_pairs: list[dict[str, Any]] = []
    seen_canonical_pos: set[tuple[str, str]] = set()
    neg_mode_toggle = 0

    for fam_id in sorted(by_family.keys()):
        members = sorted(by_family[fam_id], key=lambda fn: (fn.language, fn.function_id))
        if len(members) < 2:
            continue

        # Collect all canonical distinct positive pairs within this family
        pos_pairs: list[tuple[FunctionRecord, FunctionRecord]] = []
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                if a.content_sha256 == b.content_sha256:
                    excluded_pairs.append(
                        {"pair": [a.function_id, b.function_id], "split": split, "reason": "exact_duplicate"}
                    )
                    continue
                if a.language == b.language and a.metadata.get("normalized_ast_sha256") == b.metadata.get("normalized_ast_sha256"):
                    excluded_pairs.append(
                        {"pair": [a.function_id, b.function_id], "split": split, "reason": "same_language_alpha_duplicate"}
                    )
                    continue
                canon = (min(a.function_id, b.function_id), max(a.function_id, b.function_id))
                if canon in seen_canonical_pos:
                    continue
                seen_canonical_pos.add(canon)
                pos_pairs.append((a, b))

        # Prioritize diversity across language pairs if capping a large family
        pos_pairs.sort(
            key=lambda ab: (
                0 if ab[0].language != ab[1].language else 1,
                ab[0].language,
                ab[1].language,
                ab[0].function_id,
                ab[1].function_id,
            )
        )
        kept_pairs = pos_pairs[:max_triplets_per_family]
        for dropped_a, dropped_b in pos_pairs[max_triplets_per_family:]:
            excluded_pairs.append(
                {
                    "pair": [dropped_a.function_id, dropped_b.function_id],
                    "split": split,
                    "reason": "family_triplet_cap",
                }
            )

        for anchor, pos in kept_pairs:
            # Select hard negative for anchor (fallback to pos if anchor had none)
            cand_negs = list(mined_by_anchor.get(anchor.function_id, ()))
            if not cand_negs:
                cand_negs = list(mined_by_anchor.get(pos.function_id, ()))
            if not cand_negs:
                excluded_pairs.append(
                    {"pair": [anchor.function_id, pos.function_id], "split": split, "reason": "no_hard_negative"}
                )
                continue

            # Prefer behavioral verified negative if present; else alternate same-lang / cross-lang hard negative
            behav = [c for c in cand_negs if c["negative_evidence_type"] == "behavioral_worker_counterexample_verified"]
            if behav:
                chosen_neg = behav[0]
            else:
                want_kind = "within_language" if (neg_mode_toggle % 2 == 0) else "cross_language"
                neg_mode_toggle += 1
                preferred = [c for c in cand_negs if c["negative_pair_kind"] == want_kind]
                chosen_neg = preferred[0] if preferred else cand_negs[0]

            neg_fn = by_id[chosen_neg["negative_function_id"]]
            canon_pair = (min(anchor.function_id, pos.function_id), max(anchor.function_id, pos.function_id))
            src_ds = str(anchor.metadata.get("source_dataset"))
            if src_ds == "expanded_v2":
                pos_ev_type = (
                    "formal_exhaustive_domain_proof"
                    if canon_pair in v2_formal_positives
                    else "controlled_synthetic_contract_aligned"
                )
            else:
                pos_ev_type = str(anchor.metadata.get("positive_evidence_type"))

            pos_ev_id = "pos:" + hashlib.sha256(f"{fam_id}|{canon_pair[0]}|{canon_pair[1]}".encode("utf-8")).hexdigest()[:12]
            triplet_id = "tr:" + hashlib.sha256(
                f"{split}|{anchor.function_id}|{pos.function_id}|{neg_fn.function_id}".encode("utf-8")
            ).hexdigest()[:14]

            pair_type = "within_language" if anchor.language == pos.language else "cross_language"
            lang_pair = "<->".join(sorted([anchor.language, pos.language]))

            triplets.append(
                {
                    "triplet_id": triplet_id,
                    "split": split,
                    "dataset_revision": DATASET_V3_REVISION,
                    "family_id": fam_id,
                    "source_dataset": src_ds,
                    "license_spdx": anchor.source.license_spdx,
                    "license_tier": anchor.metadata.get("license_tier"),
                    "pair_type": pair_type,
                    "language_pair": lang_pair,
                    "anchor_function_id": anchor.function_id,
                    "positive_function_id": pos.function_id,
                    "hard_negative_function_id": neg_fn.function_id,
                    "anchor_language": anchor.language,
                    "positive_language": pos.language,
                    "hard_negative_language": neg_fn.language,
                    "anchor_source_code": anchor.source_code,
                    "positive_source_code": pos.source_code,
                    "hard_negative_source_code": neg_fn.source_code,
                    "positive_evidence_id": pos_ev_id,
                    "positive_evidence_type": pos_ev_type,
                    "negative_evidence_id": chosen_neg["negative_evidence_id"],
                    "negative_evidence_type": chosen_neg["negative_evidence_type"],
                    "negative_pair_kind": chosen_neg["negative_pair_kind"],
                    "negative_codet5p_cosine": chosen_neg["codet5p_cosine_similarity"],
                }
            )

    summary = {
        "split": split,
        "triplet_count": len(triplets),
        "excluded_pair_count": len(excluded_pairs),
        "unique_families": len({t["family_id"] for t in triplets}),
        "unique_anchors": len({t["anchor_function_id"] for t in triplets}),
        "unique_positives": len({t["positive_function_id"] for t in triplets}),
        "unique_hard_negatives": len({t["hard_negative_function_id"] for t in triplets}),
        "by_pair_type": dict(sorted(Counter(t["pair_type"] for t in triplets).items())),
        "by_language_pair": dict(sorted(Counter(t["language_pair"] for t in triplets).items())),
        "by_source_dataset": dict(sorted(Counter(t["source_dataset"] for t in triplets).items())),
        "by_positive_evidence_type": dict(sorted(Counter(t["positive_evidence_type"] for t in triplets).items())),
        "by_negative_evidence_type": dict(sorted(Counter(t["negative_evidence_type"] for t in triplets).items())),
        "by_license_tier": dict(sorted(Counter(t["license_tier"] for t in triplets).items())),
    }
    return {"triplets": triplets, "excluded_pairs": excluded_pairs, "summary": summary}


def mask_function_name_in_source(source_code: str, func_name: str, replacement: str = "func") -> str:
    """Anonymize a function's own identifier name (including recursive self-calls) for anti-cheating eval."""
    if not func_name or not func_name.isidentifier():
        return source_code
    return re.sub(rf"\b{re.escape(func_name)}\b", replacement, source_code)


def _dcg_at_k(relevances: Sequence[int], k: int) -> float:
    total = 0.0
    for idx, rel in enumerate(relevances[:k], start=1):
        if rel > 0:
            total += (2**rel - 1) / math.log2(idx + 1)
    return total


def _evaluate_vectors_on_test(
    test_fns: Sequence[FunctionRecord],
    test_queries: Sequence[QueryRecord],
    qrels: Sequence[QrelRecord],
    fids: Sequence[str],
    vectors: np.ndarray,
    dimension: int,
) -> dict[str, Any]:
    by_id = {fn.function_id: fn for fn in test_fns}
    idx_by_id = {fid: idx for idx, fid in enumerate(fids)}
    norm_vectors = validate_and_normalize_vectors(
        vectors,
        expected_rows=len(fids),
        expected_dimension=dimension,
    )
    sim_matrix = norm_vectors @ norm_vectors.T

    qrels_by_q: dict[str, dict[str, int]] = defaultdict(dict)
    for qr in qrels:
        if qr.corpus_id in by_id and qr.relevance is not None:
            qrels_by_q[qr.query_id][qr.corpus_id] = int(qr.relevance)

    def _compute_metrics_for_subset(
        subset_queries: Sequence[QueryRecord],
        candidate_filter_fn=None,
    ) -> dict[str, Any]:
        mrr10_vals: list[float] = []
        ndcg10_vals: list[float] = []
        r1_vals: list[float] = []
        r5_vals: list[float] = []
        r10_vals: list[float] = []
        evaluated = 0

        for q in subset_queries:
            q_fn = by_id.get(q.function_id)
            if q_fn is None:
                continue
            rel_map = qrels_by_q.get(q.query_id, {})
            cand_indices = [
                i
                for i, fid in enumerate(fids)
                if fid != q.function_id and (candidate_filter_fn is None or candidate_filter_fn(q_fn, by_id[fid]))
            ]
            pos_ids = {cid for cid in (fids[i] for i in cand_indices) if rel_map.get(cid, 0) > 0}
            if not pos_ids:
                continue
            evaluated += 1
            scores = sim_matrix[idx_by_id[q.function_id]]
            ranked = sorted(cand_indices, key=lambda i: (-float(scores[i]), fids[i]))
            ranked_fids = [fids[i] for i in ranked]
            ranked_rels = [rel_map.get(cid, 0) for cid in ranked_fids]

            rr = 0.0
            for rank_pos, rel in enumerate(ranked_rels[:10], start=1):
                if rel > 0:
                    rr = 1.0 / rank_pos
                    break
            mrr10_vals.append(rr)

            ideal_rels = sorted((rel_map[cid] for cid in pos_ids), reverse=True)
            idcg = _dcg_at_k(ideal_rels, 10)
            ndcg10_vals.append(_dcg_at_k(ranked_rels, 10) / idcg if idcg > 0 else 0.0)

            r1_vals.append(sum(1 for cid in ranked_fids[:1] if cid in pos_ids) / len(pos_ids))
            r5_vals.append(sum(1 for cid in ranked_fids[:5] if cid in pos_ids) / len(pos_ids))
            r10_vals.append(sum(1 for cid in ranked_fids[:10] if cid in pos_ids) / len(pos_ids))

        def _mean(vals: list[float]) -> float:
            return round(sum(vals) / len(vals), 4) if vals else 0.0

        return {
            "evaluated_queries": evaluated,
            "mrr_at_10": _mean(mrr10_vals),
            "ndcg_at_10": _mean(ndcg10_vals),
            "recall_at_1": _mean(r1_vals),
            "recall_at_5": _mean(r5_vals),
            "recall_at_10": _mean(r10_vals),
        }

    return {
        "overall": _compute_metrics_for_subset(test_queries),
        "within_language": _compute_metrics_for_subset(test_queries, lambda qf, cf: qf.language == cf.language),
        "cross_language": _compute_metrics_for_subset(test_queries, lambda qf, cf: qf.language != cf.language),
        "by_query_language": {
            lang: _compute_metrics_for_subset([q for q in test_queries if by_id[q.function_id].language == lang])
            for lang in ("python", "java", "cpp")
        },
        "by_source_dataset": {
            src: _compute_metrics_for_subset(
                [q for q in test_queries if by_id[q.function_id].metadata.get("source_dataset") == src]
            )
            for src in ("expanded_v2", "humaneval_x", "xlcost_program_level")
        },
    }


def evaluate_frozen_baseline_on_test_split(
    functions: Sequence[FunctionRecord],
    queries: Sequence[QueryRecord],
    qrels: Sequence[QrelRecord],
    *,
    adapter: EmbeddingAdapter,
    cache_dir: Path,
    dataset_id: str,
) -> dict[str, Any]:
    """Read-only zero-shot evaluation of frozen CodeT5+ on locked test split (original + name-masked)."""
    test_fns = sorted((fn for fn in functions if fn.split == "test"), key=lambda fn: fn.function_id)
    test_queries = sorted((q for q in queries if q.split == "test"), key=lambda q: q.query_id)

    fids, orig_vectors, orig_meta = _encode_split_length_bucketed_cached(
        functions,
        split="test",
        adapter=adapter,
        cache_dir=cache_dir,
        dataset_id=dataset_id,
        allow_test_readonly=True,
    )
    orig_eval = _evaluate_vectors_on_test(
        test_fns, test_queries, qrels, fids, orig_vectors, adapter.info.dimension
    )

    # Also evaluate function-name-masked test corpus to measure identifier-cheating vs logic understanding
    masked_sources = [mask_function_name_in_source(fn.source_code, fn.name) for fn in test_fns]
    masked_digest = hashlib.sha256(
        "\n".join(
            f"{fn.function_id}:{hashlib.sha256(ms.encode('utf-8')).hexdigest()}"
            for fn, ms in zip(test_fns, masked_sources)
        ).encode("utf-8")
    ).hexdigest()
    masked_key = EmbeddingCacheKey.create(
        dataset_id=f"{dataset_id}:test_readonly_eval_masked",
        corpus_sha256=masked_digest,
        function_ids=fids,
        model_info=adapter.info,
    )
    masked_cache_dir = cache_dir / "test_readonly_eval_masked"
    cached_masked = load_embedding_cache(
        masked_cache_dir,
        expected_key=masked_key,
        expected_function_ids=fids,
        expected_dimension=adapter.info.dimension,
    )
    if cached_masked is not None:
        masked_vectors, _ = cached_masked
        masked_cache_hit = True
    else:
        order = sorted(range(len(masked_sources)), key=lambda i: (len(masked_sources[i]), i))
        sorted_ms = [masked_sources[i] for i in order]
        chunks: list[np.ndarray] = []
        for start in range(0, len(sorted_ms), 256):
            chunks.append(adapter.encode_batch(sorted_ms[start : start + 256]))
            done = min(start + 256, len(sorted_ms))
            print(f"[exp06c:test_masked] encoded {done}/{len(sorted_ms)} functions", flush=True)
        sorted_vecs = np.concatenate(chunks, axis=0)
        masked_vectors = np.empty_like(sorted_vecs)
        for pos_idx, orig_idx in enumerate(order):
            masked_vectors[orig_idx] = sorted_vecs[pos_idx]
        save_embedding_cache(
            masked_cache_dir,
            key=masked_key,
            function_ids=fids,
            vectors=masked_vectors,
            model_info=adapter.info,
            extra={"split": "test", "function_name_masked": True, "readonly_eval_only": True},
        )
        masked_cache_hit = False

    masked_eval = _evaluate_vectors_on_test(
        test_fns, test_queries, qrels, fids, masked_vectors, adapter.info.dimension
    )
    return {
        "model_id": adapter.info.model_id,
        "model_revision": adapter.info.revision,
        "split": "test",
        "test_function_count": len(test_fns),
        "test_query_count": len(test_queries),
        "cache_hit": bool(orig_meta["cache_hit"]),
        "masked_cache_hit": masked_cache_hit,
        **orig_eval,
        "function_name_masked": masked_eval,
    }


def run_experiment_06c(
    *,
    dataset_dir: Path = DEFAULT_V3_OUTPUT,
    results_dir: Path = DEFAULT_RESULTS_DIR,
    v2_dir: Path = DEFAULT_V2_OUTPUT,
    cache_root: Path = DEFAULT_CACHE_ROOT,
    embed_cache_dir: Path = DEFAULT_EMBED_CACHE_DIR,
    exp06b_results_dir: Path = DEFAULT_EXP06B_RESULTS,
    model_dir: Path = DEFAULT_MODEL_DIR,
    seed: int = 1506,
    config: QualityFilterConfig | None = None,
    max_triplets_per_family: int = 12,
    adapter_override: EmbeddingAdapter | None = None,
) -> dict[str, Any]:
    """Run full Experiment 06C pipeline end-to-end and emit all auditable artifacts."""
    total_start = time.perf_counter()
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)

    # Stage 1: Build and validate Dataset v3 (leaves v1 & v2 strictly untouched)
    t_build = time.perf_counter()
    build_out = build_dataset_v3(
        output_dir=dataset_dir,
        v2_dir=v2_dir,
        cache_root=cache_root,
        seed=seed,
        config=config,
    )
    build_seconds = round(time.perf_counter() - t_build, 2)

    functions, queries, qrels = load_validated_dataset(dataset_dir)
    dataset_manifest = build_out["dataset_manifest"]
    dup_info = build_out["duplicate_info"]
    quality_report = build_out["quality_report"]

    # Stage 2: Load frozen CodeT5+ 110M adapter (inference-only, never fine-tuned here)
    if adapter_override is not None:
        adapter = adapter_override
        model_info_payload = {
            "model_id": adapter.info.model_id,
            "revision": adapter.info.revision,
            "dimension": adapter.info.dimension,
            "override": True,
        }
    else:
        adapter, smoke_info = load_frozen_codet5p_adapter(model_dir=model_dir)
        model_info_payload = {
            "model_id": adapter.info.model_id,
            "revision": adapter.info.revision,
            "dimension": adapter.info.dimension,
            "smoke_test": smoke_info,
            "override": False,
        }

    # Stage 3: Split-isolated hard-negative mining (train & dev ONLY; test never touched)
    v2_formal_pos, v2_behav_negs = _load_v2_verified_evidence(exp06b_results_dir)
    t_mine = time.perf_counter()
    train_mining = mine_v3_hard_negatives_for_split(
        functions,
        split="train",
        adapter=adapter,
        cache_dir=embed_cache_dir,
        dataset_id=DATASET_V3_ID,
        v2_behavioral_negs=v2_behav_negs,
    )
    dev_mining = mine_v3_hard_negatives_for_split(
        functions,
        split="dev",
        adapter=adapter,
        cache_dir=embed_cache_dir,
        dataset_id=DATASET_V3_ID,
        v2_behavioral_negs=v2_behav_negs,
    )
    mining_seconds = round(time.perf_counter() - t_mine, 2)

    # Stage 4: Export zero-inflation multi-language contrastive triplets (train & dev ONLY)
    train_export = export_v3_contrastive_triplets(
        functions,
        split="train",
        mined_by_anchor=train_mining["mined_by_anchor"],
        v2_formal_positives=v2_formal_pos,
        max_triplets_per_family=max_triplets_per_family,
    )
    dev_export = export_v3_contrastive_triplets(
        functions,
        split="dev",
        mined_by_anchor=dev_mining["mined_by_anchor"],
        v2_formal_positives=v2_formal_pos,
        max_triplets_per_family=max_triplets_per_family,
    )

    # Stage 5: Post-export 7-way leakage audit INCLUDING exported triplets
    final_leakage = audit_v3_split_leakage(
        functions,
        queries,
        near_clone_cluster_of=dup_info["near_clone_cluster_of"],
        train_triplets=train_export["triplets"],
        dev_triplets=dev_export["triplets"],
    )
    if not final_leakage["zero_leakage"]:
        raise RuntimeError(f"Post-export split leakage detected: {final_leakage['counts']}")

    # Persist mining & triplet exports BEFORE touching test split for baseline eval
    write_jsonl(results_dir / "contrastive_train.jsonl", train_export["triplets"])
    write_jsonl(results_dir / "contrastive_dev.jsonl", dev_export["triplets"])
    write_jsonl(
        results_dir / "excluded_pairs.jsonl",
        train_export["excluded_pairs"] + dev_export["excluded_pairs"],
    )
    write_jsonl(results_dir / "duplicate_clusters.jsonl", dup_info["clusters"])
    _write_json(results_dir / "dataset_manifest.json", dataset_manifest)
    _write_json(results_dir / "quality_filter_report.json", quality_report)
    _write_json(results_dir / "leakage_report.json", final_leakage)

    # Stage 6: Read-only baseline zero-shot evaluation on locked test split
    t_eval = time.perf_counter()
    baseline_test_eval = evaluate_frozen_baseline_on_test_split(
        functions,
        queries,
        qrels,
        adapter=adapter,
        cache_dir=embed_cache_dir,
        dataset_id=DATASET_V3_ID,
    )
    eval_seconds = round(time.perf_counter() - t_eval, 2)
    _write_json(results_dir / "baseline_test_evaluation.json", baseline_test_eval)

    # Stage 7: Colab-ready training manifest & experiment metrics
    fine_tuning_ready = (
        final_leakage["zero_leakage"]
        and train_export["summary"]["triplet_count"] >= 500
        and dev_export["summary"]["triplet_count"] >= 100
        and len(dataset_manifest["language_counts"]) == 3
    )
    colab_manifest = {
        "experiment_id": "experiment_06c_multilang_dataset_v3",
        "next_experiment_id": "experiment_07_codet5p_lora_multilang",
        "base_model_id": "Salesforce/codet5p-110m-embedding",
        "base_model_revision": adapter.info.revision,
        "dataset_revision": DATASET_V3_REVISION,
        "train_triplets_path": "results/experiment_06c_multilang_dataset_v3/contrastive_train.jsonl",
        "dev_triplets_path": "results/experiment_06c_multilang_dataset_v3/contrastive_dev.jsonl",
        "train_triplets_sha256": sha256_file(results_dir / "contrastive_train.jsonl"),
        "dev_triplets_sha256": sha256_file(results_dir / "contrastive_dev.jsonl"),
        "train_triplet_count": train_export["summary"]["triplet_count"],
        "dev_triplet_count": dev_export["summary"]["triplet_count"],
        "test_split_locked": True,
        "fine_tuning_ready": fine_tuning_ready,
        "recommended_colab_config": {
            "gpu": "T4 (15GB VRAM)",
            "method": "LoRA (r=16, lora_alpha=32, lora_dropout=0.05)",
            "loss": "MultipleNegativesRankingLoss / InfoNCE with explicit hard negatives",
            "max_length": 384,
            "batch_size": 16,
            "grad_accum": 2,
            "epochs": 4,
            "learning_rate": 2e-4,
            "fp16": True,
            "seed": seed,
        },
    }
    _write_json(results_dir / "colab_training_manifest.json", colab_manifest)

    metrics = {
        "experiment_id": "experiment_06c_multilang_dataset_v3",
        "dataset_revision": DATASET_V3_REVISION,
        "seed": seed,
        "fine_tuning_ready": fine_tuning_ready,
        "dataset": {
            "total_functions": dataset_manifest["counts"]["functions"],
            "total_families": dataset_manifest["counts"]["families"],
            "multilingual_families": dataset_manifest["counts"]["multilingual_families"],
            "total_queries": dataset_manifest["counts"]["queries"],
            "total_qrels": dataset_manifest["counts"]["qrels"],
            "quarantined_functions": dataset_manifest["counts"]["quarantined_functions"],
            "language_counts": dataset_manifest["language_counts"],
            "source_counts": dataset_manifest["source_counts"],
            "license_counts": dataset_manifest["license_counts"],
            "license_tier_counts": dataset_manifest["license_tier_counts"],
            "execution_eligibility_counts": dataset_manifest["execution_eligibility_counts"],
            "split_function_counts": dataset_manifest["split_function_counts"],
            "split_family_counts": dataset_manifest["split_family_counts"],
            "language_by_split": dataset_manifest["language_by_split"],
            "source_by_split": dataset_manifest["source_by_split"],
        },
        "integrity": {
            "duplicate_and_near_clone_counts": dup_info["counts"],
            "leakage_counts": final_leakage["counts"],
            "total_leakage_count": final_leakage["total_leakage_count"],
            "zero_leakage": final_leakage["zero_leakage"],
        },
        "hard_negative_mining": {
            "train": {
                "anchor_count": train_mining["anchor_count"],
                "same_lang_mined_count": train_mining["same_lang_mined_count"],
                "cross_lang_mined_count": train_mining["cross_lang_mined_count"],
                "behavioral_verified_merged_count": train_mining["behavioral_verified_merged_count"],
                "cache_hit": train_mining["encode_meta"]["cache_hit"],
            },
            "dev": {
                "anchor_count": dev_mining["anchor_count"],
                "same_lang_mined_count": dev_mining["same_lang_mined_count"],
                "cross_lang_mined_count": dev_mining["cross_lang_mined_count"],
                "behavioral_verified_merged_count": dev_mining["behavioral_verified_merged_count"],
                "cache_hit": dev_mining["encode_meta"]["cache_hit"],
            },
            "test_split_touched_during_mining": False,
        },
        "contrastive_export": {
            "train": train_export["summary"],
            "dev": dev_export["summary"],
        },
        "baseline_test_evaluation_frozen_codet5p": {
            "overall": baseline_test_eval["overall"],
            "within_language": baseline_test_eval["within_language"],
            "cross_language": baseline_test_eval["cross_language"],
            "by_query_language": baseline_test_eval["by_query_language"],
            "by_source_dataset": baseline_test_eval["by_source_dataset"],
            "function_name_masked": baseline_test_eval["function_name_masked"],
        },
    }
    _write_json(results_dir / "metrics.json", metrics)

    total_seconds = round(time.perf_counter() - total_start, 2)
    pipeline_run = {
        "status": "completed",
        "total_duration_seconds": total_seconds,
        "stage_durations_seconds": {
            "build_dataset_v3": build_seconds,
            "hard_negative_mining_train_dev": mining_seconds,
            "baseline_test_evaluation": eval_seconds,
        },
        "model": model_info_payload,
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "packages": {
                pkg: _pkg_version(pkg)
                for pkg in (
                    "torch",
                    "transformers",
                    "numpy",
                    "tree-sitter",
                    "tree-sitter-python",
                    "tree-sitter-java",
                    "tree-sitter-cpp",
                    "huggingface-hub",
                )
            },
        },
    }
    _write_json(results_dir / "pipeline_run.json", pipeline_run)

    artifact_names = (
        "dataset_manifest.json",
        "quality_filter_report.json",
        "duplicate_clusters.jsonl",
        "leakage_report.json",
        "contrastive_train.jsonl",
        "contrastive_dev.jsonl",
        "excluded_pairs.jsonl",
        "baseline_test_evaluation.json",
        "colab_training_manifest.json",
        "metrics.json",
        "pipeline_run.json",
    )
    experiment_manifest = {
        "experiment_id": "experiment_06c_multilang_dataset_v3",
        "dataset_id": DATASET_V3_ID,
        "dataset_revision": DATASET_V3_REVISION,
        "seed": seed,
        "fine_tuning_ready": fine_tuning_ready,
        "artifact_sha256": {name: sha256_file(results_dir / name) for name in artifact_names},
    }
    _write_json(results_dir / "experiment_manifest.json", experiment_manifest)
    return {
        "results_dir": str(results_dir.as_posix()),
        "metrics": metrics,
        "pipeline_run": pipeline_run,
        "experiment_manifest": experiment_manifest,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Experiment 06C Multi-Language Dataset v3 pipeline.")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_V3_OUTPUT)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--seed", type=int, default=1506)
    parser.add_argument("--max-xlcost-families", type=int, default=600)
    parser.add_argument("--max-triplets-per-family", type=int, default=12)
    args = parser.parse_args(argv)

    cfg = QualityFilterConfig(max_xlcost_families=args.max_xlcost_families)
    out = run_experiment_06c(
        dataset_dir=args.dataset_dir,
        results_dir=args.results_dir,
        seed=args.seed,
        config=cfg,
        max_triplets_per_family=args.max_triplets_per_family,
    )
    print(json.dumps(out["metrics"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
