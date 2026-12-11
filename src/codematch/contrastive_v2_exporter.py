"""Evidence-gated Contrastive Dataset v2 exporter and fine-tuning readiness gate."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Mapping, Sequence

from .dataset import FunctionRecord, QueryRecord, source_sha256
from .dataset_v2_integrity import audit_v2_leakage
from .dataset_v2_schema import ALLOWED_LICENSES, DATASET_V2_REVISION


MIN_TRAIN_TRIPLETS_FOR_FINETUNING = 100
MIN_UNIQUE_TRAINING_FAMILIES = 50


def _verified_v2_function(fn: FunctionRecord) -> bool:
    meta = fn.metadata
    return (
        fn.source.license_spdx in ALLOWED_LICENSES
        and source_sha256(fn.source_code) == fn.content_sha256
        and meta.get("review_status") != "quarantined"
        and meta.get("execution_eligibility") == "eligible_verified_local_fixture"
    )


def export_v2_contrastive_triplets(
    functions: Sequence[FunctionRecord],
    queries: Sequence[QueryRecord],
    verified_positives: Sequence[Mapping[str, Any]],
    verified_negatives: Sequence[Mapping[str, Any]],
    *,
    near_clone_cluster_of: Mapping[str, str] | None = None,
    mined_train_function_ids: Sequence[str] = (),
    max_negatives_per_positive: int = 3,
) -> dict[str, Any]:
    """Export fail-closed train/dev triplets with zero split leakage and no symmetric inflation."""
    by_id = {fn.function_id: fn for fn in functions}

    # Initial pre-export split leakage gate
    pre_leakage = audit_v2_leakage(
        functions,
        queries,
        near_clone_cluster_of=near_clone_cluster_of,
        mined_train_function_ids=mined_train_function_ids,
    )
    excluded: list[dict[str, Any]] = []
    if pre_leakage["violation_count"] > 0:
        return {
            "train_triplets": [],
            "dev_triplets": [],
            "excluded_pairs": [
                {"reason": "global_split_leakage_fail_closed", "violation_count": pre_leakage["violation_count"]}
            ],
            "leakage_report": pre_leakage,
            "fine_tuning_ready": False,
            "readiness_blocking_reasons": ["split_leakage_nonzero"],
        }

    # Group verified positives by anchor (only train/dev; never test)
    pos_by_anchor: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in verified_positives:
        q_id = str(row["query_function_id"])
        c_id = str(row["candidate_function_id"])
        ev_id = row.get("evidence_id")
        ev_type = row.get("positive_evidence_type")
        if q_id not in by_id or c_id not in by_id:
            excluded.append({"pair": [q_id, c_id], "reason": "missing_function_id"})
            continue
        q_fn, c_fn = by_id[q_id], by_id[c_id]
        if q_fn.split == "test" or c_fn.split == "test":
            excluded.append({"pair": [q_id, c_id], "reason": "test_split_excluded_from_training"})
            continue
        if q_fn.split != c_fn.split:
            excluded.append({"pair": [q_id, c_id], "reason": "cross_split_positive_rejected"})
            continue
        if q_fn.family_id != c_fn.family_id:
            excluded.append({"pair": [q_id, c_id], "reason": "cross_family_positive_rejected"})
            continue
        if not (_verified_v2_function(q_fn) and _verified_v2_function(c_fn)):
            excluded.append({"pair": [q_id, c_id], "reason": "unverified_or_quarantined_source"})
            continue
        if not ev_id or ev_type not in {"independent_human_review", "formal_exhaustive_domain_proof"}:
            excluded.append({"pair": [q_id, c_id], "reason": "missing_verified_positive_evidence"})
            continue
        pos_by_anchor[q_id].append(row)

    # Group verified negatives by anchor (only train/dev; never test)
    neg_by_anchor: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in verified_negatives:
        q_id = str(row["query_function_id"])
        c_id = str(row["candidate_function_id"])
        ev_id = row.get("evidence_id")
        if q_id not in by_id or c_id not in by_id:
            continue
        q_fn, c_fn = by_id[q_id], by_id[c_id]
        if q_fn.split == "test" or c_fn.split == "test":
            excluded.append({"pair": [q_id, c_id], "reason": "test_split_excluded_from_training"})
            continue
        if q_fn.split != c_fn.split:
            excluded.append({"pair": [q_id, c_id], "reason": "cross_split_negative_rejected"})
            continue
        if not (_verified_v2_function(q_fn) and _verified_v2_function(c_fn)):
            excluded.append({"pair": [q_id, c_id], "reason": "unverified_or_quarantined_negative"})
            continue
        if not ev_id:
            excluded.append({"pair": [q_id, c_id], "reason": "missing_counterexample_evidence"})
            continue
        neg_by_anchor[q_id].append(row)

    # Deduplicate negatives per anchor, prioritizing CodeT5+-mined hard negatives by cosine similarity
    def _cos_score(row: Mapping[str, Any], default: float = -1.0) -> float:
        val = row.get("codet5p_cosine_similarity")
        return default if val is None else float(val)

    for anchor_id in list(neg_by_anchor.keys()):
        deduped: dict[str, Mapping[str, Any]] = {}
        for row in neg_by_anchor[anchor_id]:
            cid = str(row["candidate_function_id"])
            prev = deduped.get(cid)
            if prev is None or _cos_score(row, -1.0) > _cos_score(prev, -1.0):
                deduped[cid] = row
        ordered = sorted(
            deduped.values(),
            key=lambda r: (
                0 if r.get("negative_source") == "codet5p_frozen_hard_negative_mining" else 1,
                -_cos_score(r, 0.0),
                str(r["candidate_function_id"]),
            ),
        )
        neg_by_anchor[anchor_id] = ordered

    train_triplets: list[dict[str, Any]] = []
    dev_triplets: list[dict[str, Any]] = []
    # Anti-inflation canonical key: unordered positive pair + negative prevents (A,P,N) and (P,A,N) duplication
    seen_canonical: set[tuple[frozenset[str], str]] = set()

    for anchor_id in sorted(pos_by_anchor.keys()):
        anchor_fn = by_id[anchor_id]
        negatives = neg_by_anchor.get(anchor_id, [])
        if not negatives:
            for pos in pos_by_anchor[anchor_id]:
                excluded.append(
                    {
                        "pair": [anchor_id, pos["candidate_function_id"]],
                        "reason": "no_verified_hard_negative_for_anchor",
                    }
                )
            continue
        for pos in sorted(pos_by_anchor[anchor_id], key=lambda r: str(r["candidate_function_id"])):
            pos_id = str(pos["candidate_function_id"])
            used_neg = 0
            for neg in negatives:
                neg_id = str(neg["candidate_function_id"])
                if len({anchor_id, pos_id, neg_id}) != 3:
                    continue
                canonical = (frozenset((anchor_id, pos_id)), neg_id)
                if canonical in seen_canonical:
                    continue
                seen_canonical.add(canonical)
                triplet = {
                    "anchor_function_id": anchor_id,
                    "positive_function_id": pos_id,
                    "hard_negative_function_id": neg_id,
                    "positive_evidence_id": str(pos["evidence_id"]),
                    "negative_evidence_id": str(neg["evidence_id"]),
                    "positive_evidence_type": str(pos["positive_evidence_type"]),
                    "independently_reviewed_contract": bool(pos.get("independently_reviewed_contract", False)),
                    "negative_source": str(neg.get("negative_source", "behavioral_within_family")),
                    "codet5p_cosine_similarity": neg.get("codet5p_cosine_similarity"),
                    "split": anchor_fn.split,
                    "family_id": anchor_fn.family_id,
                    "dataset_revision": DATASET_V2_REVISION,
                    "source_hashes": {
                        anchor_id: anchor_fn.content_sha256,
                        pos_id: by_id[pos_id].content_sha256,
                        neg_id: by_id[neg_id].content_sha256,
                    },
                }
                if anchor_fn.split == "train":
                    train_triplets.append(triplet)
                elif anchor_fn.split == "dev":
                    dev_triplets.append(triplet)
                used_neg += 1
                if used_neg >= max_negatives_per_positive:
                    break

    # Final post-export 7-check leakage audit including triplets & evaluation queries
    post_leakage = audit_v2_leakage(
        functions,
        queries,
        near_clone_cluster_of=near_clone_cluster_of,
        train_triplets=train_triplets,
        dev_triplets=dev_triplets,
        mined_train_function_ids=mined_train_function_ids,
    )
    if post_leakage["violation_count"] > 0:
        return {
            "train_triplets": [],
            "dev_triplets": [],
            "excluded_pairs": excluded + [{"reason": "post_export_leakage_fail_closed"}],
            "leakage_report": post_leakage,
            "fine_tuning_ready": False,
            "readiness_blocking_reasons": ["post_export_leakage_nonzero"],
        }

    # Honest fine-tuning readiness assessment
    human_pos_train = sum(
        1 for row in train_triplets if row["positive_evidence_type"] == "independent_human_review"
    )
    unique_train_families = len({row["family_id"] for row in train_triplets})
    blocking_reasons: list[str] = []
    if len(train_triplets) < MIN_TRAIN_TRIPLETS_FOR_FINETUNING:
        blocking_reasons.append(
            f"insufficient_train_triplets:{len(train_triplets)}_below_{MIN_TRAIN_TRIPLETS_FOR_FINETUNING}"
        )
    if unique_train_families < MIN_UNIQUE_TRAINING_FAMILIES:
        blocking_reasons.append(
            f"insufficient_unique_training_families:{unique_train_families}_below_{MIN_UNIQUE_TRAINING_FAMILIES}"
        )
    if human_pos_train == 0:
        blocking_reasons.append(
            "no_independent_human_reviewed_unbounded_domain_positives:only_narrow_finite_domain_formal_proofs_available"
        )

    fine_tuning_ready = len(blocking_reasons) == 0

    return {
        "train_triplets": train_triplets,
        "dev_triplets": dev_triplets,
        "excluded_pairs": excluded,
        "leakage_report": post_leakage,
        "fine_tuning_ready": fine_tuning_ready,
        "readiness_blocking_reasons": blocking_reasons,
    }
