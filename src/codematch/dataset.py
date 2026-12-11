"""Versioned records, JSONL I/O, and validation for retrieval datasets."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence


SCHEMA_VERSION = "1.0"
VALID_LABELS = frozenset(
    {"equivalent", "functionally_related", "non_equivalent", "unknown"}
)
LABEL_RELEVANCE: dict[str, int | None] = {
    "equivalent": 2,
    "functionally_related": 1,
    "non_equivalent": 0,
    "unknown": None,
}
VALID_SPLITS = frozenset({"train", "dev", "test", "sanity"})
VALID_SOURCE_KINDS = frozenset({"experiment", "core", "personal", "adaptive"})


class DatasetValidationError(ValueError):
    """Raised when records or a complete dataset violate their contract."""


class JSONLFormatError(DatasetValidationError):
    """Raised for malformed or non-object JSONL rows."""


def source_sha256(source_code: str) -> str:
    return hashlib.sha256(source_code.encode("utf-8")).hexdigest()


def _require_text(data: Mapping[str, Any], field_name: str) -> str:
    value = data.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise DatasetValidationError(f"{field_name!r} must be a non-empty string")
    return value


def _optional_text(data: Mapping[str, Any], field_name: str) -> str | None:
    value = data.get(field_name)
    if value is not None and not isinstance(value, str):
        raise DatasetValidationError(f"{field_name!r} must be a string or null")
    return value


def _require_mapping(data: Mapping[str, Any], field_name: str) -> Mapping[str, Any]:
    value = data.get(field_name)
    if not isinstance(value, Mapping):
        raise DatasetValidationError(f"{field_name!r} must be an object")
    return value


@dataclass(frozen=True)
class ParameterRecord:
    name: str
    position: int
    annotation: str | None = None
    default: str | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise DatasetValidationError("parameter name must not be empty")
        if self.position < 0:
            raise DatasetValidationError("parameter position must be non-negative")

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "position": self.position,
            "annotation": self.annotation,
            "default": self.default,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ParameterRecord":
        name = _require_text(data, "name")
        position = data.get("position")
        if not isinstance(position, int) or isinstance(position, bool):
            raise DatasetValidationError("parameter 'position' must be an integer")
        return cls(
            name=name,
            position=position,
            annotation=_optional_text(data, "annotation"),
            default=_optional_text(data, "default"),
        )


@dataclass(frozen=True)
class SourceReference:
    kind: str
    dataset: str
    path: str
    start_line: int
    end_line: int
    revision: str | None = None
    license_spdx: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in VALID_SOURCE_KINDS:
            raise DatasetValidationError(f"invalid source kind: {self.kind!r}")
        if not self.dataset.strip() or not self.path.strip():
            raise DatasetValidationError("source dataset and path must not be empty")
        if self.start_line < 1 or self.end_line < self.start_line:
            raise DatasetValidationError("source line range is invalid")

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "dataset": self.dataset,
            "path": self.path,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "revision": self.revision,
            "license_spdx": self.license_spdx,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SourceReference":
        start_line, end_line = data.get("start_line"), data.get("end_line")
        if not isinstance(start_line, int) or isinstance(start_line, bool):
            raise DatasetValidationError("source 'start_line' must be an integer")
        if not isinstance(end_line, int) or isinstance(end_line, bool):
            raise DatasetValidationError("source 'end_line' must be an integer")
        return cls(
            kind=_require_text(data, "kind"),
            dataset=_require_text(data, "dataset"),
            path=_require_text(data, "path"),
            start_line=start_line,
            end_line=end_line,
            revision=_optional_text(data, "revision"),
            license_spdx=_optional_text(data, "license_spdx"),
        )


@dataclass(frozen=True)
class FunctionRecord:
    function_id: str
    language: str
    name: str
    qualified_name: str
    source_code: str
    parameters: tuple[ParameterRecord, ...]
    source: SourceReference
    split: str
    family_id: str
    content_sha256: str
    duplicate_group_id: str | None = None
    input_contract: str | None = None
    output_contract: str | None = None
    assumptions: str | None = None
    side_effects: tuple[str, ...] = ()
    exception_behavior: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION:
            raise DatasetValidationError(
                f"unsupported schema_version: {self.schema_version!r}"
            )
        for label, value in (
            ("function_id", self.function_id),
            ("language", self.language),
            ("name", self.name),
            ("qualified_name", self.qualified_name),
            ("source_code", self.source_code),
            ("family_id", self.family_id),
        ):
            if not value.strip():
                raise DatasetValidationError(f"{label!r} must not be empty")
        if self.split not in VALID_SPLITS:
            raise DatasetValidationError(f"invalid split: {self.split!r}")
        expected_hash = source_sha256(self.source_code)
        if self.content_sha256 != expected_hash:
            raise DatasetValidationError("content_sha256 does not match source_code")
        positions = [parameter.position for parameter in self.parameters]
        if positions != list(range(len(self.parameters))):
            raise DatasetValidationError("parameter positions must be contiguous from zero")
        names = [parameter.name for parameter in self.parameters]
        if len(names) != len(set(names)):
            raise DatasetValidationError("parameter names must be unique")
        if any(not isinstance(item, str) or not item.strip() for item in self.side_effects):
            raise DatasetValidationError("side_effects must contain non-empty strings")

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "function_id": self.function_id,
            "language": self.language,
            "name": self.name,
            "qualified_name": self.qualified_name,
            "source_code": self.source_code,
            "parameters": [parameter.to_dict() for parameter in self.parameters],
            "source": self.source.to_dict(),
            "split": self.split,
            "family_id": self.family_id,
            "duplicate_group_id": self.duplicate_group_id,
            "content_sha256": self.content_sha256,
            "input_contract": self.input_contract,
            "output_contract": self.output_contract,
            "assumptions": self.assumptions,
            "side_effects": list(self.side_effects),
            "exception_behavior": self.exception_behavior,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "FunctionRecord":
        raw_parameters = data.get("parameters")
        if not isinstance(raw_parameters, list):
            raise DatasetValidationError("'parameters' must be an array")
        if not isinstance(data.get("metadata"), Mapping):
            raise DatasetValidationError("'metadata' must be an object")
        raw_side_effects = data.get("side_effects", [])
        if not isinstance(raw_side_effects, list):
            raise DatasetValidationError("'side_effects' must be an array")
        return cls(
            schema_version=_require_text(data, "schema_version"),
            function_id=_require_text(data, "function_id"),
            language=_require_text(data, "language"),
            name=_require_text(data, "name"),
            qualified_name=_require_text(data, "qualified_name"),
            source_code=_require_text(data, "source_code"),
            parameters=tuple(ParameterRecord.from_dict(item) for item in raw_parameters),
            source=SourceReference.from_dict(_require_mapping(data, "source")),
            split=_require_text(data, "split"),
            family_id=_require_text(data, "family_id"),
            duplicate_group_id=_optional_text(data, "duplicate_group_id"),
            content_sha256=_require_text(data, "content_sha256"),
            input_contract=_optional_text(data, "input_contract"),
            output_contract=_optional_text(data, "output_contract"),
            assumptions=_optional_text(data, "assumptions"),
            side_effects=tuple(raw_side_effects),
            exception_behavior=_optional_text(data, "exception_behavior"),
            metadata=dict(data["metadata"]),
        )


@dataclass(frozen=True)
class QueryRecord:
    query_id: str
    function_id: str
    split: str
    family_id: str
    metadata: Mapping[str, Any] = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION:
            raise DatasetValidationError(
                f"unsupported schema_version: {self.schema_version!r}"
            )
        if not self.query_id.strip() or not self.function_id.strip() or not self.family_id.strip():
            raise DatasetValidationError("query ID, function ID, and family ID are required")
        if self.split not in VALID_SPLITS:
            raise DatasetValidationError(f"invalid split: {self.split!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "query_id": self.query_id,
            "function_id": self.function_id,
            "split": self.split,
            "family_id": self.family_id,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "QueryRecord":
        if not isinstance(data.get("metadata"), Mapping):
            raise DatasetValidationError("'metadata' must be an object")
        return cls(
            schema_version=_require_text(data, "schema_version"),
            query_id=_require_text(data, "query_id"),
            function_id=_require_text(data, "function_id"),
            split=_require_text(data, "split"),
            family_id=_require_text(data, "family_id"),
            metadata=dict(data["metadata"]),
        )


@dataclass(frozen=True)
class QrelRecord:
    qrel_id: str
    query_id: str
    corpus_id: str
    label: str
    assumptions: str
    relevance: int | None
    legacy_label: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION:
            raise DatasetValidationError(
                f"unsupported schema_version: {self.schema_version!r}"
            )
        for label, value in (
            ("qrel_id", self.qrel_id),
            ("query_id", self.query_id),
            ("corpus_id", self.corpus_id),
            ("assumptions", self.assumptions),
        ):
            if not value.strip():
                raise DatasetValidationError(f"{label!r} must not be empty")
        if self.label not in VALID_LABELS:
            raise DatasetValidationError(f"invalid qrel label: {self.label!r}")
        if self.relevance != LABEL_RELEVANCE[self.label]:
            raise DatasetValidationError(
                f"relevance {self.relevance!r} is inconsistent with label {self.label!r}"
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "qrel_id": self.qrel_id,
            "query_id": self.query_id,
            "corpus_id": self.corpus_id,
            "label": self.label,
            "relevance": self.relevance,
            "assumptions": self.assumptions,
            "legacy_label": self.legacy_label,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "QrelRecord":
        if not isinstance(data.get("metadata"), Mapping):
            raise DatasetValidationError("'metadata' must be an object")
        relevance = data.get("relevance")
        if relevance is not None and (
            not isinstance(relevance, int) or isinstance(relevance, bool)
        ):
            raise DatasetValidationError("'relevance' must be an integer or null")
        return cls(
            schema_version=_require_text(data, "schema_version"),
            qrel_id=_require_text(data, "qrel_id"),
            query_id=_require_text(data, "query_id"),
            corpus_id=_require_text(data, "corpus_id"),
            label=_require_text(data, "label"),
            relevance=relevance,
            assumptions=_require_text(data, "assumptions"),
            legacy_label=_optional_text(data, "legacy_label"),
            metadata=dict(data["metadata"]),
        )


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    file: str | None = None
    line: int | None = None

    def __str__(self) -> str:
        location = ""
        if self.file:
            location = self.file
            if self.line is not None:
                location += f":{self.line}"
            location += ": "
        return f"{location}[{self.code}] {self.message}"


@dataclass
class ValidationReport:
    errors: list[ValidationIssue] = field(default_factory=list)
    warnings: list[ValidationIssue] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def valid(self) -> bool:
        return not self.errors

    def raise_for_errors(self) -> None:
        if self.errors:
            details = "\n".join(str(issue) for issue in self.errors)
            raise DatasetValidationError(f"dataset validation failed:\n{details}")


def read_jsonl(path: Path) -> list[tuple[int, dict[str, Any]]]:
    """Read strict JSONL and retain one-based line numbers."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise JSONLFormatError(f"missing JSONL file: {path}") from exc
    rows: list[tuple[int, dict[str, Any]]] = []
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            raise JSONLFormatError(f"{path}:{line_number}: blank JSONL row")
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise JSONLFormatError(
                f"{path}:{line_number}: invalid JSON: {exc.msg}"
            ) from exc
        if not isinstance(value, dict):
            raise JSONLFormatError(f"{path}:{line_number}: JSONL row must be an object")
        rows.append((line_number, value))
    return rows


def write_jsonl(path: Path, records: Iterable[Mapping[str, Any]]) -> None:
    """Write deterministic UTF-8 JSONL using an atomic replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(dict(record), ensure_ascii=False, sort_keys=True) for record in records]
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    temporary.replace(path)


def _find_cross_split_groups(
    records: Iterable[FunctionRecord], attribute: str
) -> list[tuple[str, tuple[str, ...], tuple[str, ...]]]:
    groups: dict[str, list[FunctionRecord]] = {}
    for record in records:
        value = getattr(record, attribute)
        if value:
            groups.setdefault(value, []).append(record)
    leaked: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = []
    for value, members in groups.items():
        splits = tuple(sorted({member.split for member in members}))
        if len(splits) > 1:
            leaked.append(
                (value, splits, tuple(sorted(member.function_id for member in members)))
            )
    return leaked


def detect_split_leakage(records: Iterable[FunctionRecord]) -> list[ValidationIssue]:
    """Find exact, declared duplicate, or family groups crossing dataset splits."""
    materialized = tuple(records)
    issues: list[ValidationIssue] = []
    checks = (
        ("content_sha256", "exact_duplicate_split_leakage"),
        ("duplicate_group_id", "duplicate_group_split_leakage"),
        ("family_id", "family_split_leakage"),
    )
    for attribute, code in checks:
        for value, splits, function_ids in _find_cross_split_groups(materialized, attribute):
            issues.append(
                ValidationIssue(
                    code=code,
                    message=(
                        f"{attribute}={value!r} crosses splits {list(splits)!r}: "
                        f"{list(function_ids)!r}"
                    ),
                )
            )
    return issues


def _parse_rows(
    rows: list[tuple[int, dict[str, Any]]],
    record_type: type[FunctionRecord] | type[QueryRecord] | type[QrelRecord],
    path: Path,
    report: ValidationReport,
) -> list[FunctionRecord] | list[QueryRecord] | list[QrelRecord]:
    parsed: list[Any] = []
    for line_number, data in rows:
        try:
            parsed.append(record_type.from_dict(data))
        except (DatasetValidationError, TypeError, KeyError) as exc:
            report.errors.append(
                ValidationIssue(
                    code="invalid_record",
                    message=str(exc),
                    file=path.name,
                    line=line_number,
                )
            )
    return parsed


def _duplicate_ids(
    records: Iterable[Any], attribute: str, file_name: str, report: ValidationReport
) -> None:
    seen: set[str] = set()
    for record in records:
        value = getattr(record, attribute)
        if value in seen:
            report.errors.append(
                ValidationIssue(
                    code="duplicate_id",
                    message=f"duplicate {attribute}: {value!r}",
                    file=file_name,
                )
            )
        seen.add(value)


def validate_dataset(dataset_dir: Path) -> ValidationReport:
    """Validate corpus/query/qrel schema, references, IDs, and split isolation."""
    report = ValidationReport()
    paths = {
        "corpus": dataset_dir / "corpus.jsonl",
        "queries": dataset_dir / "queries.jsonl",
        "qrels": dataset_dir / "qrels.jsonl",
    }
    raw_rows: dict[str, list[tuple[int, dict[str, Any]]]] = {}
    for name, path in paths.items():
        try:
            raw_rows[name] = read_jsonl(path)
        except JSONLFormatError as exc:
            report.errors.append(
                ValidationIssue(code="invalid_jsonl", message=str(exc), file=path.name)
            )
            raw_rows[name] = []

    functions = list(
        _parse_rows(raw_rows["corpus"], FunctionRecord, paths["corpus"], report)
    )
    queries = list(
        _parse_rows(raw_rows["queries"], QueryRecord, paths["queries"], report)
    )
    qrels = list(_parse_rows(raw_rows["qrels"], QrelRecord, paths["qrels"], report))

    report.counts = {
        "functions": len(functions),
        "queries": len(queries),
        "qrels": len(qrels),
        "unknown_qrels": sum(qrel.label == "unknown" for qrel in qrels),
    }
    if not functions:
        report.errors.append(
            ValidationIssue("empty_corpus", "corpus must contain at least one valid function")
        )
    if not queries:
        report.errors.append(
            ValidationIssue("empty_queries", "queries must contain at least one valid query")
        )
    if not qrels:
        report.errors.append(
            ValidationIssue("empty_qrels", "qrels must contain at least one valid judgement")
        )

    _duplicate_ids(functions, "function_id", paths["corpus"].name, report)
    _duplicate_ids(queries, "query_id", paths["queries"].name, report)
    _duplicate_ids(qrels, "qrel_id", paths["qrels"].name, report)

    function_by_id = {record.function_id: record for record in functions}
    query_by_id = {record.query_id: record for record in queries}
    seen_pairs: set[tuple[str, str]] = set()
    for query in queries:
        function = function_by_id.get(query.function_id)
        if function is None:
            report.errors.append(
                ValidationIssue(
                    "missing_function_reference",
                    f"query {query.query_id!r} references missing function {query.function_id!r}",
                    paths["queries"].name,
                )
            )
        elif query.family_id != function.family_id or query.split != function.split:
            report.errors.append(
                ValidationIssue(
                    "inconsistent_query_metadata",
                    f"query {query.query_id!r} family/split differs from its function",
                    paths["queries"].name,
                )
            )

    for qrel in qrels:
        query = query_by_id.get(qrel.query_id)
        corpus_function = function_by_id.get(qrel.corpus_id)
        if query is None:
            report.errors.append(
                ValidationIssue(
                    "missing_query_reference",
                    f"qrel {qrel.qrel_id!r} references missing query {qrel.query_id!r}",
                    paths["qrels"].name,
                )
            )
        if corpus_function is None:
            report.errors.append(
                ValidationIssue(
                    "missing_corpus_reference",
                    f"qrel {qrel.qrel_id!r} references missing corpus ID {qrel.corpus_id!r}",
                    paths["qrels"].name,
                )
            )
        if query is not None and query.function_id == qrel.corpus_id:
            report.errors.append(
                ValidationIssue(
                    "self_qrel",
                    f"qrel {qrel.qrel_id!r} compares a function with itself",
                    paths["qrels"].name,
                )
            )
        pair = (qrel.query_id, qrel.corpus_id)
        if pair in seen_pairs:
            report.errors.append(
                ValidationIssue(
                    "duplicate_qrel_pair",
                    f"duplicate query/corpus judgement: {pair!r}",
                    paths["qrels"].name,
                )
            )
        seen_pairs.add(pair)

    report.errors.extend(detect_split_leakage(functions))

    manifest_path = dataset_dir / "manifest.json"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if not isinstance(manifest, dict):
                raise ValueError("manifest root must be an object")
        except (json.JSONDecodeError, ValueError) as exc:
            report.errors.append(
                ValidationIssue(
                    "invalid_manifest", str(exc), file=manifest_path.name
                )
            )
        else:
            manifest_counts = manifest.get("counts")
            expected_counts = {
                "functions": len(functions),
                "queries": len(queries),
                "qrels": len(qrels),
            }
            if manifest_counts != expected_counts:
                report.errors.append(
                    ValidationIssue(
                        "manifest_count_mismatch",
                        f"manifest counts {manifest_counts!r} != {expected_counts!r}",
                        file=manifest_path.name,
                    )
                )
            artifact_hashes = manifest.get("artifacts")
            if not isinstance(artifact_hashes, dict):
                report.errors.append(
                    ValidationIssue(
                        "invalid_manifest_artifacts",
                        "manifest 'artifacts' must be an object",
                        file=manifest_path.name,
                    )
                )
            else:
                for artifact_name in ("corpus.jsonl", "queries.jsonl", "qrels.jsonl"):
                    expected_hash = artifact_hashes.get(artifact_name)
                    actual_hash = hashlib.sha256(
                        (dataset_dir / artifact_name).read_bytes()
                    ).hexdigest()
                    if expected_hash != actual_hash:
                        report.errors.append(
                            ValidationIssue(
                                "artifact_hash_mismatch",
                                f"{artifact_name} hash does not match manifest",
                                file=manifest_path.name,
                            )
                        )

    hash_groups: dict[str, list[str]] = {}
    for function in functions:
        hash_groups.setdefault(function.content_sha256, []).append(function.function_id)
    for content_hash, ids in hash_groups.items():
        if len(ids) > 1:
            report.warnings.append(
                ValidationIssue(
                    "duplicate_content_same_split",
                    f"identical source hash {content_hash!r}: {sorted(ids)!r}",
                )
            )
    return report


def load_validated_dataset(
    dataset_dir: Path,
) -> tuple[list[FunctionRecord], list[QueryRecord], list[QrelRecord]]:
    report = validate_dataset(dataset_dir)
    report.raise_for_errors()
    functions = [FunctionRecord.from_dict(row) for _, row in read_jsonl(dataset_dir / "corpus.jsonl")]
    queries = [QueryRecord.from_dict(row) for _, row in read_jsonl(dataset_dir / "queries.jsonl")]
    qrels = [QrelRecord.from_dict(row) for _, row in read_jsonl(dataset_dir / "qrels.jsonl")]
    return functions, queries, qrels


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a CodeMatch retrieval dataset")
    parser.add_argument("dataset_dir", type=Path)
    args = parser.parse_args(argv)
    report = validate_dataset(args.dataset_dir)
    for issue in report.warnings:
        print(f"WARNING {issue}")
    for issue in report.errors:
        print(f"ERROR {issue}")
    print(json.dumps(report.counts, ensure_ascii=False, sort_keys=True))
    print("VALID" if report.valid else "INVALID")
    return 0 if report.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
