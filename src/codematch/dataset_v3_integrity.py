"""Multi-language duplicate detection, near-clone clustering, connected-component
splitting, and 7-way leakage audit for Dataset v3 (expanded_v3).

Operates uniformly across Python, Java, and C++ using ``codematch.language_adapter``.
"""

from __future__ import annotations

import hashlib
import random
from collections import Counter, defaultdict
from typing import Any, Mapping, Sequence

from .dataset import FunctionRecord, QueryRecord
from .language_adapter import extract_functions_from_source, get_language_adapter


NEAR_CLONE_THRESHOLD = 0.90


class _UnionFind:
    def __init__(self, items: Sequence[str]) -> None:
        self.parent: dict[str, str] = {item: item for item in items}

    def find(self, item: str) -> str:
        root = item
        while self.parent[root] != root:
            root = self.parent[root]
        cur = item
        while self.parent[cur] != root:
            nxt = self.parent[cur]
            self.parent[cur] = root
            cur = nxt
        return root

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def _multiset_dice(left: Mapping[str, int], right: Mapping[str, int]) -> float:
    total = sum(left.values()) + sum(right.values())
    if total == 0:
        return 1.0
    overlap = 0
    for k, v in left.items():
        rv = right.get(k)
        if rv:
            overlap += v if v < rv else rv
    return (2.0 * overlap) / total


def detect_v3_duplicate_and_near_clone_clusters(
    records: Sequence[Mapping[str, Any]],
    *,
    near_clone_threshold: float = NEAR_CLONE_THRESHOLD,
) -> dict[str, Any]:
    """Detect exact duplicates, same-language alpha-AST duplicates, and cross-family near clones.

    Each input dict must include: ``function_id``, ``name``, ``language``, ``family_id``,
    ``source_code``, ``content_sha256``, ``normalized_ast_sha256``, and optionally
    ``ast_label_multiset`` (computed on the fly if omitted).
    """
    exact_groups: dict[str, list[str]] = defaultdict(list)
    alpha_groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    multisets: dict[str, dict[str, int]] = {}
    sizes: dict[str, int] = {}
    by_id: dict[str, Mapping[str, Any]] = {}
    by_lang: dict[str, list[str]] = defaultdict(list)

    for rec in records:
        fid = str(rec["function_id"])
        lang = str(rec["language"])
        by_id[fid] = rec
        by_lang[lang].append(fid)
        exact_groups[str(rec["content_sha256"])].append(fid)
        alpha_groups[(lang, str(rec["normalized_ast_sha256"]))].append(fid)

        ms = rec.get("ast_label_multiset")
        if ms is None:
            extracted = extract_functions_from_source(str(rec["source_code"]), lang)
            ms = dict(extracted[0].ast_label_multiset) if extracted else {}
        else:
            ms = {str(k): int(v) for k, v in ms.items()}
        multisets[fid] = ms
        sizes[fid] = sum(ms.values())

    clusters: list[dict[str, Any]] = []
    for key, members in sorted(exact_groups.items()):
        if len(members) > 1:
            sorted_members = sorted(members)
            clusters.append(
                {
                    "cluster_id": f"exact_duplicate:{key[:12]}",
                    "kind": "exact_duplicate",
                    "key": key,
                    "languages": sorted({str(by_id[m]["language"]) for m in sorted_members}),
                    "function_ids": sorted_members,
                    "names": [str(by_id[m]["name"]) for m in sorted_members],
                    "families": sorted({str(by_id[m]["family_id"]) for m in sorted_members}),
                    "cross_family": len({str(by_id[m]["family_id"]) for m in sorted_members}) > 1,
                }
            )

    for (lang, key), members in sorted(alpha_groups.items()):
        if len(members) > 1:
            sorted_members = sorted(members)
            clusters.append(
                {
                    "cluster_id": f"alpha_ast_duplicate:{lang}:{key[:12]}",
                    "kind": "alpha_normalized_ast_duplicate",
                    "language": lang,
                    "key": f"{lang}:{key}",
                    "function_ids": sorted_members,
                    "names": [str(by_id[m]["name"]) for m in sorted_members],
                    "families": sorted({str(by_id[m]["family_id"]) for m in sorted_members}),
                    "cross_family": len({str(by_id[m]["family_id"]) for m in sorted_members}) > 1,
                }
            )

    # Same-language cross-family near-clone detection using size-sorted sliding window + AST multiset Dice
    all_fids = sorted(by_id.keys())
    uf_near = _UnionFind(all_fids)
    near_pairs: list[dict[str, Any]] = []

    for lang, lang_fids in sorted(by_lang.items()):
        # Sort by AST multiset size so we can break early once size_b > size_a / threshold
        ordered = sorted(lang_fids, key=lambda fid: (sizes[fid], fid))
        for i, fid_a in enumerate(ordered):
            size_a = sizes[fid_a]
            if size_a == 0:
                continue
            max_size_b = size_a / near_clone_threshold
            fam_a = by_id[fid_a]["family_id"]
            alpha_a = by_id[fid_a]["normalized_ast_sha256"]
            ms_a = multisets[fid_a]
            for j in range(i + 1, len(ordered)):
                fid_b = ordered[j]
                size_b = sizes[fid_b]
                if size_b > max_size_b:
                    break
                if by_id[fid_b]["family_id"] == fam_a:
                    continue
                if by_id[fid_b]["normalized_ast_sha256"] == alpha_a:
                    continue
                dice = _multiset_dice(ms_a, multisets[fid_b])
                if dice >= near_clone_threshold:
                    uf_near.union(fid_a, fid_b)
                    near_pairs.append(
                        {
                            "pair": [fid_a, fid_b],
                            "language": lang,
                            "names": [str(by_id[fid_a]["name"]), str(by_id[fid_b]["name"])],
                            "families": [str(fam_a), str(by_id[fid_b]["family_id"])],
                            "ast_multiset_dice": round(dice, 6),
                        }
                    )

    near_comp_map: dict[str, list[str]] = defaultdict(list)
    for fid in all_fids:
        near_comp_map[uf_near.find(fid)].append(fid)

    near_clone_cluster_of: dict[str, str] = {}
    for _, members in sorted(near_comp_map.items()):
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
                    "languages": sorted({str(by_id[m]["language"]) for m in sorted_members}),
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
            "alpha_normalized_ast_duplicate_clusters": sum(
                1 for c in clusters if c["kind"] == "alpha_normalized_ast_duplicate"
            ),
            "cross_family_near_clone_clusters": sum(1 for c in clusters if c["kind"] == "cross_family_near_clone"),
            "cross_family_near_clone_pairs": len(near_pairs),
        },
    }


def build_v3_connected_component_splits(
    records: Sequence[Mapping[str, Any]],
    near_clone_cluster_of: Mapping[str, str],
    *,
    seed: int = 1506,
    target_ratios: tuple[float, float, float] = (0.70, 0.15, 0.15),
) -> dict[str, Any]:
    """Partition multi-language records into train/dev/test keeping all linked components together.

    Stratifies component assignment by dominant ``source_dataset`` so each source
    (expanded_v2, humaneval_x, xlcost_program_level) maintains balanced ~70/15/15
    representation across train/dev/test with zero cross-split linkage.
    """
    fids = sorted(str(rec["function_id"]) for rec in records)
    by_id = {str(rec["function_id"]): rec for rec in records}
    uf = _UnionFind(fids)

    link_buckets: dict[tuple[str, str], list[str]] = defaultdict(list)
    for rec in records:
        fid = str(rec["function_id"])
        lang = str(rec["language"])
        keys: list[tuple[str, str | None]] = [
            ("family", str(rec["family_id"])),
            ("duplicate_group", rec.get("duplicate_group_id")),
            ("content_sha256", str(rec["content_sha256"])),
            ("alpha_ast", f"{lang}:{rec['normalized_ast_sha256']}"),
            ("near_clone", near_clone_cluster_of.get(fid)),
        ]
        if rec.get("canonical_title_key"):
            keys.append(("canonical_title", str(rec["canonical_title_key"])))
        for kind, val in keys:
            if val:
                link_buckets[(kind, str(val))].append(fid)

    for members in link_buckets.values():
        if len(members) > 1:
            anchor = members[0]
            for other in members[1:]:
                uf.union(anchor, other)

    comp_members: dict[str, list[str]] = defaultdict(list)
    for fid in fids:
        comp_members[uf.find(fid)].append(fid)

    components: list[dict[str, Any]] = []
    for root in sorted(comp_members.keys()):
        members = sorted(comp_members[root])
        fams = sorted({str(by_id[m]["family_id"]) for m in members})
        langs = sorted({str(by_id[m]["language"]) for m in members})
        src_counts = Counter(str(by_id[m].get("source_dataset", "unknown")) for m in members)
        dominant_source = sorted(src_counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        comp_id = "cc:" + hashlib.sha256("|".join(members).encode("utf-8")).hexdigest()[:12]
        components.append(
            {
                "component_id": comp_id,
                "dominant_source": dominant_source,
                "size": len(members),
                "family_count": len(fams),
                "families": fams,
                "languages": langs,
                "function_ids": members,
            }
        )

    # Group components by dominant source and assign greedily to match target ratios per source
    rng = random.Random(seed)
    by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for comp in components:
        by_source[comp["dominant_source"]].append(comp)

    split_names = ("train", "dev", "test")
    ratio_map = dict(zip(split_names, target_ratios))
    split_of_fid: dict[str, str] = {}
    split_counts: dict[str, int] = {name: 0 for name in split_names}
    split_components: dict[str, list[dict[str, Any]]] = {name: [] for name in split_names}

    for source_name in sorted(by_source.keys()):
        src_comps = list(by_source[source_name])
        rng.shuffle(src_comps)
        src_comps.sort(key=lambda c: (-c["size"], c["component_id"]))
        src_total = sum(c["size"] for c in src_comps)
        src_targets = {name: ratio_map[name] * src_total for name in split_names}
        src_counts = {name: 0 for name in split_names}

        for comp in src_comps:
            best_split = max(
                split_names,
                key=lambda s: (
                    (src_targets[s] - src_counts[s]) / max(src_targets[s], 1.0),
                    -src_counts[s],
                    s == "train",
                ),
            )
            src_counts[best_split] += comp["size"]
            split_counts[best_split] += comp["size"]
            comp_entry = {**comp, "split": best_split}
            split_components[best_split].append(comp_entry)
            for fid in comp["function_ids"]:
                split_of_fid[fid] = best_split

    total_funcs = len(fids)
    actual_ratios = {
        name: round(split_counts[name] / total_funcs, 4) if total_funcs else 0.0
        for name in split_names
    }
    lang_by_split: dict[str, dict[str, int]] = {name: Counter() for name in split_names}
    source_by_split: dict[str, dict[str, int]] = {name: Counter() for name in split_names}
    for fid, sp in split_of_fid.items():
        lang_by_split[sp][str(by_id[fid]["language"])] += 1
        source_by_split[sp][str(by_id[fid].get("source_dataset", "unknown"))] += 1

    return {
        "seed": seed,
        "target_ratios": dict(zip(split_names, target_ratios)),
        "actual_ratios": actual_ratios,
        "split_function_counts": split_counts,
        "split_family_counts": {
            name: len({fam for c in split_components[name] for fam in c["families"]})
            for name in split_names
        },
        "split_component_counts": {name: len(split_components[name]) for name in split_names},
        "language_by_split": {name: dict(sorted(lang_by_split[name].items())) for name in split_names},
        "source_by_split": {name: dict(sorted(source_by_split[name].items())) for name in split_names},
        "split_of_function_id": split_of_fid,
        "components": sorted(
            [c for comps in split_components.values() for c in comps],
            key=lambda c: c["component_id"],
        ),
    }


def audit_v3_split_leakage(
    functions: Sequence[FunctionRecord],
    queries: Sequence[QueryRecord],
    *,
    near_clone_cluster_of: Mapping[str, str],
    train_triplets: Sequence[Mapping[str, Any]] = (),
    dev_triplets: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Run 7-way multi-language leakage audit across train/dev/test."""
    by_id = {fn.function_id: fn for fn in functions}

    def _cross_split_groups(key_fn) -> list[dict[str, Any]]:
        buckets: dict[str, list[FunctionRecord]] = defaultdict(list)
        for fn in functions:
            k = key_fn(fn)
            if k:
                buckets[str(k)].append(fn)
        leaks: list[dict[str, Any]] = []
        for k, members in sorted(buckets.items()):
            splits = sorted({m.split for m in members})
            if len(splits) > 1:
                leaks.append(
                    {
                        "key": k,
                        "splits": splits,
                        "function_ids": sorted(m.function_id for m in members),
                        "languages": sorted({m.language for m in members}),
                        "families": sorted({m.family_id for m in members}),
                    }
                )
        return leaks

    exact_leaks = _cross_split_groups(lambda fn: fn.content_sha256)
    alpha_ast_leaks = _cross_split_groups(
        lambda fn: f"{fn.language}:{fn.metadata.get('normalized_ast_sha256')}"
        if fn.metadata.get("normalized_ast_sha256")
        else None
    )
    near_clone_leaks = _cross_split_groups(lambda fn: near_clone_cluster_of.get(fn.function_id))
    family_leaks = _cross_split_groups(lambda fn: fn.family_id)
    dup_group_leaks = _cross_split_groups(lambda fn: fn.duplicate_group_id)

    triplet_leaks: list[dict[str, Any]] = []
    for expected_split, triplets in (("train", train_triplets), ("dev", dev_triplets)):
        for t in triplets:
            ids = [
                t.get("anchor_function_id"),
                t.get("positive_function_id"),
                t.get("hard_negative_function_id"),
            ]
            splits = [by_id[i].split if i in by_id else "MISSING" for i in ids]
            if any(s != expected_split for s in splits) or "test" in splits:
                triplet_leaks.append(
                    {
                        "triplet_id": t.get("triplet_id"),
                        "expected_split": expected_split,
                        "observed_splits": splits,
                        "function_ids": ids,
                    }
                )

    train_fids = {
        fid
        for t in train_triplets
        for fid in (
            t.get("anchor_function_id"),
            t.get("positive_function_id"),
            t.get("hard_negative_function_id"),
        )
        if fid
    }
    eval_query_leaks: list[dict[str, Any]] = []
    for q in queries:
        if q.split == "test" and q.function_id in train_fids:
            eval_query_leaks.append(
                {
                    "query_id": q.query_id,
                    "function_id": q.function_id,
                    "query_split": q.split,
                }
            )

    checks = {
        "exact_duplicate_leakage": exact_leaks,
        "alpha_normalized_ast_leakage": alpha_ast_leaks,
        "cross_family_near_clone_leakage": near_clone_leaks,
        "family_leakage": family_leaks,
        "duplicate_group_leakage": dup_group_leaks,
        "triplet_split_leakage": triplet_leaks,
        "evaluation_query_leakage": eval_query_leaks,
    }
    total_leaks = sum(len(v) for v in checks.values())
    return {
        "total_leakage_count": total_leaks,
        "zero_leakage": total_leaks == 0,
        "counts": {k: len(v) for k, v in checks.items()},
        "details": checks,
        "known_uncovered_similarity_types": [
            "Cross-language semantic near-duplicates between independently phrased problem titles "
            "that do not share an identical normalized title or same-language AST structure.",
            "Deep algorithmic rewrites across distinct families that differ structurally (Dice < 0.90) "
            "and have distinct family IDs.",
        ],
    }
