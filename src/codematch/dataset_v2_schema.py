"""Schema, validation, and provenance contracts for Dataset v2 (expanded_v2).

Keeps full compatibility with ``codematch.dataset`` while adding structured
fields for semantic tasks, algorithm strategies, structured domain contracts,
source/license provenance, review status, and quarantine tracking.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from .dataset import (
    DatasetValidationError,
    FunctionRecord,
    ParameterRecord,
    QrelRecord,
    QueryRecord,
    SourceReference,
    read_jsonl,
    source_sha256,
    validate_dataset,
)


DATASET_V2_ID = "codematch_experiment_06b_expanded_v2"
DATASET_V2_REVISION = "expanded_v2"
DATASET_V2_SCHEMA_VERSION = "2.0"

VALID_V2_SOURCE_TYPES = frozenset(
    {
        "carried_from_expanded_v1",
        "controlled_synthetic",
        "verified_open_source",
    }
)

ALLOWED_LICENSES = frozenset(
    {
        "LicenseRef-CodeMatch-Research-Fixture",
        "LicenseRef-CodeMatch-Controlled-Synthetic",
        "MIT",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "Apache-2.0",
        "PSF-2.0",
        "ISC",
        "0BSD",
        "Unlicense",
    }
)

VALID_REVIEW_STATUSES = frozenset(
    {
        "unreviewed",
        "needs_additional_evidence",
        "formally_verified",
        "approved_human",
        "rejected",
        "quarantined",
    }
)

VALID_EXECUTION_ELIGIBILITIES = frozenset(
    {
        "eligible_verified_local_fixture",
        "blocked_unreviewed_external",
        "blocked_quarantined",
        "blocked_policy",
    }
)

VALID_RELATIONSHIP_TYPES = frozenset(
    {
        "strictly_equivalent_under_declared_contract",
        "functionally_related_not_equivalent",
        "behaviorally_different",
        "contract_incompatible",
        "insufficient_evidence",
    }
)

DOMAINS_20: tuple[str, ...] = (
    "numerical_operations",
    "searching",
    "sorting",
    "string_processing",
    "list_manipulation",
    "dictionary_operations",
    "set_operations",
    "filtering_and_aggregation",
    "sequence_transformations",
    "matrix_and_array_operations",
    "parsing_and_validation",
    "basic_graph_algorithms",
    "combinatorial_algorithms",
    "date_and_time_transformations",
    "data_cleaning",
    "text_normalization",
    "statistical_operations",
    "tree_traversal",
    "encoding_and_decoding",
    "utility_algorithms",
)


@dataclass(frozen=True)
class ContractSpec:
    domain_kind: str
    input_contract: str
    output_contract: str
    assumptions: str
    exception_contract: str
    mutation_contract: str = "Input arguments must not be mutated."
    is_finite_domain: bool = False
    finite_domain_inputs: tuple[tuple[Any, ...], ...] = ()

    def __post_init__(self) -> None:
        if not self.domain_kind.strip():
            raise DatasetValidationError("contract domain_kind must not be empty")
        for field_name in (
            "input_contract",
            "output_contract",
            "assumptions",
            "exception_contract",
            "mutation_contract",
        ):
            if not getattr(self, field_name).strip():
                raise DatasetValidationError(f"contract {field_name} must not be empty")
        if self.is_finite_domain and not self.finite_domain_inputs:
            raise DatasetValidationError("finite domain contract must specify finite_domain_inputs")

    def to_dict(self) -> dict[str, Any]:
        return {
            "domain_kind": self.domain_kind,
            "input_contract": self.input_contract,
            "output_contract": self.output_contract,
            "assumptions": self.assumptions,
            "exception_contract": self.exception_contract,
            "mutation_contract": self.mutation_contract,
            "is_finite_domain": self.is_finite_domain,
            "finite_domain_size": len(self.finite_domain_inputs) if self.is_finite_domain else None,
        }


@dataclass(frozen=True)
class ImplementationSpec:
    name: str
    source: str
    algorithm_strategy: str
    source_type: str = "controlled_synthetic"
    license_spdx: str = "LicenseRef-CodeMatch-Controlled-Synthetic"
    repository_provenance: Mapping[str, Any] = field(default_factory=dict)
    legacy_v1_function_id: str | None = None
    legacy_v1_family_id: str | None = None
    collision_note: str | None = None


@dataclass(frozen=True)
class HardNegativeSpec:
    name: str
    source: str
    semantic_task: str
    algorithm_strategy: str
    mismatch_type: str
    counterexample: Mapping[str, Any]
    explanation: str
    output_contract: str | None = None
    exception_contract: str | None = None
    mutation_contract: str | None = None
    source_type: str = "controlled_synthetic"
    license_spdx: str = "LicenseRef-CodeMatch-Controlled-Synthetic"
    repository_provenance: Mapping[str, Any] = field(default_factory=dict)
    legacy_v1_function_id: str | None = None
    legacy_v1_family_id: str | None = None
    collision_note: str | None = None
    quarantine_reason: str | None = None


@dataclass(frozen=True)
class FamilyV2Spec:
    family_id: str
    domain: str
    semantic_task: str
    contract: ContractSpec
    implementations: tuple[ImplementationSpec, ...]
    hard_negatives: tuple[HardNegativeSpec, ...]
    cases: tuple[Mapping[str, Any], ...]
    origin: str = "controlled_synthetic"

    def __post_init__(self) -> None:
        if self.domain not in DOMAINS_20:
            raise DatasetValidationError(f"invalid domain {self.domain!r} for {self.family_id}")
        if len(self.implementations) < 2:
            raise DatasetValidationError(f"family {self.family_id} must have >= 2 implementations")
        if len(self.hard_negatives) < 1:
            raise DatasetValidationError(f"family {self.family_id} must have >= 1 hard negative")
        if not self.cases:
            raise DatasetValidationError(f"family {self.family_id} must have contract cases")


def validate_license_spdx(license_spdx: str | None) -> tuple[bool, str]:
    """Validate license identifier against allowed research/OSI SPDX list."""
    if not license_spdx or not isinstance(license_spdx, str) or not license_spdx.strip():
        return False, "missing_license_spdx"
    if license_spdx not in ALLOWED_LICENSES:
        return False, f"unapproved_or_ambiguous_license:{license_spdx}"
    return True, "verified"


def validate_source_provenance(
    *,
    source_type: str,
    provenance: Mapping[str, Any],
    license_spdx: str | None,
    source_code: str,
    expected_sha256: str,
) -> list[str]:
    """Verify source provenance, hash integrity, and license compliance."""
    issues: list[str] = []
    if source_type not in VALID_V2_SOURCE_TYPES:
        issues.append(f"invalid_source_type:{source_type}")
    if source_sha256(source_code) != expected_sha256:
        issues.append("content_sha256_mismatch")
    lic_ok, lic_reason = validate_license_spdx(license_spdx)
    if not lic_ok:
        issues.append(lic_reason)
    if source_type == "verified_open_source":
        required_keys = (
            "repository_url",
            "commit_sha",
            "relative_file_path",
            "function_location",
            "license_evidence",
            "retrieval_date",
            "extraction_method",
        )
        for key in required_keys:
            val = provenance.get(key)
            if not isinstance(val, str) or not val.strip():
                issues.append(f"missing_external_provenance:{key}")
        commit_sha = str(provenance.get("commit_sha", ""))
        if len(commit_sha) != 40 or any(c not in "0123456789abcdefABCDEF" for c in commit_sha):
            issues.append("invalid_external_commit_sha")
    elif source_type in {"carried_from_expanded_v1", "controlled_synthetic"}:
        if not provenance.get("origin_module") and not provenance.get("origin_artifact"):
            issues.append("missing_local_provenance_origin")
    return issues


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_v2_dataset_dir(dataset_dir: Path) -> dict[str, Any]:
    """Validate both standard CodeMatch schema and all Dataset v2 extensions."""
    base_report = validate_dataset(dataset_dir)
    errors = [str(issue) for issue in base_report.errors]
    warnings = [str(issue) for issue in base_report.warnings]

    required_v2_files = (
        "functions.py",
        "corpus.jsonl",
        "queries.jsonl",
        "qrels.jsonl",
        "contracts.jsonl",
        "contract_cases.jsonl",
        "function_families.jsonl",
        "source_manifest.jsonl",
        "review_records.jsonl",
        "split_manifest.json",
        "quarantine.jsonl",
        "dataset_manifest.json",
        "manifest.json",
    )
    for filename in required_v2_files:
        if not (dataset_dir / filename).is_file():
            errors.append(f"missing required v2 artifact: {filename}")

    if errors:
        return {"valid": False, "errors": errors, "warnings": warnings, "counts": base_report.counts}

    corpus_rows = [row for _, row in read_jsonl(dataset_dir / "corpus.jsonl")]
    contracts_rows = [row for _, row in read_jsonl(dataset_dir / "contracts.jsonl")]
    family_rows = [row for _, row in read_jsonl(dataset_dir / "function_families.jsonl")]
    source_rows = [row for _, row in read_jsonl(dataset_dir / "source_manifest.jsonl")]
    manifest = json.loads((dataset_dir / "dataset_manifest.json").read_text(encoding="utf-8"))

    required_meta_fields = (
        "semantic_task",
        "algorithm_strategy",
        "source_type",
        "normalized_source_sha256",
        "alpha_normalized_ast_sha256",
        "review_status",
        "execution_eligibility",
        "dataset_revision",
        "domain",
        "mutation_contract",
        "repository_provenance",
    )
    corpus_ids = set()
    for row in corpus_rows:
        fid = row["function_id"]
        corpus_ids.add(fid)
        meta = row.get("metadata", {})
        for field_name in required_meta_fields:
            if field_name not in meta:
                errors.append(f"{fid}: missing metadata field {field_name!r}")
        if meta.get("dataset_revision") != DATASET_V2_REVISION:
            errors.append(f"{fid}: unexpected dataset_revision {meta.get('dataset_revision')!r}")
        if meta.get("review_status") not in VALID_REVIEW_STATUSES:
            errors.append(f"{fid}: invalid review_status {meta.get('review_status')!r}")
        if meta.get("execution_eligibility") not in VALID_EXECUTION_ELIGIBILITIES:
            errors.append(f"{fid}: invalid execution_eligibility {meta.get('execution_eligibility')!r}")
        prov_issues = validate_source_provenance(
            source_type=str(meta.get("source_type", "")),
            provenance=meta.get("repository_provenance") or {},
            license_spdx=row["source"].get("license_spdx"),
            source_code=row["source_code"],
            expected_sha256=row["content_sha256"],
        )
        for issue in prov_issues:
            errors.append(f"{fid}: provenance violation {issue}")

    contract_ids = {row["function_id"] for row in contracts_rows}
    if contract_ids != corpus_ids:
        errors.append("contracts.jsonl function_id set does not match corpus.jsonl")

    source_ids = {row["function_id"] for row in source_rows}
    if source_ids != corpus_ids:
        errors.append("source_manifest.jsonl function_id set does not match corpus.jsonl")

    artifact_hashes = manifest.get("artifacts", {})
    for filename, expected_hash in artifact_hashes.items():
        path = dataset_dir / filename
        if not path.is_file():
            errors.append(f"dataset_manifest references missing file: {filename}")
        elif sha256_file(path) != expected_hash:
            errors.append(f"dataset_manifest SHA-256 mismatch for {filename}")

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "counts": {
            **base_report.counts,
            "families": len(family_rows),
            "contracts": len(contracts_rows),
            "sources": len(source_rows),
        },
    }
