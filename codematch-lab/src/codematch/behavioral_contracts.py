"""Versioned data contracts for behavioral compatibility evidence."""

from __future__ import annotations

import json
import math
import platform
import sys
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence


SCHEMA_VERSION = "1.0"
VALID_CASE_CATEGORIES = frozenset(
    {
        "normal_input", "empty_input", "boundary_input", "negative_values",
        "duplicate_values", "single_element_input", "unusual_valid_input",
        "exception_triggering_input", "mutation_sensitive_input",
    }
)
VALID_CLASSIFICATIONS = frozenset(
    {
        "compatible_on_tested_inputs", "incompatible", "insufficient_evidence",
        "execution_blocked", "execution_error",
    }
)
VALID_TRUST = frozenset({"verified_local_fixture", "untrusted", "unknown"})
_TAG = "$codematch_type"
_MAX_DEPTH = 20
_MAX_COLLECTION_ITEMS = 2_000
_MAX_STRING_LENGTH = 100_000


class BehavioralContractError(ValueError):
    """Raised when behavioral data violates the supported v1 contract."""


def encode_value(value: Any, *, _depth: int = 0) -> Any:
    """Encode the deliberately small, JSON-safe v1 value domain.

    Supported values: ``None``, exact ``bool``/``int``/``float``/``str``,
    nested lists/tuples, and dictionaries with string keys. Non-finite floats
    and tuples use explicit tags. Arbitrary Python objects are rejected.
    """
    if _depth > _MAX_DEPTH:
        raise BehavioralContractError("supported value nesting depth exceeded")
    if value is None or type(value) in {bool, int}:
        return value
    if type(value) is float:
        if math.isnan(value):
            return {_TAG: "float", "value": "nan"}
        if math.isinf(value):
            return {_TAG: "float", "value": "+inf" if value > 0 else "-inf"}
        return value
    if type(value) is str:
        if len(value) > _MAX_STRING_LENGTH:
            raise BehavioralContractError("string exceeds supported length")
        return value
    if type(value) in {list, tuple}:
        if len(value) > _MAX_COLLECTION_ITEMS:
            raise BehavioralContractError("collection exceeds supported item count")
        items = [encode_value(item, _depth=_depth + 1) for item in value]
        return items if type(value) is list else {_TAG: "tuple", "items": items}
    if type(value) is dict:
        if len(value) > _MAX_COLLECTION_ITEMS:
            raise BehavioralContractError("dictionary exceeds supported item count")
        if any(type(key) is not str for key in value):
            raise BehavioralContractError("v1 dictionary keys must be exact strings")
        return {
            _TAG: "dict",
            "items": [
                [key, encode_value(value[key], _depth=_depth + 1)]
                for key in sorted(value)
            ],
        }
    raise BehavioralContractError(f"unsupported behavioral value type: {type(value).__name__}")


def decode_value(value: Any, *, _depth: int = 0) -> Any:
    if _depth > _MAX_DEPTH:
        raise BehavioralContractError("encoded value nesting depth exceeded")
    if value is None or type(value) in {bool, int, float, str}:
        return value
    if type(value) is list:
        if len(value) > _MAX_COLLECTION_ITEMS:
            raise BehavioralContractError("encoded collection exceeds item limit")
        return [decode_value(item, _depth=_depth + 1) for item in value]
    if type(value) is not dict or value.get(_TAG) not in {"float", "tuple", "dict"}:
        raise BehavioralContractError("invalid or untagged encoded object")
    kind = value[_TAG]
    if kind == "float":
        mapping = {"nan": math.nan, "+inf": math.inf, "-inf": -math.inf}
        if value.get("value") not in mapping:
            raise BehavioralContractError("invalid non-finite float tag")
        return mapping[value["value"]]
    if kind == "tuple":
        items = value.get("items")
        if type(items) is not list:
            raise BehavioralContractError("tuple tag requires an items array")
        return tuple(decode_value(item, _depth=_depth + 1) for item in items)
    items = value.get("items")
    if type(items) is not list or len(items) > _MAX_COLLECTION_ITEMS:
        raise BehavioralContractError("dict tag requires a bounded items array")
    result: dict[str, Any] = {}
    for pair in items:
        if type(pair) is not list or len(pair) != 2 or type(pair[0]) is not str:
            raise BehavioralContractError("invalid encoded dictionary entry")
        if pair[0] in result:
            raise BehavioralContractError("duplicate encoded dictionary key")
        result[pair[0]] = decode_value(pair[1], _depth=_depth + 1)
    return result


def deterministic_json(value: Mapping[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


@dataclass(frozen=True)
class Provenance:
    source_kind: str
    dataset_id: str
    artifact_path: str
    artifact_sha256: str
    trust_status: str
    trust_reason: str

    def __post_init__(self) -> None:
        if self.trust_status not in VALID_TRUST:
            raise BehavioralContractError(f"invalid trust status: {self.trust_status}")
        if not all((self.source_kind, self.dataset_id, self.artifact_path, self.artifact_sha256, self.trust_reason)):
            raise BehavioralContractError("provenance fields must not be empty")


@dataclass(frozen=True)
class ExpectedOutcome:
    return_value: Any | None = None
    return_value_present: bool = False
    return_type: str | None = None
    exception_type: str | None = None
    mutation_expected: bool | None = None
    exception_message_contains: str | None = None

    def __post_init__(self) -> None:
        if self.return_value_present == (self.exception_type is not None):
            raise BehavioralContractError("expected outcome needs exactly one of return or exception")


@dataclass(frozen=True)
class BehavioralTestCase:
    case_id: str
    query_function_id: str
    candidate_function_id: str
    args: tuple[Any, ...]
    kwargs: Mapping[str, Any]
    category: str
    input_domain: str
    in_domain: bool
    execution_policy: str
    provenance: Provenance
    expected: ExpectedOutcome | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION:
            raise BehavioralContractError("unsupported behavioral case schema")
        if self.category not in VALID_CASE_CATEGORIES:
            raise BehavioralContractError(f"invalid behavioral case category: {self.category}")
        if not all((self.case_id, self.query_function_id, self.candidate_function_id, self.input_domain, self.execution_policy)):
            raise BehavioralContractError("behavioral case identifiers and policy are required")
        encode_value(list(self.args))
        encode_value(dict(self.kwargs))

    def to_dict(self) -> dict[str, Any]:
        expected = None
        if self.expected is not None:
            expected = asdict(self.expected)
            if self.expected.return_value_present:
                expected["return_value"] = encode_value(self.expected.return_value)
        return {
            "schema_version": self.schema_version,
            "case_id": self.case_id,
            "query_function_id": self.query_function_id,
            "candidate_function_id": self.candidate_function_id,
            "args": encode_value(list(self.args)),
            "kwargs": encode_value(dict(self.kwargs)),
            "category": self.category,
            "input_domain": self.input_domain,
            "in_domain": self.in_domain,
            "execution_policy": self.execution_policy,
            "provenance": asdict(self.provenance),
            "expected": expected,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class FunctionExecutionResult:
    function_id: str
    case_id: str
    status: str
    return_value: Any | None
    return_type: str | None
    exception_type: str | None
    exception_message: str | None
    args_before: Any
    args_after: Any
    kwargs_before: Any
    kwargs_after: Any
    mutation_detected: bool | None
    timeout: bool
    execution_error: str | None
    environment: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        return data


@dataclass(frozen=True)
class CaseComparison:
    case_id: str
    status: str
    differences: tuple[str, ...]
    query_result: FunctionExecutionResult
    candidate_result: FunctionExecutionResult
    query_contract_match: bool | None
    candidate_contract_match: bool | None
    counterexample: Mapping[str, Any] | None


@dataclass(frozen=True)
class PairCompatibilityResult:
    query_function_id: str
    candidate_function_id: str
    classification: str
    tested_case_count: int
    compatible_case_count: int
    failed_case_count: int
    ignored_out_of_domain_count: int
    blocked_case_count: int
    execution_error_count: int
    comparisons: tuple[CaseComparison, ...]
    policy: Mapping[str, Any]

    def __post_init__(self) -> None:
        if self.classification not in VALID_CLASSIFICATIONS:
            raise BehavioralContractError(f"invalid compatibility classification: {self.classification}")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def execution_environment() -> dict[str, Any]:
    """Stable metadata only; PID/time are excluded for deterministic serialization."""
    return {
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform_system": platform.system(),
        "worker_protocol": SCHEMA_VERSION,
        "byteorder": sys.byteorder,
    }
