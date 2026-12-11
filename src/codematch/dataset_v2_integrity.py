"""Duplicate detection, near-clone clustering, connected-component splitting, and 7-way leakage audit."""

from __future__ import annotations

import hashlib
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Mapping, Sequence

from .contrastive_dataset_exporter import normalized_source_hash
from .dataset import FunctionRecord, QueryRecord, load_validated_dataset, source_sha256
from .expanded_benchmark import DEFAULT_OUTPUT as EXPANDED_V1_DIR
from .normalizer import ASTNode, normalized_ast
from .parser import parse_python
from .similarity import structural_similarity


NEAR_CLONE_THRESHOLD = 0.90


def _serialize_ast_node(node: ASTNode) -> str:
    if not node.children:
        return node.label
    inner = ",".join(_serialize_ast_node(child) for child in node.children)
    return f"{node.label}({inner})"


def _ast_label_multiset(node: ASTNode) -> Counter[str]:
    counts: Counter[str] = Counter()

    def walk(cur: ASTNode) -> None:
        counts[cur.label] += 1
        for child in cur.children:
            walk(child)

    walk(node)
    return counts


def _multiset_dice(left: Counter[str], right: Counter[str]) -> float:
    total = sum(left.values()) + sum(right.values())
    if total == 0:
        return 1.0
    overlap = sum((left & right).values())
    return (2.0 * overlap) / total


def alpha_normalized_ast_hash(source: str) -> str:
    """Compute SHA-256 of Tree-sitter locally name-normalized AST (alpha-renaming invariant)."""
    parsed = parse_python(source)
    if not parsed.functions:
        raise ValueError("source does not contain a parseable Python function")
    tree = normalized_ast(parsed.functions[0], source.encode("utf-8"))
    serialized = _serialize_ast_node(tree)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def analyze_source_pair(source_a: str, source_b: str) -> dict[str, Any]:
    """Classify structural relationship between two function snippets."""
    exact = source_a == source_b
    norm_a = normalized_source_hash(source_a)
    norm_b = normalized_source_hash(source_b)
    alpha_a = alpha_normalized_ast_hash(source_a)
    alpha_b = alpha_normalized_ast_hash(source_b)
    ast_a = normalized_ast(parse_python(source_a).functions[0], source_a.encode("utf-8"))
    ast_b = normalized_ast(parse_python(source_b).functions[0], source_b.encode("utf-8"))
    sim = structural_similarity(ast_a, ast_b)

    if exact:
        classification = "exact_duplicate"
    elif norm_a == norm_b and alpha_a == alpha_b:
        classification = "shared_implementation_function_name_only_duplicate"
    elif alpha_a == alpha_b:
        classification = "alpha_renamed_duplicate"
    elif norm_a == norm_b and alpha_a != alpha_b:
        classification = "false_positive_hash_normalization_collision"
    elif sim >= NEAR_CLONE_THRESHOLD:
        classification = "near_clone"
    else:
        classification = "distinct"

    return {
        "classification": classification,
        "exact_source_equal": exact,
        "normalized_source_hash_equal": norm_a == norm_b,
        "alpha_normalized_ast_equal": alpha_a == alpha_b,
        "tree_sitter_structural_similarity": round(sim, 6),
        "normalized_source_hash_a": norm_a,
        "normalized_source_hash_b": norm_b,
        "alpha_normalized_ast_hash_a": alpha_a,
        "alpha_normalized_ast_hash_b": alpha_b,
    }


def audit_expanded_v1_collisions(v1_dir: Path = EXPANDED_V1_DIR) -> dict[str, Any]:
    """Audit the 4 Experiment 06A collisions plus any hidden alpha-renamed duplicates in expanded_v1."""
    functions, _, _ = load_validated_dataset(v1_dir)
    by_name = {item.name: item for item in functions}

    reported_pairs = (
        ("any_occurrence", "contains_target"),
        ("reverse_text", "reversed_text_value"),
        ("min_instead_of_max", "min_values_builtin"),
        ("max_instead_of_min", "max_values_builtin"),
    )
    reported_findings: list[dict[str, Any]] = []
    for name_a, name_b in reported_pairs:
        rec_a, rec_b = by_name[name_a], by_name[name_b]
        analysis = analyze_source_pair(rec_a.source_code, rec_b.source_code)
        reported_findings.append(
            {
                "pair": [name_a, name_b],
                "function_ids": [rec_a.function_id, rec_b.function_id],
                "legacy_families": [rec_a.family_id, rec_b.family_id],
                "legacy_splits": [rec_a.split, rec_b.split],
                "legacy_roles": [rec_a.metadata.get("role"), rec_b.metadata.get("role")],
                **analysis,
                "v2_resolution": (
                    "Linked into a single connected component in expanded_v2 split assignment; "
                    "redundant alias recorded in duplicate_clusters.jsonl and quarantine.jsonl; "
                    "expanded_v1 left unmodified."
                ),
            }
        )

    alpha_groups: dict[str, list[FunctionRecord]] = defaultdict(list)
    for rec in functions:
        alpha_groups[alpha_normalized_ast_hash(rec.source_code)].append(rec)

    reported_name_sets = {frozenset(pair) for pair in reported_pairs}
    additional_alpha_collisions: list[dict[str, Any]] = []
    for digest, members in sorted(alpha_groups.items()):
        if len(members) > 1:
            names = frozenset(m.name for m in members)
            if names not in reported_name_sets:
                rec_a, rec_b = members[0], members[1]
                analysis = analyze_source_pair(rec_a.source_code, rec_b.source_code)
                additional_alpha_collisions.append(
                    {
                        "pair": [rec_a.name, rec_b.name],
                        "function_ids": [rec_a.function_id, rec_b.function_id],
                        "legacy_families": [rec_a.family_id, rec_b.family_id],
                        "legacy_splits": [rec_a.split, rec_b.split],
                        "legacy_roles": [rec_a.metadata.get("role"), rec_b.metadata.get("role")],
                        "alpha_hash": digest,
                        **analysis,
                        "v2_resolution": (
                            "Discovered by Tree-sitter alpha-normalized AST audit (missed by function-name-only hash); "
                            "linked into same connected component in expanded_v2 and alias quarantined."
                        ),
                    }
                )

    return {
        "v1_function_count": len(functions),
        "reported_06a_collision_count": len(reported_findings),
        "reported_06a_collisions": reported_findings,
        "additional_alpha_collision_count": len(additional_alpha_collisions),
        "additional_alpha_collisions": additional_alpha_collisions,
    }


class _UnionFind:
    def __init__(self, items: Sequence[str]) -> None:
        self.parent = {item: item for item in items}

    def find(self, item: str) -> str:
        root = item
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[item] != root:
            nxt = self.parent[item]
            self.parent[item] = root
            item = nxt
        return root

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def detect_duplicate_and_near_clone_clusters(
    records: Sequence[Mapping[str, Any]],
    *,
    near_clone_threshold: float = NEAR_CLONE_THRESHOLD,
) -> dict[str, Any]:
    """Detect exact duplicates, normalized/alpha duplicates, and cross-family near clones.

    Each input item must contain: ``function_id``, ``name``, ``family_id``,
    ``source_code``, ``content_sha256``, ``normalized_source_sha256``,
    ``alpha_normalized_ast_sha256``.
    """
    exact_groups: dict[str, list[str]] = defaultdict(list)
    norm_groups: dict[str, list[str]] = defaultdict(list)
    alpha_groups: dict[str, list[str]] = defaultdict(list)
    asts: dict[str, ASTNode] = {}
    multisets: dict[str, Counter[str]] = {}
    sizes: dict[str, int] = {}
    by_id: dict[str, Mapping[str, Any]] = {}

    for rec in records:
        fid = str(rec["function_id"])
        by_id[fid] = rec
        exact_groups[str(rec["content_sha256"])].append(fid)
        norm_groups[str(rec["normalized_source_sha256"])].append(fid)
        alpha_groups[str(rec["alpha_normalized_ast_sha256"])].append(fid)
        src = str(rec["source_code"])
        tree = normalized_ast(parse_python(src).functions[0], src.encode("utf-8"))
        asts[fid] = tree
        ms = _ast_label_multiset(tree)
        multisets[fid] = ms
        sizes[fid] = sum(ms.values())

    clusters: list[dict[str, Any]] = []
    for kind, mapping in (
        ("exact_duplicate", exact_groups),
        ("normalized_source_collision", norm_groups),
        ("alpha_renamed_duplicate", alpha_groups),
    ):
        for key, members in sorted(mapping.items()):
            if len(members) > 1:
                sorted_members = sorted(members)
                clusters.append(
                    {
                        "cluster_id": f"{kind}:{key[:12]}",
                        "kind": kind,
                        "key": key,
                        "function_ids": sorted_members,
                        "names": [str(by_id[m]["name"]) for m in sorted_members],
                        "families": sorted({str(by_id[m]["family_id"]) for m in sorted_members}),
                        "cross_family": len({str(by_id[m]["family_id"]) for m in sorted_members}) > 1,
                    }
                )

    # Cross-family near-clone detection using multiset Dice prefilter + exact Tree-sitter DP verification
    fids = sorted(by_id.keys())
    uf_near = _UnionFind(fids)
    near_pairs: list[dict[str, Any]] = []
    for i, fid_a in enumerate(fids):
        size_a = sizes[fid_a]
        fam_a = by_id[fid_a]["family_id"]
        alpha_a = by_id[fid_a]["alpha_normalized_ast_sha256"]
        ms_a = multisets[fid_a]
        for j in range(i + 1, len(fids)):
            fid_b = fids[j]
            if by_id[fid_b]["family_id"] == fam_a:
                continue
            if by_id[fid_b]["alpha_normalized_ast_sha256"] == alpha_a:
                continue
            size_b = sizes[fid_b]
            if min(size_a, size_b) / max(size_a, size_b) < near_clone_threshold:
                continue
            upper_bound = _multiset_dice(ms_a, multisets[fid_b])
            if upper_bound < near_clone_threshold:
                continue
            sim = structural_similarity(asts[fid_a], asts[fid_b])
            if sim >= near_clone_threshold:
                uf_near.union(fid_a, fid_b)
                near_pairs.append(
                    {
                        "pair": [fid_a, fid_b],
                        "names": [str(by_id[fid_a]["name"]), str(by_id[fid_b]["name"])],
                        "families": [str(fam_a), str(by_id[fid_b]["family_id"])],
                        "structural_similarity": round(sim, 6),
                        "multiset_dice": round(upper_bound, 6),
                    }
                )

    near_comp_map: dict[str, list[str]] = defaultdict(list)
    for fid in fids:
        near_comp_map[uf_near.find(fid)].append(fid)

    near_clone_cluster_of: dict[str, str] = {}
    for root, members in sorted(near_comp_map.items()):
        if len(members) > 1:
            sorted_members = sorted(members)
            cid = "near_clone:" + hashlib.sha256("|".join(sorted_members).encode("utf-8")).hexdigest()[:12]
            for m in sorted_members:
                near_clone_cluster_of[m] = cid
            clusters.append(
                {
                    "cluster_id": cid,
                    "kind": "cross_family_near_clone",
                    "key": cid,
                    "function_ids": sorted_members,
                    "names": [str(by_id[m]["name"]) for m in sorted_members],
                    "families": sorted({str(by_id[m]["family_id"]) for m in sorted_members}),
                    "cross_family": True,
                }
            )

    return {
        "clusters": clusters,
        "near_clone_pairs": near_pairs,
        "near_clone_cluster_of": near_clone_cluster_of,
        "counts": {
            "exact_duplicate_clusters": sum(1 for c in clusters if c["kind"] == "exact_duplicate"),
            "normalized_source_collision_clusters": sum(1 for c in clusters if c["kind"] == "normalized_source_collision"),
            "alpha_renamed_duplicate_clusters": sum(1 for c in clusters if c["kind"] == "alpha_renamed_duplicate"),
            "cross_family_near_clone_clusters": sum(1 for c in clusters if c["kind"] == "cross_family_near_clone"),
            "cross_family_near_clone_pairs": len(near_pairs),
        },
    }


def build_connected_component_splits(
    records: Sequence[Mapping[str, Any]],
    near_clone_cluster_of: Mapping[str, str],
    *,
    seed: int = 1506,
    target_ratios: tuple[float, float, float] = (0.70, 0.15, 0.15),
) -> dict[str, Any]:
    """Partition records into train/dev/test keeping all linked groups in the same split."""
    fids = sorted(str(rec["function_id"]) for rec in records)
    by_id = {str(rec["function_id"]): rec for rec in records}
    uf = _UnionFind(fids)

    link_buckets: dict[tuple[str, str], list[str]] = defaultdict(list)
    for rec in records:
        fid = str(rec["function_id"])
        keys: list[tuple[str, str | None]] = [
            ("family", str(rec["family_id"])),
            ("duplicate_group", rec.get("duplicate_group_id")),
            ("content_sha256", str(rec["content_sha256"])),
            ("normalized_source_sha256", str(rec["normalized_source_sha256"])),
            ("alpha_normalized_ast_sha256", str(rec["alpha_normalized_ast_sha256"])),
            ("near_clone", near_clone_cluster_of.get(fid)),
        ]
        prov = rec.get("repository_provenance") or {}
        if rec.get("source_type") == "verified_open_source" and prov.get("repository_url"):
            keys.append(("external_repo", str(prov["repository_url"])))
        for kind, val in keys:
            if val:
                link_buckets[(kind, str(val))].append(fid)

    for bucket in link_buckets.values():
        if len(bucket) > 1:
            first = bucket[0]
            for other in bucket[1:]:
                uf.union(first, other)

    comp_members: dict[str, list[str]] = defaultdict(list)
    for fid in fids:
        comp_members[uf.find(fid)].append(fid)

    components: list[dict[str, Any]] = []
    for root, members in sorted(comp_members.items()):
        sorted_members = sorted(members)
        families = sorted({str(by_id[m]["family_id"]) for m in sorted_members})
        has_finite = any(bool(by_id[m].get("is_finite_domain")) for m in sorted_members)
        comp_id = "cc:" + hashlib.sha256("|".join(sorted_members).encode("utf-8")).hexdigest()[:12]
        components.append(
            {
                "component_id": comp_id,
                "function_ids": sorted_members,
                "families": families,
                "function_count": len(sorted_members),
                "family_count": len(families),
                "has_finite_domain": has_finite,
            }
        )

    # Deterministic seeded shuffle then size-descending greedy assignment to hit 70/15/15
    rng = random.Random(seed)
    shuffled = list(components)
    rng.shuffle(shuffled)
    shuffled.sort(key=lambda c: (-c["function_count"], c["component_id"]))

    total_fns = len(fids)
    split_names = ("train", "dev", "test")
    targets = {
        "train": total_fns * target_ratios[0],
        "dev": total_fns * target_ratios[1],
        "test": total_fns * target_ratios[2],
    }
    counts = {"train": 0, "dev": 0, "test": 0}
    finite_counts = {"train": 0, "dev": 0, "test": 0}
    split_of_function: dict[str, str] = {}
    component_assignments: list[dict[str, Any]] = []

    for comp in shuffled:
        # Pick split with largest remaining normalized deficit; also gently spread finite-domain
        # components across train/dev/test so dev & train both have formally verifiable families.
        def score_split(name: str) -> tuple[float, float, int]:
            deficit_ratio = (targets[name] - counts[name]) / max(targets[name], 1.0)
            if comp["has_finite_domain"]:
                finite_target = 10.0 * target_ratios[split_names.index(name)]
                finite_bonus = 0.25 * ((finite_target - finite_counts[name]) / max(finite_target, 1.0))
            else:
                finite_bonus = 0.0
            return (deficit_ratio + finite_bonus, -counts[name], -split_names.index(name))

        chosen = max(split_names, key=score_split)
        counts[chosen] += comp["function_count"]
        if comp["has_finite_domain"]:
            finite_counts[chosen] += 1
        for fid in comp["function_ids"]:
            split_of_function[fid] = chosen
        component_assignments.append({**comp, "split": chosen})

    component_assignments.sort(key=lambda c: (c["split"], c["component_id"]))
    return {
        "seed": seed,
        "target_ratios": {"train": target_ratios[0], "dev": target_ratios[1], "test": target_ratios[2]},
        "split_function_counts": counts,
        "split_function_ratios": {k: round(v / total_fns, 4) if total_fns else 0.0 for k, v in counts.items()},
        "split_family_counts": {
            split: len({str(by_id[fid]["family_id"]) for fid, s in split_of_function.items() if s == split})
            for split in split_names
        },
        "component_count": len(component_assignments),
        "multi_family_components": [c for c in component_assignments if c["family_count"] > 1],
        "split_of_function": split_of_function,
        "components": component_assignments,
    }


def audit_v2_leakage(
    functions: Sequence[FunctionRecord],
    queries: Sequence[QueryRecord],
    *,
    near_clone_cluster_of: Mapping[str, str] | None = None,
    train_triplets: Sequence[Mapping[str, Any]] = (),
    dev_triplets: Sequence[Mapping[str, Any]] = (),
    mined_train_function_ids: Sequence[str] = (),
) -> dict[str, Any]:
    """Run all 7 required leakage checks across splits, triplets, and evaluation queries."""
    by_id = {fn.function_id: fn for fn in functions}
    near_map = dict(near_clone_cluster_of or {})

    group_checks: dict[str, dict[str, set[tuple[str, str]]]] = {
        "exact_duplicate": defaultdict(set),
        "normalized_source": defaultdict(set),
        "alpha_renamed_duplicate": defaultdict(set),
        "near_clone": defaultdict(set),
        "family": defaultdict(set),
        "external_repository_provenance": defaultdict(set),
    }

    for fn in functions:
        meta = fn.metadata
        norm_h = meta.get("normalized_source_sha256") or normalized_source_hash(fn.source_code)
        alpha_h = meta.get("alpha_normalized_ast_sha256") or alpha_normalized_ast_hash(fn.source_code)
        group_checks["exact_duplicate"][fn.content_sha256].add((fn.split, fn.function_id))
        group_checks["normalized_source"][str(norm_h)].add((fn.split, fn.function_id))
        group_checks["alpha_renamed_duplicate"][str(alpha_h)].add((fn.split, fn.function_id))
        group_checks["family"][fn.family_id].add((fn.split, fn.function_id))
        if fn.function_id in near_map:
            group_checks["near_clone"][near_map[fn.function_id]].add((fn.split, fn.function_id))
        prov = meta.get("repository_provenance") or {}
        if meta.get("source_type") == "verified_open_source" and prov.get("repository_url"):
            group_checks["external_repository_provenance"][str(prov["repository_url"])].add((fn.split, fn.function_id))

    violations: list[dict[str, Any]] = []
    by_kind_counts: dict[str, int] = {
        "exact_duplicate": 0,
        "normalized_source": 0,
        "alpha_renamed_duplicate": 0,
        "near_clone": 0,
        "family": 0,
        "external_repository_provenance": 0,
        "triplet_leakage": 0,
        "evaluation_query_leakage": 0,
    }

    for kind, buckets in group_checks.items():
        for key, members in sorted(buckets.items()):
            splits = sorted({split for split, _ in members})
            if len(splits) > 1:
                by_kind_counts[kind] += 1
                violations.append(
                    {
                        "kind": kind,
                        "key": key,
                        "splits": splits,
                        "function_ids": sorted(fid for _, fid in members),
                    }
                )

    # Check 6: Triplet split integrity (no cross-split, no test-split functions)
    for expected_split, rows in (("train", train_triplets), ("dev", dev_triplets)):
        for row in rows:
            t_ids = [
                row.get("anchor_function_id"),
                row.get("positive_function_id"),
                row.get("hard_negative_function_id"),
            ]
            t_splits = {by_id[fid].split for fid in t_ids if fid in by_id}
            if t_splits != {expected_split} or "test" in t_splits or row.get("split") != expected_split:
                by_kind_counts["triplet_leakage"] += 1
                violations.append(
                    {
                        "kind": "triplet_leakage",
                        "expected_split": expected_split,
                        "observed_splits": sorted(t_splits),
                        "function_ids": [str(x) for x in t_ids],
                    }
                )

    # Check 7: Evaluation query leakage (no dev/test query function in train triplets or train mining pool)
    eval_query_fids = {q.function_id for q in queries if q.split in {"dev", "test"}}
    train_used_fids: set[str] = set(mined_train_function_ids)
    for row in train_triplets:
        for field_name in ("anchor_function_id", "positive_function_id", "hard_negative_function_id"):
            if row.get(field_name):
                train_used_fids.add(str(row[field_name]))
    leaked_eval = sorted(eval_query_fids & train_used_fids)
    for fid in leaked_eval:
        by_kind_counts["evaluation_query_leakage"] += 1
        violations.append(
            {
                "kind": "evaluation_query_leakage",
                "function_id": fid,
                "split": by_id[fid].split if fid in by_id else "unknown",
            }
        )

    return {
        "violation_count": len(violations),
        "counts_by_kind": by_kind_counts,
        "violations": violations,
        "uncovered_similarity_limitations": [
            "Syntactic near-clone audit uses Tree-sitter normalized AST Dice >= 0.90; semantically equivalent implementations with divergent control flow (Type-4 clones) are grouped via family_id rather than syntactic similarity.",
            "External repository provenance leakage check applies to verified_open_source records; controlled_synthetic records share local CodeMatch authoring provenance and are separated by family and clone components.",
            "Pre-training corpus overlap of frozen CodeT5+ with common algorithmic patterns cannot be directly audited from model weights alone.",
        ],
    }
