"""Builder for Experiment 06C Multi-Language Dataset v3 (``expanded_v3``).

Combines three verified, provenance-tracked sources into a unified Python + Java + C++
dataset with strict Tree-sitter quality gates, explicit license separation, default-deny
external execution policies, connected-component zero-leakage splits, and full
compatibility with ``codematch.dataset.validate_dataset``:

1. ``expanded_v2`` (read-only carry-over: 600 Python functions, 117 families)
2. ``THUDM/humaneval-x`` (Apache-2.0, pinned commit: parallel Python/Java/C++ tasks)
3. ``codeparrot/xlcost-text-to-code`` (CC-BY-SA-4.0, pinned commit: aligned 3-language
   GeeksforGeeks algorithmic problem families, prioritizing multi-approach families)

Does NOT modify ``expanded_v1``, ``expanded_v2``, or any prior experiment artifacts.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from .dataset import (
    FunctionRecord,
    LABEL_RELEVANCE,
    ParameterRecord,
    QrelRecord,
    QueryRecord,
    SourceReference,
    load_validated_dataset,
    read_jsonl,
    source_sha256,
    validate_dataset,
    write_jsonl,
)
from .dataset_v2_builder import DEFAULT_V2_OUTPUT
from .dataset_v2_schema import sha256_file
from .dataset_v3_integrity import (
    NEAR_CLONE_THRESHOLD,
    audit_v3_split_leakage,
    build_v3_connected_component_splits,
    detect_v3_duplicate_and_near_clone_clusters,
)
from .language_adapter import (
    ExtractedFunction,
    SUPPORTED_LANGUAGES,
    get_language_adapter,
)
from .multilang_acquire import DEFAULT_CACHE_ROOT, load_acquisition_manifest


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_V3_OUTPUT = ROOT / "datasets" / "experiment_06c" / "expanded_v3"
DATASET_V3_ID = "codematch_experiment_06c_expanded_v3"
DATASET_V3_REVISION = "expanded_v3"
DATASET_V3_SCHEMA_VERSION = "3.0"

ALLOWED_V3_LICENSES = frozenset(
    {
        "Apache-2.0",
        "MIT",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "CC-BY-SA-4.0",
        "LicenseRef-CodeMatch-Research-Fixture",
        "LicenseRef-CodeMatch-Controlled-Synthetic",
    }
)

LICENSE_TIER_MAP: dict[str, str] = {
    "Apache-2.0": "permissive_external",
    "MIT": "permissive_external",
    "BSD-2-Clause": "permissive_external",
    "BSD-3-Clause": "permissive_external",
    "CC-BY-SA-4.0": "copyleft_sharealike_external",
    "LicenseRef-CodeMatch-Research-Fixture": "internal_research",
    "LicenseRef-CodeMatch-Controlled-Synthetic": "internal_research",
}

_DRIVER_FUNCTION_NAMES = frozenset({"main", "driver", "__init__"})
_PY_KEYWORDS_BEFORE_PAREN = (
    "if",
    "elif",
    "while",
    "for",
    "return",
    "in",
    "and",
    "or",
    "not",
    "is",
    "yield",
    "assert",
    "del",
    "from",
    "import",
    "except",
)


@dataclass(frozen=True)
class QualityFilterConfig:
    min_ast_nodes: int = 15
    min_nonempty_lines: int = 3
    max_lines: int = 120
    max_chars: int = 4000
    require_parameters: bool = True
    require_return_statement: bool = True
    max_xlcost_families: int = 600
    max_xlcost_variants_per_lang: int = 3


def normalize_problem_title(raw_title: str) -> str:
    """Canonical lowercase alphanumeric slug for cross-source problem matching."""
    cleaned = re.sub(r"[^a-z0-9]+", " ", raw_title.lower()).strip()
    return re.sub(r"\s+", "_", cleaned)


def detokenize_xlcost_python(code: str) -> str:
    """Convert XLCoST tokenized Python (NEW_LINE/INDENT/DEDENT) into clean Python source."""
    tokens = code.split()
    lines: list[str] = []
    cur: list[str] = []
    indent = 0
    for tok in tokens:
        if tok == "NEW_LINE":
            if cur:
                lines.append("    " * indent + " ".join(cur))
                cur = []
            continue
        if tok == "INDENT":
            indent += 1
            continue
        if tok == "DEDENT":
            indent = max(0, indent - 1)
            continue
        cur.append(tok.replace("STRNEWLINE", "\\n"))
    if cur:
        lines.append("    " * indent + " ".join(cur))
    text = "\n".join(lines)
    text = re.sub(r"\s+([,:\)\]\.])", r"\1", text)
    text = re.sub(r"([\.\(\[])\s+", r"\1", text)
    text = re.sub(r"\s+\(", "(", text)
    for kw in _PY_KEYWORDS_BEFORE_PAREN:
        text = re.sub(rf"\b{kw}\(", f"{kw} (", text)
    return text.rstrip() + "\n"


def detokenize_xlcost_clike(code: str) -> str:
    """Convert XLCoST tokenized Java/C++ into clean multi-line C-style source."""
    text = code.replace("NEW_LINE", "\n").replace("STRNEWLINE", "\\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s+([,;\)\]\.])", r"\1", text)
    text = re.sub(r"([\.\(\[])\s+", r"\1", text)
    text = re.sub(r"\s*::\s*", "::", text)
    text = re.sub(r"\s*->\s*", "->", text)
    text = re.sub(r"\s*\+\+", "++", text)
    text = re.sub(r"\s*--", "--", text)
    text = re.sub(r"\[\s*\]", "[]", text)

    out_lines: list[str] = []
    indent = 0
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            out_lines.append(line)
            continue
        parts = re.split(r"([{}])", line)
        for part in parts:
            p = part.strip()
            if not p:
                continue
            if p == "{":
                if out_lines:
                    out_lines[-1] = out_lines[-1] + " {"
                else:
                    out_lines.append("{")
                indent += 1
            elif p == "}":
                indent = max(0, indent - 1)
                out_lines.append("    " * indent + "}")
            else:
                out_lines.append("    " * indent + p)
    return "\n".join(out_lines).rstrip() + "\n"


def _passes_quality_gates(
    fn: ExtractedFunction,
    cfg: QualityFilterConfig,
) -> tuple[bool, str | None]:
    if cfg.require_parameters and len(fn.parameters) < 1:
        return False, "no_parameters"
    if cfg.require_return_statement and int(fn.static_summary.get("return_count", 0)) < 1:
        return False, "no_return_statement"
    lines = fn.source_code.splitlines()
    nonempty = sum(1 for ln in lines if ln.strip())
    if fn.ast_node_count < cfg.min_ast_nodes or nonempty < cfg.min_nonempty_lines:
        return False, "too_small"
    if len(lines) > cfg.max_lines or len(fn.source_code) > cfg.max_chars:
        return False, "too_large"
    return True, None


def _select_humanevalx_primary_function(
    fns: Sequence[ExtractedFunction],
    declaration: str,
) -> ExtractedFunction:
    if len(fns) == 1:
        return fns[0]
    # Prefer the function whose name appears in the declaration header
    for fn in reversed(fns):
        if re.search(rf"\b{re.escape(fn.name)}\s*\(", declaration):
            return fn
    # Otherwise pick the largest non-driver function
    non_driver = [f for f in fns if f.name.lower() not in _DRIVER_FUNCTION_NAMES]
    pool = non_driver if non_driver else list(fns)
    return max(pool, key=lambda f: (f.ast_node_count, len(f.source_code)))


def _load_v2_carryover_candidates(
    v2_dir: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Read expanded_v2 read-only and convert all 600 Python records into v3 candidate entries."""
    v2_functions, _, _ = load_validated_dataset(v2_dir)
    v2_quarantine = [row for _, row in read_jsonl(v2_dir / "quarantine.jsonl")]
    quarantine_ids = {row["function_id"] for row in v2_quarantine}
    v2_manifest = json.loads((v2_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    v2_corpus_sha = sha256_file(v2_dir / "corpus.jsonl")

    py_adapter = get_language_adapter("python")
    candidates: list[dict[str, Any]] = []
    for fn in sorted(v2_functions, key=lambda r: r.function_id):
        extracted = py_adapter.extract_functions(fn.source_code)
        if not extracted:
            raise RuntimeError(f"Failed to parse carried-over v2 function {fn.function_id}")
        ext = extracted[0]
        meta = dict(fn.metadata)
        role = str(meta.get("role", "equivalent"))
        is_quarantined = fn.function_id in quarantine_ids
        if is_quarantined:
            semantic_role = "quarantined_alias"
        elif role.startswith("hard_negative"):
            semantic_role = "hard_negative"
        else:
            semantic_role = "equivalent"

        license_spdx = fn.source.license_spdx or "LicenseRef-CodeMatch-Research-Fixture"
        candidates.append(
            {
                "function_id": f"v3:py:v2:{fn.function_id}",
                "legacy_v2_function_id": fn.function_id,
                "language": "python",
                "name": fn.name,
                "qualified_name": fn.qualified_name,
                "source_code": fn.source_code,
                "parameters": [p.name for p in fn.parameters],
                "family_id": f"v2:{fn.family_id}",
                "semantic_task": str(meta.get("semantic_task") or fn.family_id),
                "domain": str(meta.get("domain") or "python_v2"),
                "semantic_role": semantic_role,
                "legacy_role": role,
                "algorithm_strategy": str(meta.get("algorithm_strategy") or "v2_carried"),
                "duplicate_group_id": f"v2:{fn.duplicate_group_id}" if fn.duplicate_group_id else None,
                "content_sha256": fn.content_sha256,
                "normalized_ast_sha256": ext.normalized_ast_sha256,
                "ast_node_count": ext.ast_node_count,
                "ast_label_multiset": dict(ext.ast_label_multiset),
                "static_summary": dict(ext.static_summary),
                "source_dataset": "expanded_v2",
                "source_type": str(meta.get("source_type") or "carried_from_expanded_v1"),
                "license_spdx": license_spdx,
                "license_tier": LICENSE_TIER_MAP.get(license_spdx, "internal_research"),
                "execution_eligibility": (
                    "blocked_quarantined" if is_quarantined else str(meta.get("execution_eligibility") or "eligible_verified_local_fixture")
                ),
                "can_run_behavioral_worker": not is_quarantined,
                "positive_evidence_type": (
                    "v2_finite_domain_formal_or_behavioral_pending"
                    if semantic_role == "equivalent"
                    else "not_positive"
                ),
                "quarantined": is_quarantined,
                "canonical_title_key": None,
                "source_ref": SourceReference(
                    kind=fn.source.kind,
                    dataset=DATASET_V3_ID,
                    path=f"datasets/experiment_06b/expanded_v2/corpus.jsonl#{fn.function_id}",
                    start_line=fn.source.start_line,
                    end_line=fn.source.end_line,
                    revision=DATASET_V3_REVISION,
                    license_spdx=license_spdx,
                ),
                "repository_provenance": {
                    "origin": "carried_read_only_from_expanded_v2",
                    "v2_dataset_id": v2_manifest.get("dataset_id"),
                    "v2_corpus_sha256": v2_corpus_sha,
                    "legacy_function_id": fn.function_id,
                    "legacy_provenance": meta.get("repository_provenance"),
                },
                "input_contract": fn.input_contract,
                "output_contract": fn.output_contract,
                "assumptions": fn.assumptions,
                "side_effects": list(fn.side_effects),
                "exception_behavior": fn.exception_behavior,
            }
        )

    carried_quarantine = [
        {
            **row,
            "v3_function_id": f"v3:py:v2:{row['function_id']}",
            "carried_from": "expanded_v2",
        }
        for row in v2_quarantine
    ]
    stats = {
        "raw_records": len(v2_functions),
        "accepted_records": len(candidates),
        "quarantined_records": len(carried_quarantine),
        "families": len({c["family_id"] for c in candidates}),
    }
    return candidates, carried_quarantine, stats


def _load_humanevalx_candidates(
    cache_root: Path,
    acq_manifest: Mapping[str, Any],
    cfg: QualityFilterConfig,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    src_entry = next(s for s in acq_manifest["sources"] if s["source_id"] == "humaneval_x")
    base_dir = cache_root / "humaneval_x"
    stats: dict[str, Any] = {
        "source_id": "humaneval_x",
        "repo_url": src_entry["repo_url"],
        "commit_sha": src_entry["commit_sha"],
        "license_spdx": src_entry["license_spdx"],
        "by_language": {lang: Counter() for lang in ("python", "java", "cpp")},
    }

    by_task: dict[int, dict[str, dict[str, Any]]] = defaultdict(dict)
    for lang in ("python", "java", "cpp"):
        adapter = get_language_adapter(lang)
        rel_path = f"data/{lang}/data/humaneval.jsonl"
        file_path = base_dir / rel_path
        file_sha = src_entry["files"][rel_path]["sha256"]
        for line_no, raw_line in enumerate(file_path.read_text(encoding="utf-8").splitlines(), start=1):
            if not raw_line.strip():
                continue
            stats["by_language"][lang]["raw"] += 1
            row = json.loads(raw_line)
            task_id_str = str(row["task_id"])
            task_num = int(task_id_str.split("/")[-1])
            decl = str(row.get("declaration") or "")
            sol = str(row.get("canonical_solution") or "")
            full_src = (decl + sol).rstrip() + "\n"

            tree, _ = adapter.parse_tree(full_src)
            if tree.has_error:
                stats["by_language"][lang]["rejected_syntax_error"] += 1
                continue
            fns = adapter.extract_functions(full_src)
            if not fns:
                stats["by_language"][lang]["rejected_no_function"] += 1
                continue
            fn = _select_humanevalx_primary_function(fns, decl)
            ok, reason = _passes_quality_gates(fn, cfg)
            if not ok:
                stats["by_language"][lang][f"rejected_{reason}"] += 1
                continue

            stats["by_language"][lang]["accepted_pre_alignment"] += 1
            by_task[task_num][lang] = {
                "task_num": task_num,
                "task_id": task_id_str,
                "line_no": line_no,
                "rel_path": rel_path,
                "file_sha": file_sha,
                "fn": fn,
            }

    candidates: list[dict[str, Any]] = []
    accepted_tasks = 0
    dropped_single_lang_tasks = 0
    for task_num in sorted(by_task.keys()):
        lang_map = by_task[task_num]
        if len(lang_map) < 2:
            dropped_single_lang_tasks += 1
            continue
        accepted_tasks += 1
        fam_id = f"humanevalx:{task_num:03d}"
        for lang in ("python", "java", "cpp"):
            item = lang_map.get(lang)
            if item is None:
                continue
            fn: ExtractedFunction = item["fn"]
            stats["by_language"][lang]["accepted_final"] += 1
            candidates.append(
                {
                    "function_id": f"v3:{lang}:humanevalx:{task_num:03d}",
                    "legacy_v2_function_id": None,
                    "language": lang,
                    "name": fn.name,
                    "qualified_name": fn.qualified_name,
                    "source_code": fn.source_code,
                    "parameters": list(fn.parameters),
                    "family_id": fam_id,
                    "semantic_task": fam_id,
                    "domain": "multilang_benchmark_humanevalx",
                    "semantic_role": "equivalent",
                    "legacy_role": "equivalent",
                    "algorithm_strategy": f"humanevalx_canonical_{lang}",
                    "duplicate_group_id": None,
                    "content_sha256": fn.content_sha256,
                    "normalized_ast_sha256": fn.normalized_ast_sha256,
                    "ast_node_count": fn.ast_node_count,
                    "ast_label_multiset": dict(fn.ast_label_multiset),
                    "static_summary": dict(fn.static_summary),
                    "source_dataset": "humaneval_x",
                    "source_type": "verified_open_source",
                    "license_spdx": src_entry["license_spdx"],
                    "license_tier": LICENSE_TIER_MAP[src_entry["license_spdx"]],
                    "execution_eligibility": "blocked_unreviewed_external",
                    "can_run_behavioral_worker": False,
                    "positive_evidence_type": "external_benchmark_unit_tested_parallel",
                    "quarantined": False,
                    "canonical_title_key": None,
                    "source_ref": SourceReference(
                        kind="core",
                        dataset=DATASET_V3_ID,
                        path=f"humaneval_x/{item['rel_path']}#{item['task_id']}",
                        start_line=fn.start_line,
                        end_line=fn.end_line,
                        revision=src_entry["commit_sha"],
                        license_spdx=src_entry["license_spdx"],
                    ),
                    "repository_provenance": {
                        "repo_id": src_entry["repo_id"],
                        "repository_url": src_entry["repo_url"],
                        "commit_sha": src_entry["commit_sha"],
                        "relative_file_path": item["rel_path"],
                        "source_file_sha256": item["file_sha"],
                        "source_record_id": item["task_id"],
                        "license_spdx": src_entry["license_spdx"],
                        "license_evidence_file": src_entry["license_evidence_file"],
                        "retrieved_at_utc": src_entry["retrieved_at_utc"],
                        "extraction_method": f"tree_sitter_{lang}_language_adapter",
                    },
                    "input_contract": f"HumanEval-X {item['task_id']} declared typed input parameters.",
                    "output_contract": f"HumanEval-X {item['task_id']} canonical return specification.",
                    "assumptions": "External benchmark implementation; execution blocked by default-deny policy.",
                    "side_effects": [],
                    "exception_behavior": "External unexecuted implementation; exceptions not probed locally.",
                }
            )

    stats["accepted_tasks"] = accepted_tasks
    stats["dropped_single_lang_tasks"] = dropped_single_lang_tasks
    stats["accepted_records"] = len(candidates)
    stats["by_language"] = {k: dict(v) for k, v in stats["by_language"].items()}
    return candidates, stats


def _load_xlcost_candidates(
    cache_root: Path,
    acq_manifest: Mapping[str, Any],
    cfg: QualityFilterConfig,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    src_entry = next(s for s in acq_manifest["sources"] if s["source_id"] == "xlcost_program_level")
    base_dir = cache_root / "xlcost_program_level"
    lang_dirs = (
        ("Python-program-level", "python"),
        ("Java-program-level", "java"),
        ("C++-program-level", "cpp"),
    )
    stats: dict[str, Any] = {
        "source_id": "xlcost_program_level",
        "repo_url": src_entry["repo_url"],
        "commit_sha": src_entry["commit_sha"],
        "license_spdx": src_entry["license_spdx"],
        "by_language": {lang: Counter() for _, lang in lang_dirs},
    }

    # title_slug -> lang -> list of accepted unique-AST entries
    by_title: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: {"python": [], "java": [], "cpp": []})
    seen_ast_in_title: dict[tuple[str, str], set[str]] = defaultdict(set)
    raw_title_display: dict[str, str] = {}

    for lang_dir, lang in lang_dirs:
        adapter = get_language_adapter(lang)
        for orig_split in ("train", "valid", "test"):
            rel_path = f"data/{lang_dir}/{orig_split}.json"
            file_path = base_dir / rel_path
            file_sha = src_entry["files"][rel_path]["sha256"]
            for line_no, raw_line in enumerate(file_path.read_text(encoding="utf-8").splitlines(), start=1):
                if not raw_line.strip():
                    continue
                stats["by_language"][lang]["raw"] += 1
                row = json.loads(raw_line)
                raw_title = str(row.get("text", "")).split("|")[0].strip()
                title_slug = normalize_problem_title(raw_title)
                if len(title_slug) < 8:
                    stats["by_language"][lang]["rejected_short_title"] += 1
                    continue

                raw_code = str(row.get("code", ""))
                detok_src = (
                    detokenize_xlcost_python(raw_code)
                    if lang == "python"
                    else detokenize_xlcost_clike(raw_code)
                )
                tree, _ = adapter.parse_tree(detok_src)
                if tree.has_error:
                    stats["by_language"][lang]["rejected_syntax_error"] += 1
                    continue
                fns = [
                    f
                    for f in adapter.extract_functions(detok_src)
                    if f.name.lower() not in _DRIVER_FUNCTION_NAMES
                ]
                if len(fns) != 1:
                    stats["by_language"][lang]["rejected_not_single_fn"] += 1
                    continue
                fn = fns[0]
                ok, reason = _passes_quality_gates(fn, cfg)
                if not ok:
                    stats["by_language"][lang][f"rejected_{reason}"] += 1
                    continue

                if fn.normalized_ast_sha256 in seen_ast_in_title[(title_slug, lang)]:
                    stats["by_language"][lang]["rejected_within_family_duplicate"] += 1
                    continue
                seen_ast_in_title[(title_slug, lang)].add(fn.normalized_ast_sha256)
                raw_title_display.setdefault(title_slug, raw_title)
                stats["by_language"][lang]["accepted_pre_selection"] += 1
                by_title[title_slug][lang].append(
                    {
                        "fn": fn,
                        "rel_path": rel_path,
                        "file_sha": file_sha,
                        "line_no": line_no,
                        "orig_split": orig_split,
                        "raw_title": raw_title,
                    }
                )

    # Keep only problems with ALL 3 languages passing strict quality gates
    aligned_3lang = [
        slug
        for slug, lmap in by_title.items()
        if lmap["python"] and lmap["java"] and lmap["cpp"]
    ]

    def _family_priority_key(slug: str) -> tuple[int, int, int, str]:
        lmap = by_title[slug]
        # Prefer families that ALSO have multi-approach diversity within >=1 language
        multi_langs = sum(1 for lang in ("python", "java", "cpp") if len(lmap[lang]) >= 2)
        total_variants = sum(min(len(lmap[lang]), cfg.max_xlcost_variants_per_lang) for lang in ("python", "java", "cpp"))
        ast_sizes = [item["fn"].ast_node_count for lang in ("python", "java", "cpp") for item in lmap[lang]]
        median_ast = sorted(ast_sizes)[len(ast_sizes) // 2]
        # Prefer rich medium-sized algorithms (closest to 65 AST nodes)
        richness_penalty = abs(median_ast - 65)
        slug_hash = hashlib.sha256(slug.encode("utf-8")).hexdigest()
        return (-multi_langs, -total_variants, richness_penalty, slug_hash)

    ranked_slugs = sorted(aligned_3lang, key=_family_priority_key)
    selected_slugs = ranked_slugs[: cfg.max_xlcost_families]

    candidates: list[dict[str, Any]] = []
    multi_variant_family_count = 0
    for slug in selected_slugs:
        slug_digest = hashlib.sha256(slug.encode("utf-8")).hexdigest()[:10]
        fam_id = f"xlcost:{slug_digest}"
        lmap = by_title[slug]
        has_multi = any(len(lmap[lang]) >= 2 for lang in ("python", "java", "cpp"))
        if has_multi:
            multi_variant_family_count += 1
        for lang in ("python", "java", "cpp"):
            # Deterministically order variants by AST node count then content hash
            variants = sorted(
                lmap[lang],
                key=lambda item: (item["fn"].ast_node_count, item["fn"].content_sha256),
            )[: cfg.max_xlcost_variants_per_lang]
            for v_idx, item in enumerate(variants, start=1):
                fn: ExtractedFunction = item["fn"]
                stats["by_language"][lang]["accepted_final"] += 1
                candidates.append(
                    {
                        "function_id": f"v3:{lang}:xlcost:{slug_digest}:v{v_idx}",
                        "legacy_v2_function_id": None,
                        "language": lang,
                        "name": fn.name,
                        "qualified_name": fn.qualified_name,
                        "source_code": fn.source_code,
                        "parameters": list(fn.parameters),
                        "family_id": fam_id,
                        "semantic_task": raw_title_display[slug],
                        "domain": "multilang_algorithms_xlcost",
                        "semantic_role": "equivalent",
                        "legacy_role": "equivalent",
                        "algorithm_strategy": f"xlcost_{lang}_variant_{v_idx}",
                        "duplicate_group_id": None,
                        "content_sha256": fn.content_sha256,
                        "normalized_ast_sha256": fn.normalized_ast_sha256,
                        "ast_node_count": fn.ast_node_count,
                        "ast_label_multiset": dict(fn.ast_label_multiset),
                        "static_summary": dict(fn.static_summary),
                        "source_dataset": "xlcost_program_level",
                        "source_type": "verified_open_source",
                        "license_spdx": src_entry["license_spdx"],
                        "license_tier": LICENSE_TIER_MAP[src_entry["license_spdx"]],
                        "execution_eligibility": "blocked_unreviewed_external",
                        "can_run_behavioral_worker": False,
                        "positive_evidence_type": "external_parallel_problem_aligned",
                        "quarantined": False,
                        "canonical_title_key": slug,
                        "source_ref": SourceReference(
                            kind="core",
                            dataset=DATASET_V3_ID,
                            path=f"xlcost_program_level/{item['rel_path']}#L{item['line_no']}",
                            start_line=fn.start_line,
                            end_line=fn.end_line,
                            revision=src_entry["commit_sha"],
                            license_spdx=src_entry["license_spdx"],
                        ),
                        "repository_provenance": {
                            "repo_id": src_entry["repo_id"],
                            "repository_url": src_entry["repo_url"],
                            "commit_sha": src_entry["commit_sha"],
                            "relative_file_path": item["rel_path"],
                            "source_file_sha256": item["file_sha"],
                            "source_line_number": item["line_no"],
                            "problem_title": raw_title_display[slug],
                            "license_spdx": src_entry["license_spdx"],
                            "license_evidence_file": src_entry["license_evidence_file"],
                            "retrieved_at_utc": src_entry["retrieved_at_utc"],
                            "extraction_method": f"xlcost_detokenize_and_tree_sitter_{lang}",
                        },
                        "input_contract": f"XLCoST problem '{raw_title_display[slug]}' typed/positional inputs.",
                        "output_contract": f"XLCoST problem '{raw_title_display[slug]}' return value.",
                        "assumptions": "External problem-aligned implementation; execution blocked by default-deny policy.",
                        "side_effects": [],
                        "exception_behavior": "External unexecuted implementation; exceptions not probed locally.",
                    }
                )

    stats["aligned_3lang_available"] = len(aligned_3lang)
    stats["selected_families"] = len(selected_slugs)
    stats["selected_multi_variant_families"] = multi_variant_family_count
    stats["accepted_records"] = len(candidates)
    stats["by_language"] = {k: dict(v) for k, v in stats["by_language"].items()}
    return candidates, stats


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def build_dataset_v3(
    output_dir: Path = DEFAULT_V3_OUTPUT,
    *,
    v2_dir: Path = DEFAULT_V2_OUTPUT,
    cache_root: Path = DEFAULT_CACHE_ROOT,
    seed: int = 1506,
    config: QualityFilterConfig | None = None,
    near_clone_threshold: float = NEAR_CLONE_THRESHOLD,
) -> dict[str, Any]:
    """Build and validate ``expanded_v3`` multi-language dataset cleanly from scratch."""
    cfg = config or QualityFilterConfig()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    acq_manifest = load_acquisition_manifest(cache_root)
    v2_cands, carried_quarantine, v2_stats = _load_v2_carryover_candidates(v2_dir)
    hx_cands, hx_stats = _load_humanevalx_candidates(cache_root, acq_manifest, cfg)
    xl_cands, xl_stats = _load_xlcost_candidates(cache_root, acq_manifest, cfg)

    all_cands = sorted(v2_cands + hx_cands + xl_cands, key=lambda r: r["function_id"])

    # Detect exact, alpha-AST, and cross-family same-language near-clone clusters
    dup_info = detect_v3_duplicate_and_near_clone_clusters(
        all_cands,
        near_clone_threshold=near_clone_threshold,
    )
    near_clone_of = dup_info["near_clone_cluster_of"]

    # Build deterministic zero-leakage connected-component splits (stratified by source)
    split_info = build_v3_connected_component_splits(
        all_cands,
        near_clone_of,
        seed=seed,
        target_ratios=(0.70, 0.15, 0.15),
    )
    split_of_fid = split_info["split_of_function_id"]

    # Materialize FunctionRecords
    functions: list[FunctionRecord] = []
    source_manifest_rows: list[dict[str, Any]] = []
    by_family: dict[str, list[FunctionRecord]] = defaultdict(list)

    for cand in all_cands:
        fid = cand["function_id"]
        split = split_of_fid[fid]
        params = tuple(
            ParameterRecord(name=pname, position=idx)
            for idx, pname in enumerate(cand["parameters"])
        )
        metadata = {
            "semantic_task": cand["semantic_task"],
            "domain": cand["domain"],
            "semantic_role": cand["semantic_role"],
            "legacy_role": cand["legacy_role"],
            "algorithm_strategy": cand["algorithm_strategy"],
            "source_dataset": cand["source_dataset"],
            "source_type": cand["source_type"],
            "license_spdx": cand["license_spdx"],
            "license_tier": cand["license_tier"],
            "execution_eligibility": cand["execution_eligibility"],
            "can_run_behavioral_worker": cand["can_run_behavioral_worker"],
            "positive_evidence_type": cand["positive_evidence_type"],
            "quarantined": cand["quarantined"],
            "legacy_v2_function_id": cand["legacy_v2_function_id"],
            "normalized_ast_sha256": cand["normalized_ast_sha256"],
            "ast_node_count": cand["ast_node_count"],
            "static_summary": cand["static_summary"],
            "near_clone_cluster_id": near_clone_of.get(fid),
            "repository_provenance": cand["repository_provenance"],
            "dataset_revision": DATASET_V3_REVISION,
        }
        rec = FunctionRecord(
            function_id=fid,
            language=cand["language"],
            name=cand["name"],
            qualified_name=cand["qualified_name"],
            source_code=cand["source_code"],
            parameters=params,
            source=cand["source_ref"],
            split=split,
            family_id=cand["family_id"],
            duplicate_group_id=cand["duplicate_group_id"],
            content_sha256=cand["content_sha256"],
            input_contract=cand["input_contract"],
            output_contract=cand["output_contract"],
            assumptions=cand["assumptions"],
            side_effects=tuple(cand["side_effects"]),
            exception_behavior=cand["exception_behavior"],
            metadata=metadata,
        )
        functions.append(rec)
        by_family[rec.family_id].append(rec)
        source_manifest_rows.append(
            {
                "function_id": fid,
                "language": rec.language,
                "family_id": rec.family_id,
                "split": split,
                "source_dataset": cand["source_dataset"],
                "source_type": cand["source_type"],
                "license_spdx": cand["license_spdx"],
                "license_tier": cand["license_tier"],
                "execution_eligibility": cand["execution_eligibility"],
                "content_sha256": rec.content_sha256,
                "normalized_ast_sha256": cand["normalized_ast_sha256"],
                "repository_provenance": cand["repository_provenance"],
            }
        )

    # Build family inventory, evaluation queries, and sparse equivalence/hard-negative qrels
    family_rows: list[dict[str, Any]] = []
    queries: list[QueryRecord] = []
    qrels: list[QrelRecord] = []
    qrel_seq = 0

    for fam_id in sorted(by_family.keys()):
        members = sorted(by_family[fam_id], key=lambda r: (r.language, r.function_id))
        equiv_members = [m for m in members if m.metadata.get("semantic_role") == "equivalent"]
        hard_neg_members = [m for m in members if m.metadata.get("semantic_role") == "hard_negative"]
        quarantined_members = [m for m in members if m.metadata.get("quarantined")]
        langs = sorted({m.language for m in equiv_members})
        split = members[0].split

        family_rows.append(
            {
                "family_id": fam_id,
                "split": split,
                "source_dataset": members[0].metadata.get("source_dataset"),
                "domain": members[0].metadata.get("domain"),
                "semantic_task": members[0].metadata.get("semantic_task"),
                "languages": langs,
                "is_multilingual": len(langs) > 1,
                "member_count": len(members),
                "equivalent_count": len(equiv_members),
                "hard_negative_count": len(hard_neg_members),
                "quarantined_count": len(quarantined_members),
                "member_ids": [m.function_id for m in members],
            }
        )

        # Create one query per language present among non-quarantined equivalent members
        # (so test evaluation tests Python, Java, AND C++ queries both within- and cross-language!)
        if len(equiv_members) < 2:
            continue
        by_lang_equiv: dict[str, list[FunctionRecord]] = defaultdict(list)
        for m in equiv_members:
            by_lang_equiv[m.language].append(m)

        for lang in sorted(by_lang_equiv.keys()):
            anchor = by_lang_equiv[lang][0]
            qid = f"q:{anchor.function_id}"
            queries.append(
                QueryRecord(
                    query_id=qid,
                    function_id=anchor.function_id,
                    split=split,
                    family_id=fam_id,
                    metadata={
                        "language": lang,
                        "source_dataset": anchor.metadata.get("source_dataset"),
                        "is_multilingual_family": len(langs) > 1,
                    },
                )
            )
            for other in equiv_members:
                if other.function_id == anchor.function_id:
                    continue
                qrel_seq += 1
                pair_kind = "within_language" if other.language == anchor.language else "cross_language"
                qrels.append(
                    QrelRecord(
                        qrel_id=f"qrel:{qrel_seq:06d}",
                        query_id=qid,
                        corpus_id=other.function_id,
                        label="equivalent",
                        relevance=LABEL_RELEVANCE["equivalent"],
                        assumptions=(
                            f"Same-family ({fam_id}) equivalent implementation "
                            f"({other.metadata.get('positive_evidence_type')})."
                        ),
                        metadata={
                            "pair_kind": pair_kind,
                            "language_pair": f"{anchor.language}->{other.language}",
                            "positive_evidence_type": other.metadata.get("positive_evidence_type"),
                        },
                    )
                )
            for neg in hard_neg_members:
                qrel_seq += 1
                qrels.append(
                    QrelRecord(
                        qrel_id=f"qrel:{qrel_seq:06d}",
                        query_id=qid,
                        corpus_id=neg.function_id,
                        label="non_equivalent",
                        relevance=LABEL_RELEVANCE["non_equivalent"],
                        assumptions=f"Declared hard-negative in family {fam_id} carried from expanded_v2.",
                        metadata={
                            "pair_kind": "within_language",
                            "language_pair": f"{anchor.language}->{neg.language}",
                            "negative_origin": "v2_declared_hard_negative",
                        },
                    )
                )

    # Write core JSONL & manifests
    write_jsonl(output_dir / "corpus.jsonl", [fn.to_dict() for fn in functions])
    write_jsonl(output_dir / "queries.jsonl", [q.to_dict() for q in queries])
    write_jsonl(output_dir / "qrels.jsonl", [qr.to_dict() for qr in qrels])
    write_jsonl(output_dir / "function_families.jsonl", family_rows)
    write_jsonl(output_dir / "source_manifest.jsonl", source_manifest_rows)
    write_jsonl(output_dir / "quarantine.jsonl", carried_quarantine)

    quality_report = {
        "config": {
            "min_ast_nodes": cfg.min_ast_nodes,
            "min_nonempty_lines": cfg.min_nonempty_lines,
            "max_lines": cfg.max_lines,
            "max_chars": cfg.max_chars,
            "require_parameters": cfg.require_parameters,
            "require_return_statement": cfg.require_return_statement,
            "max_xlcost_families": cfg.max_xlcost_families,
            "max_xlcost_variants_per_lang": cfg.max_xlcost_variants_per_lang,
            "near_clone_threshold": near_clone_threshold,
        },
        "sources": {
            "expanded_v2": v2_stats,
            "humaneval_x": hx_stats,
            "xlcost_program_level": xl_stats,
        },
        "duplicate_and_near_clone_counts": dup_info["counts"],
    }
    _write_json(output_dir / "quality_filter_report.json", quality_report)
    _write_json(output_dir / "split_manifest.json", split_info)

    # Validate using core codematch.dataset.validate_dataset AND 7-way v3 leakage audit
    counts_block = {
        "functions": len(functions),
        "queries": len(queries),
        "qrels": len(qrels),
    }
    _write_json(
        output_dir / "manifest.json",
        {
            "dataset_id": DATASET_V3_ID,
            "dataset_revision": DATASET_V3_REVISION,
            "schema_version": "1.0",
            "counts": counts_block,
            "splits": split_info["split_function_counts"],
            "languages": dict(sorted(Counter(fn.language for fn in functions).items())),
            "artifacts": {
                "corpus.jsonl": sha256_file(output_dir / "corpus.jsonl"),
                "queries.jsonl": sha256_file(output_dir / "queries.jsonl"),
                "qrels.jsonl": sha256_file(output_dir / "qrels.jsonl"),
            },
        },
    )

    core_report = validate_dataset(output_dir)
    if not core_report.valid:
        raise RuntimeError(f"expanded_v3 failed core validate_dataset: {core_report.errors[:10]}")

    leakage_audit = audit_v3_split_leakage(
        functions,
        queries,
        near_clone_cluster_of=near_clone_of,
    )
    if not leakage_audit["zero_leakage"]:
        raise RuntimeError(f"expanded_v3 split leakage detected: {leakage_audit['counts']}")

    lang_counts = dict(sorted(Counter(fn.language for fn in functions).items()))
    source_counts = dict(sorted(Counter(str(fn.metadata["source_dataset"]) for fn in functions).items()))
    license_counts = dict(sorted(Counter(str(fn.source.license_spdx) for fn in functions).items()))
    tier_counts = dict(sorted(Counter(str(fn.metadata["license_tier"]) for fn in functions).items()))
    exec_counts = dict(sorted(Counter(str(fn.metadata["execution_eligibility"]) for fn in functions).items()))

    artifact_names = (
        "corpus.jsonl",
        "queries.jsonl",
        "qrels.jsonl",
        "function_families.jsonl",
        "source_manifest.jsonl",
        "quarantine.jsonl",
        "quality_filter_report.json",
        "split_manifest.json",
        "manifest.json",
    )
    artifact_hashes = {name: sha256_file(output_dir / name) for name in artifact_names}

    dataset_manifest = {
        "dataset_id": DATASET_V3_ID,
        "dataset_revision": DATASET_V3_REVISION,
        "schema_version": DATASET_V3_SCHEMA_VERSION,
        "seed": seed,
        "supported_languages": sorted(SUPPORTED_LANGUAGES),
        "counts": {
            **counts_block,
            "families": len(family_rows),
            "multilingual_families": sum(1 for f in family_rows if f["is_multilingual"]),
            "quarantined_functions": len(carried_quarantine),
        },
        "language_counts": lang_counts,
        "source_counts": source_counts,
        "license_counts": license_counts,
        "license_tier_counts": tier_counts,
        "execution_eligibility_counts": exec_counts,
        "split_function_counts": split_info["split_function_counts"],
        "split_family_counts": split_info["split_family_counts"],
        "language_by_split": split_info["language_by_split"],
        "source_by_split": split_info["source_by_split"],
        "duplicate_and_near_clone_counts": dup_info["counts"],
        "leakage_audit_counts": leakage_audit["counts"],
        "zero_leakage": leakage_audit["zero_leakage"],
        "artifact_sha256": artifact_hashes,
    }
    _write_json(output_dir / "dataset_manifest.json", dataset_manifest)
    return {
        "dataset_dir": str(output_dir.as_posix()),
        "dataset_manifest": dataset_manifest,
        "duplicate_info": dup_info,
        "leakage_audit": leakage_audit,
        "quality_report": quality_report,
    }
