"""Build Experiment 02 retrieval records from the immutable Experiment 01 fixtures."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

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
from .extractor import extract_features
from .parser import parse_file


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT_01 = ROOT / "datasets" / "experiment_01"
EXPERIMENT_02 = ROOT / "datasets" / "experiment_02"

LEGACY_LABEL_MAP = {
    "equivalent": "equivalent",
    "similar_but_not_equivalent": "functionally_related",
    "different": "non_equivalent",
}

FAMILY_BY_FUNCTION = {
    "sum_builtin": "aggregation.sum",
    "sum_builtin_copy": "aggregation.sum",
    "sum_builtin_renamed": "aggregation.sum",
    "total_values": "aggregation.sum",
    "sum_loop": "aggregation.sum",
    "add": "arithmetic.binary",
    "add_renamed": "arithmetic.binary",
    "subtract": "arithmetic.binary",
    "multiply": "arithmetic.binary",
    "linear_search": "search.membership",
    "linear_search_while": "search.membership",
    "contains_value": "search.membership",
    "max_builtin": "aggregation.max",
    "max_loop": "aggregation.max",
    "absolute_branch": "numeric.absolute",
    "absolute_expression": "numeric.absolute",
    "first_or_none": "collection.first",
    "is_even": "numeric.parity",
    "factorial": "numeric.factorial",
    "greet": "string.greeting",
}

DUPLICATE_GROUP_BY_FUNCTION = {
    "sum_builtin": "near_duplicate.sum_builtin_call",
    "sum_builtin_copy": "near_duplicate.sum_builtin_call",
    "sum_builtin_renamed": "near_duplicate.sum_builtin_call",
    "total_values": "near_duplicate.sum_builtin_call",
    "add": "near_duplicate.add_expression",
    "add_renamed": "near_duplicate.add_expression",
}


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def function_id(identifier: str) -> str:
    return f"exp01:python:functions.py:{identifier}"


def query_id(identifier: str) -> str:
    return f"exp02:q:{identifier}"


def build_records() -> tuple[list[FunctionRecord], list[QueryRecord], list[QrelRecord]]:
    source_path = EXPERIMENT_01 / "functions.py"
    pairs_path = EXPERIMENT_01 / "pairs.json"
    parsed = parse_file(str(source_path))
    pairs: list[dict[str, Any]] = json.loads(pairs_path.read_text(encoding="utf-8"))

    missing_families = {
        function.identifier for function in parsed.functions
    } - FAMILY_BY_FUNCTION.keys()
    if missing_families:
        raise ValueError(f"functions without family IDs: {sorted(missing_families)!r}")

    functions: list[FunctionRecord] = []
    for function in parsed.functions:
        functions.append(
            FunctionRecord(
                function_id=function_id(function.identifier),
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
                    dataset="experiment_01",
                    path="datasets/experiment_01/functions.py",
                    start_line=function.node.start_point.row + 1,
                    end_line=function.node.end_point.row + 1,
                    revision="experiment_01_v1",
                    license_spdx=None,
                ),
                split="sanity",
                family_id=FAMILY_BY_FUNCTION[function.identifier],
                duplicate_group_id=DUPLICATE_GROUP_BY_FUNCTION.get(function.identifier),
                content_sha256=source_sha256(function.source),
                metadata={
                    "origin_experiment": "experiment_01",
                    "legacy_identifier": function.identifier,
                    "features": extract_features(function),
                },
            )
        )

    identifiers = {function.identifier for function in parsed.functions}
    pair_names = {pair[side] for pair in pairs for side in ("a", "b")}
    missing = pair_names - identifiers
    if missing:
        raise ValueError(f"pairs reference missing Experiment 01 functions: {sorted(missing)!r}")

    query_names = list(dict.fromkeys(pair["a"] for pair in pairs))
    pair_count_by_query = {
        name: sum(pair["a"] == name for pair in pairs) for name in query_names
    }
    queries = [
        QueryRecord(
            query_id=query_id(name),
            function_id=function_id(name),
            split="sanity",
            family_id=FAMILY_BY_FUNCTION[name],
            metadata={
                "origin_experiment": "experiment_01",
                "legacy_identifier": name,
                "judged_candidate_count": pair_count_by_query[name],
            },
        )
        for name in query_names
    ]

    qrels: list[QrelRecord] = []
    for index, pair in enumerate(pairs, 1):
        legacy_label = pair["expected"]
        try:
            label = LEGACY_LABEL_MAP[legacy_label]
        except KeyError as exc:
            raise ValueError(f"unsupported Experiment 01 label: {legacy_label!r}") from exc
        qrels.append(
            QrelRecord(
                qrel_id=f"exp02:qrel:{index:03d}",
                query_id=query_id(pair["a"]),
                corpus_id=function_id(pair["b"]),
                label=label,
                relevance=LABEL_RELEVANCE[label],
                assumptions=pair["assumptions"],
                legacy_label=legacy_label,
                metadata={
                    "origin_experiment": "experiment_01",
                    "legacy_pair": [pair["a"], pair["b"]],
                    "label_mapping": f"{legacy_label}->{label}",
                },
            )
        )
    return functions, queries, qrels


def build_dataset(output_dir: Path = EXPERIMENT_02) -> dict[str, Any]:
    functions, queries, qrels = build_records()
    write_jsonl(output_dir / "corpus.jsonl", (record.to_dict() for record in functions))
    write_jsonl(output_dir / "queries.jsonl", (record.to_dict() for record in queries))
    write_jsonl(output_dir / "qrels.jsonl", (record.to_dict() for record in qrels))

    manifest = {
        "dataset_id": "codematch_experiment_02_sanity_v1",
        "schema_version": "1.0",
        "split": "sanity",
        "source_experiment": "experiment_01",
        "source_files": {
            "datasets/experiment_01/functions.py": _file_sha256(EXPERIMENT_01 / "functions.py"),
            "datasets/experiment_01/pairs.json": _file_sha256(EXPERIMENT_01 / "pairs.json"),
        },
        "artifacts": {
            "corpus.jsonl": _file_sha256(output_dir / "corpus.jsonl"),
            "queries.jsonl": _file_sha256(output_dir / "queries.jsonl"),
            "qrels.jsonl": _file_sha256(output_dir / "qrels.jsonl"),
        },
        "counts": {
            "functions": len(functions),
            "queries": len(queries),
            "qrels": len(qrels),
        },
        "legacy_label_mapping": LEGACY_LABEL_MAP,
        "unknown_policy": (
            "Explicit unknown and unjudged candidates are excluded from judged-only "
            "sanity metrics; they are not negative examples."
        ),
        "split_policy": (
            "Imported records are diagnostic sanity data. Future train/dev/test "
            "splits must keep content hashes, duplicate groups, and family IDs intact."
        ),
        "generated_by": "python -m codematch.experiment02_data",
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    report = validate_dataset(output_dir)
    report.raise_for_errors()
    return manifest


def main() -> None:
    manifest = build_dataset()
    print(json.dumps(manifest["counts"], ensure_ascii=False, sort_keys=True))
    print(f"Dataset: {EXPERIMENT_02}")


if __name__ == "__main__":
    main()
