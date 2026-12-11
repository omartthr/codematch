"""Fail-closed contrastive triplets and split leakage audit."""

from __future__ import annotations

import ast
import hashlib
from collections import defaultdict
from typing import Any, Mapping, Sequence

from .dataset import FunctionRecord, source_sha256


def normalized_source_hash(source: str) -> str:
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            node.name = "function"
    normalized = ast.dump(tree, annotate_fields=True, include_attributes=False)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def leakage_audit(functions: Sequence[FunctionRecord]) -> dict[str, Any]:
    groups: dict[str, dict[str, set[tuple[str, str]]]] = {
        name: defaultdict(set) for name in ("family", "duplicate_group", "content_hash", "normalized_source_hash")
    }
    for record in functions:
        keys = {
            "family": record.family_id,
            "duplicate_group": record.duplicate_group_id,
            "content_hash": record.content_sha256,
            "normalized_source_hash": normalized_source_hash(record.source_code),
        }
        for name, key in keys.items():
            if key:
                groups[name][key].add((record.split, record.function_id))
    violations = [
        {"kind": name, "key": key, "splits": sorted({split for split, _ in members}),
         "function_ids": sorted(function_id for _, function_id in members)}
        for name, entries in groups.items()
        for key, members in entries.items()
        if len({split for split, _ in members}) > 1
    ]
    return {"violation_count": len(violations), "violations": sorted(violations, key=lambda row: (row["kind"], row["key"]))}


def export_triplets(
    functions: Sequence[FunctionRecord],
    audits: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    by_id = {item.function_id: item for item in functions}
    leakage = leakage_audit(functions)
    positives: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    negatives: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for audit in audits:
        anchor, candidate = audit["query_function_id"], audit["candidate_function_id"]
        if anchor not in by_id or candidate not in by_id:
            continue
        a, b = by_id[anchor], by_id[candidate]
        if a.split != b.split or a.family_id != b.family_id:
            continue
        if audit.get("suspected_labeling_issue"):
            continue
        if not all(_verified_source(item) for item in (a, b)):
            continue
        if audit["training_eligibility"] == "positive_verified_for_training" and audit.get("evidence_id"):
            positives[anchor].append(audit)
        elif audit["training_eligibility"] == "negative_counterexample_verified" and audit.get("counterexamples"):
            negatives[anchor].append(audit)
    train: list[dict[str, Any]] = []
    dev: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    if leakage["violation_count"]:
        return train, dev, leakage
    for anchor in sorted(positives):
        for positive in positives[anchor]:
            for negative in negatives.get(anchor, []):
                pos_id = positive["candidate_function_id"]
                neg_id = negative["candidate_function_id"]
                if len({anchor, pos_id, neg_id}) != 3:
                    continue
                if not _verified_source(by_id[neg_id]):
                    continue
                key = (anchor, pos_id, neg_id)
                if key in seen:
                    continue
                seen.add(key)
                row = {
                    "anchor_function_id": anchor,
                    "positive_function_id": pos_id,
                    "hard_negative_function_id": neg_id,
                    "positive_evidence_id": positive.get("evidence_id"),
                    "negative_evidence_id": negative["counterexamples"][0]["evidence_id"],
                    "split": by_id[anchor].split,
                    "dataset_revision": "behavioral_v1_5",
                    "family_id": by_id[anchor].family_id,
                    "selection_reason": "independent_positive_review_and_shared_domain_worker_counterexample",
                    "source_hashes": {item.function_id: item.content_sha256 for item in (by_id[anchor], by_id[pos_id], by_id[neg_id])},
                }
                if row["split"] == "train":
                    train.append(row)
                elif row["split"] == "dev":
                    dev.append(row)
    return train, dev, leakage


def _verified_source(item: FunctionRecord) -> bool:
    return (
        item.source.kind == "experiment"
        and item.source.dataset == "codematch_experiment_02_expanded_v1"
        and item.source.path.replace("\\", "/") == "datasets/experiment_02/expanded_v1/functions.py"
        and item.source.revision == "expanded_v1"
        and item.source.license_spdx == "LicenseRef-CodeMatch-Research-Fixture"
        and source_sha256(item.source_code) == item.content_sha256
    )
