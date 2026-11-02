"""Build the deterministic 120-function Experiment 02 expanded benchmark."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Sequence

from .dataset import (
    LABEL_RELEVANCE,
    FunctionRecord,
    ParameterRecord,
    QrelRecord,
    QueryRecord,
    SourceReference,
    source_sha256,
    validate_dataset,
    write_jsonl,
)
from .expanded_specs import FAMILIES, all_sources
from .extractor import extract_features
from .parser import parse_python


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "datasets" / "experiment_02" / "expanded_v1"
DATASET_ID = "codematch_experiment_02_expanded_v1"
SOURCE_REVISION = "expanded_v1"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _function_id(name: str) -> str:
    return f"exp02x:python:{name}"


def _query_id(family_id: str) -> str:
    return "exp02x:q:" + family_id.replace(".", ":")


def _source_index() -> dict[str, tuple[Any, str, int]]:
    result: dict[str, tuple[Any, str, int]] = {}
    for family in FAMILIES:
        for role_index, source in enumerate(family.equivalent_sources):
            function = parse_python(source).functions[0]
            result[function.name] = (family, f"equivalent_{role_index + 1}", role_index)
        for hard_index, variant in enumerate(family.hard_variants):
            function = parse_python(variant.source).functions[0]
            result[function.name] = (family, f"hard_negative_{hard_index + 1}", hard_index)
    if len(result) != 120:
        raise ValueError("expanded function names must be globally unique")
    return result


def _write_source_module(output_dir: Path) -> Path:
    path = output_dir / "functions.py"
    header = (
        '"""Generated, deterministic benchmark functions for Experiment 02.\n\n'
        "Do not hand-edit this file; regenerate it with\n"
        "python -m codematch.expanded_benchmark.\n"
        '"""\n\n'
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + "\n".join(all_sources()), encoding="utf-8")
    return path


def build_records(
    output_dir: Path,
) -> tuple[list[FunctionRecord], list[QueryRecord], list[QrelRecord], list[dict[str, Any]]]:
    source_path = _write_source_module(output_dir)
    parsed = parse_python(source_path.read_text(encoding="utf-8"))
    specifications = _source_index()
    functions: list[FunctionRecord] = []
    contract_rows: list[dict[str, Any]] = []

    for function in parsed.functions:
        family, role, role_index = specifications[function.name]
        is_equivalent = role.startswith("equivalent")
        hard = None if is_equivalent else family.hard_variants[role_index]
        function_id = _function_id(function.name)
        side_effects = (
            ("mutates the first list argument in place",)
            if hard is not None and hard.mismatch_type == "side_effect"
            else ()
        )
        functions.append(
            FunctionRecord(
                function_id=function_id,
                language="python",
                name=function.name,
                qualified_name=function.identifier,
                source_code=function.source,
                parameters=tuple(
                    ParameterRecord(name=name, position=index)
                    for index, name in enumerate(function.parameters)
                ),
                source=SourceReference(
                    kind="experiment",
                    dataset=DATASET_ID,
                    path="datasets/experiment_02/expanded_v1/functions.py",
                    start_line=function.node.start_point.row + 1,
                    end_line=function.node.end_point.row + 1,
                    revision=SOURCE_REVISION,
                    license_spdx="LicenseRef-CodeMatch-Research-Fixture",
                ),
                split=family.split,
                family_id=family.family_id,
                duplicate_group_id=(
                    f"equivalence_group:{family.family_id}" if is_equivalent else None
                ),
                content_sha256=source_sha256(function.source),
                input_contract=family.input_contract,
                output_contract=(family.output_contract if is_equivalent else hard.explanation),
                assumptions=family.assumptions,
                side_effects=side_effects,
                exception_behavior=(
                    family.exception_behavior
                    if is_equivalent
                    else "Intentionally differs from the family contract on its counterexample."
                ),
                metadata={
                    "category": family.category,
                    "role": role,
                    "trusted_local_fixture": True,
                    "features": extract_features(function),
                    "mismatch_type": None if hard is None else hard.mismatch_type,
                },
            )
        )
        contract_rows.append(
            {
                "schema_version": "1.0",
                "function_id": function_id,
                "family_id": family.family_id,
                "role": role,
                "cases": list(family.equivalent_cases) if is_equivalent else [dict(hard.counterexample)],
                "case_policy": (
                    "assert_expected_outcome" if is_equivalent else "assert_counterexample_differs_from_query"
                ),
            }
        )

    by_family: dict[str, list[FunctionRecord]] = {}
    for function in functions:
        by_family.setdefault(function.family_id, []).append(function)

    queries: list[QueryRecord] = []
    for family in FAMILIES:
        members = by_family[family.family_id]
        base = next(item for item in members if item.metadata["role"] == "equivalent_1")
        queries.append(
            QueryRecord(
                query_id=_query_id(family.family_id),
                function_id=base.function_id,
                split=family.split,
                family_id=family.family_id,
                metadata={
                    "category": family.category,
                    "candidate_pool_size": len(functions) - 1,
                    "judgement_coverage": "complete_except_self",
                },
            )
        )

    functions_by_id = {item.function_id: item for item in functions}
    family_by_id = {family.family_id: family for family in FAMILIES}
    qrels: list[QrelRecord] = []
    qrel_index = 1
    for query in queries:
        query_function = functions_by_id[query.function_id]
        query_family = family_by_id[query.family_id]
        for candidate in functions:
            if candidate.function_id == query.function_id:
                continue
            hard_negative = False
            mismatch_type = None
            if candidate.family_id == query.family_id:
                if str(candidate.metadata["role"]).startswith("equivalent"):
                    label = "equivalent"
                    assumptions = (
                        f"Equivalent only under this declared domain: {query_family.input_contract} "
                        f"{query_family.assumptions} {query_family.exception_behavior}"
                    )
                    evidence_type = "shared_contract_and_controlled_cases"
                else:
                    label = "functionally_related"
                    hard_negative = True
                    mismatch_type = str(candidate.metadata["mismatch_type"])
                    hard_index = int(str(candidate.metadata["role"]).rsplit("_", 1)[1]) - 1
                    hard = query_family.hard_variants[hard_index]
                    assumptions = (
                        f"Not equivalent under the query contract. {hard.explanation}"
                    )
                    evidence_type = "explicit_counterexample"
            elif candidate.metadata["category"] == query_function.metadata["category"]:
                label = "functionally_related"
                assumptions = (
                    "Related by benchmark category, but different function contracts; "
                    "therefore not functionally equivalent."
                )
                evidence_type = "contract_difference"
            else:
                label = "non_equivalent"
                assumptions = (
                    "The declared input/output contracts and benchmark categories differ; "
                    "no equivalence claim is made."
                )
                evidence_type = "contract_and_category_difference"
            qrels.append(
                QrelRecord(
                    qrel_id=f"exp02x:qrel:{qrel_index:04d}",
                    query_id=query.query_id,
                    corpus_id=candidate.function_id,
                    label=label,
                    relevance=LABEL_RELEVANCE[label],
                    assumptions=assumptions,
                    metadata={
                        "evidence_type": evidence_type,
                        "hard_negative": hard_negative,
                        "mismatch_type": mismatch_type,
                        "query_category": query_function.metadata["category"],
                        "candidate_category": candidate.metadata["category"],
                    },
                )
            )
            qrel_index += 1

    return functions, queries, qrels, contract_rows


def build_dataset(output_dir: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    functions, queries, qrels, contract_rows = build_records(output_dir)
    write_jsonl(output_dir / "corpus.jsonl", (item.to_dict() for item in functions))
    write_jsonl(output_dir / "queries.jsonl", (item.to_dict() for item in queries))
    write_jsonl(output_dir / "qrels.jsonl", (item.to_dict() for item in qrels))
    write_jsonl(output_dir / "contract_cases.jsonl", contract_rows)

    split_counts = Counter(item.split for item in functions)
    label_counts = Counter(item.label for item in qrels)
    group_rows = []
    for family in FAMILIES:
        members = [item for item in functions if item.family_id == family.family_id]
        group_rows.append(
            {
                "family_id": family.family_id,
                "category": family.category,
                "split": family.split,
                "function_ids": [item.function_id for item in members],
                "content_sha256": [item.content_sha256 for item in members],
                "duplicate_group_ids": sorted(
                    {item.duplicate_group_id for item in members if item.duplicate_group_id}
                ),
            }
        )
    split_manifest = {
        "dataset_id": DATASET_ID,
        "policy": (
            "Family IDs, declared duplicate/equivalence groups, and exact content hashes "
            "must not cross train/dev/test boundaries."
        ),
        "allocation": "60 train / 30 dev / 30 test functions; group-wise 50/25/25",
        "groups": group_rows,
    }
    (output_dir / "split_manifest.json").write_text(
        json.dumps(split_manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    manifest = {
        "dataset_id": DATASET_ID,
        "schema_version": "1.0",
        "source_revision": SOURCE_REVISION,
        "counts": {
            "functions": len(functions),
            "queries": len(queries),
            "qrels": len(qrels),
        },
        "split_counts": dict(sorted(split_counts.items())),
        "label_counts": dict(sorted(label_counts.items())),
        "category_count": len({family.category for family in FAMILIES}),
        "family_count": len(FAMILIES),
        "candidate_pool": {
            "ranking": "full corpus except the query itself",
            "labelling": "complete for every query/candidate pair except self",
            "candidates_per_query": len(functions) - 1,
            "judgements_per_query": len(functions) - 1,
        },
        "artifacts": {
            name: _sha256(output_dir / name)
            for name in (
                "corpus.jsonl",
                "queries.jsonl",
                "qrels.jsonl",
                "contract_cases.jsonl",
                "functions.py",
                "split_manifest.json",
            )
        },
        "unknown_policy": (
            "Unknown is supported by the schema and excluded from every metric. "
            "This fully labelled version contains no unknown qrels."
        ),
        "generated_by": "python -m codematch.expanded_benchmark",
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    report = validate_dataset(output_dir)
    report.raise_for_errors()
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    manifest = build_dataset(args.output)
    print(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True))
    print(f"Dataset: {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
