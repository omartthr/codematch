"""Deterministic behavioral cases derived from frozen contract artifacts."""

from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Sequence

from .behavioral_contracts import (
    BehavioralTestCase,
    ExpectedOutcome,
    Provenance,
    deterministic_json,
    encode_value,
)
from .dataset import FunctionRecord, read_jsonl
from .embedding_experiment import EXPECTED_DATASET_ARTIFACTS
from .expanded_benchmark import DEFAULT_OUTPUT


DOMAIN_BY_FAMILY = {
    "numeric.sum_values": "finite_integer_list",
    "numeric.average_values": "finite_integer_list",
    "minmax.max_values": "finite_integer_list",
    "minmax.min_values": "finite_integer_list",
    "search.first_index": "finite_list_and_target",
    "search.count_occurrences": "finite_list_and_target",
    "filter.even_values": "finite_integer_list",
    "filter.positive_values": "finite_integer_list",
    "sorting.ascending_copy": "finite_integer_list",
    "sorting.unique_preserve_order": "finite_integer_list",
    "string.normalize_whitespace": "string",
    "string.palindrome_exact": "string",
    "conversion.strings_to_ints": "finite_string_list",
    "conversion.flatten_one_level": "finite_nested_list",
    "frequency.character_counts": "string",
    "frequency.count_truthy": "finite_value_list",
    "conditionals.leap_year": "integer_year",
    "conditionals.closed_range": "three_orderable_numbers",
    "collections.union_preserve_order": "two_finite_lists",
    "collections.merge_dict_right": "two_finite_dictionaries",
    "algorithms.factorial": "non_negative_integer",
    "algorithms.fibonacci": "non_negative_integer",
    "validation.simple_email": "string",
    "validation.balanced_parentheses": "parenthesis_string",
}


def _contains_negative(value: Any) -> bool:
    if type(value) in {int, float}:
        return value < 0
    if type(value) in {list, tuple}:
        return any(_contains_negative(item) for item in value)
    if type(value) is dict:
        return any(_contains_negative(item) for item in value.values())
    return False


def _has_duplicates(value: Any) -> bool:
    if type(value) is list:
        rendered = [repr(item) for item in value]
        return len(rendered) != len(set(rendered)) or any(_has_duplicates(item) for item in value)
    if type(value) is dict:
        return any(_has_duplicates(item) for item in value.values())
    return False


def _category(args: Sequence[Any], raw_case: Mapping[str, Any], family_id: str) -> str:
    if "exception" in raw_case:
        return "exception_triggering_input"
    if family_id == "sorting.ascending_copy":
        return "mutation_sensitive_input"
    if any(value in ([], "", {}) for value in args):
        return "empty_input"
    if _contains_negative(args):
        return "negative_values"
    if _has_duplicates(list(args)):
        return "duplicate_values"
    if any(type(value) in {list, tuple, str, dict} and len(value) == 1 for value in args):
        return "single_element_input"
    if any(type(value) is int and value in {0, 1} for value in args):
        return "boundary_input"
    return "normal_input"


class BehavioralCaseFactory:
    def __init__(
        self,
        functions: Sequence[FunctionRecord],
        *,
        dataset_dir: Path = DEFAULT_OUTPUT,
    ) -> None:
        self.dataset_dir = dataset_dir.resolve()
        self.by_id = {item.function_id: item for item in functions}
        self.rows = [row for _, row in read_jsonl(self.dataset_dir / "contract_cases.jsonl")]
        self.rows_by_family: dict[str, list[Mapping[str, Any]]] = {}
        for row in self.rows:
            self.rows_by_family.setdefault(row["family_id"], []).append(row)
        self.artifact_hash = hashlib.sha256(
            (self.dataset_dir / "contract_cases.jsonl").read_bytes()
        ).hexdigest()
        expected = EXPECTED_DATASET_ARTIFACTS["contract_cases.jsonl"]
        if self.artifact_hash != expected:
            raise ValueError("contract case artifact hash mismatch")

    def eligibility(
        self, query_function_id: str, candidate_function_id: str
    ) -> tuple[bool, str]:
        query = self.by_id[query_function_id]
        candidate = self.by_id[candidate_function_id]
        query_domain = DOMAIN_BY_FAMILY.get(query.family_id)
        candidate_domain = DOMAIN_BY_FAMILY.get(candidate.family_id)
        if query_domain is None or candidate_domain is None:
            return False, "domain_mapping_missing"
        if query_domain != candidate_domain:
            return False, "input_domain_mismatch"
        if len(query.parameters) != len(candidate.parameters):
            return False, "arity_mismatch"
        if query.family_id not in self.rows_by_family:
            return False, "query_family_has_no_contract_cases"
        return True, "compatible_declared_v1_domain_and_arity"

    def make_cases(
        self, query_function_id: str, candidate_function_id: str
    ) -> tuple[BehavioralTestCase, ...]:
        eligible, reason = self.eligibility(query_function_id, candidate_function_id)
        if not eligible:
            return ()
        query = self.by_id[query_function_id]
        candidate = self.by_id[candidate_function_id]
        domain = DOMAIN_BY_FAMILY[query.family_id]
        provenance = Provenance(
            source_kind="experiment",
            dataset_id="codematch_experiment_02_expanded_v1",
            artifact_path="datasets/experiment_02/expanded_v1/contract_cases.jsonl",
            artifact_sha256=self.artifact_hash,
            trust_status="verified_local_fixture",
            trust_reason="frozen contract artifact plus trusted registry execution",
        )
        deduplicated: dict[str, tuple[Mapping[str, Any], Mapping[str, Any]]] = {}
        for row in self.rows_by_family[query.family_id]:
            for raw_case in row["cases"]:
                key = deterministic_json(
                    {
                        "args": encode_value(raw_case["args"]),
                        "expected": encode_value(raw_case.get("expected")) if "expected" in raw_case else None,
                        "exception": raw_case.get("exception"),
                    }
                )
                deduplicated.setdefault(key, (row, raw_case))
        cases: list[BehavioralTestCase] = []
        for index, key in enumerate(sorted(deduplicated), 1):
            row, raw_case = deduplicated[key]
            if "exception" in raw_case:
                expected = ExpectedOutcome(
                    exception_type=raw_case["exception"],
                    mutation_expected=False,
                )
            else:
                expected_value = raw_case["expected"]
                expected = ExpectedOutcome(
                    return_value=expected_value,
                    return_value_present=True,
                    return_type=type(expected_value).__name__,
                    mutation_expected=False,
                )
            case_id = (
                f"exp05:{query_function_id.split(':')[-1]}:"
                f"{candidate_function_id.split(':')[-1]}:{index:02d}"
            )
            cases.append(
                BehavioralTestCase(
                    case_id=case_id,
                    query_function_id=query_function_id,
                    candidate_function_id=candidate_function_id,
                    args=tuple(raw_case["args"]),
                    kwargs={},
                    category=_category(raw_case["args"], raw_case, query.family_id),
                    input_domain=domain,
                    in_domain=True,
                    execution_policy="default_deny_verified_local_fixture_worker",
                    provenance=provenance,
                    expected=expected,
                    metadata={
                        "eligibility_reason": reason,
                        "query_family_id": query.family_id,
                        "candidate_family_id": candidate.family_id,
                        "source_case_function_id": row["function_id"],
                        "source_case_policy": row["case_policy"],
                        "ground_truth_qrel_used_for_prediction": False,
                    },
                )
            )
        return tuple(cases)

    def coverage_summary(self) -> dict[str, Any]:
        categories = Counter()
        unique_inputs = 0
        for family_id, rows in self.rows_by_family.items():
            seen = set()
            for row in rows:
                for raw_case in row["cases"]:
                    key = deterministic_json(
                        {
                            "args": encode_value(raw_case["args"]),
                            "expected": encode_value(raw_case.get("expected")) if "expected" in raw_case else None,
                            "exception": raw_case.get("exception"),
                        }
                    )
                    if key not in seen:
                        categories[_category(raw_case["args"], raw_case, family_id)] += 1
                        seen.add(key)
            unique_inputs += len(seen)
        return {
            "family_count": len(self.rows_by_family),
            "unique_family_case_count": unique_inputs,
            "category_counts": dict(sorted(categories.items())),
            "generation": "deterministic aggregation of frozen family contract and counterexample cases",
            "leakage_warning": (
                "The curated contract_cases artifact was authored with benchmark family knowledge. "
                "Qrel labels are not copied into predictions, but evaluation is diagnostic rather "
                "than an independently annotated blind benchmark."
            ),
        }
