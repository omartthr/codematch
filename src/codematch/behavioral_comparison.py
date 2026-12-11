"""Policy-explicit comparison of behavioral worker observations."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .behavioral_contracts import (
    BehavioralTestCase,
    CaseComparison,
    ExpectedOutcome,
    FunctionExecutionResult,
    PairCompatibilityResult,
    decode_value,
    encode_value,
    execution_environment,
)
from .behavioral_runner import BehavioralRunner


@dataclass(frozen=True)
class ComparisonPolicy:
    type_compatibility: str = "exact"
    float_relative_tolerance: float = 1e-9
    float_absolute_tolerance: float = 1e-12
    nan_equal_when_both_nan: bool = True
    exception_message_default_strict: bool = False
    compare_input_mutation: bool = True
    compare_observable_input_state: bool = True
    minimum_in_domain_cases: int = 1

    def __post_init__(self) -> None:
        if self.type_compatibility != "exact":
            raise ValueError("behavioral v1 supports only exact return-type compatibility")
        if self.float_relative_tolerance < 0 or self.float_absolute_tolerance < 0:
            raise ValueError("float tolerances must not be negative")
        if self.minimum_in_domain_cases < 1:
            raise ValueError("minimum evidence must be positive")

    def to_dict(self) -> dict[str, Any]:
        return {
            "type_compatibility": self.type_compatibility,
            "bool_vs_int": "incompatible despite Python equality",
            "float_relative_tolerance": self.float_relative_tolerance,
            "float_absolute_tolerance": self.float_absolute_tolerance,
            "nan": "equal only when both are NaN" if self.nan_equal_when_both_nan else "always unequal",
            "infinity": "equal only for the same sign",
            "exception_message": "diagnostic only unless contract explicitly requests a substring",
            "compare_input_mutation": self.compare_input_mutation,
            "compare_observable_input_state": self.compare_observable_input_state,
            "minimum_in_domain_cases": self.minimum_in_domain_cases,
        }


def values_compatible(left: Any, right: Any, policy: ComparisonPolicy) -> bool:
    if type(left) is not type(right):
        return False
    if type(left) is float:
        if math.isnan(left) or math.isnan(right):
            return policy.nan_equal_when_both_nan and math.isnan(left) and math.isnan(right)
        if math.isinf(left) or math.isinf(right):
            return left == right
        return math.isclose(
            left, right,
            rel_tol=policy.float_relative_tolerance,
            abs_tol=policy.float_absolute_tolerance,
        )
    if type(left) in {list, tuple}:
        return len(left) == len(right) and all(
            values_compatible(a, b, policy) for a, b in zip(left, right)
        )
    if type(left) is dict:
        return left.keys() == right.keys() and all(
            values_compatible(left[key], right[key], policy) for key in left
        )
    return left == right


def _observable(payload: Any) -> Any:
    return None if payload is None else decode_value(payload)


def _contract_match(
    result: FunctionExecutionResult,
    expected: ExpectedOutcome | None,
    policy: ComparisonPolicy,
) -> bool | None:
    if expected is None:
        return None
    if expected.exception_type is not None:
        if result.status != "exception" or result.exception_type != expected.exception_type:
            return False
        if expected.exception_message_contains is not None and (
            not result.exception_message
            or expected.exception_message_contains not in result.exception_message
        ):
            return False
    else:
        if result.status != "return":
            return False
        if expected.return_type is not None and result.return_type != expected.return_type:
            return False
        if not values_compatible(
            _observable(result.return_value), expected.return_value, policy
        ):
            return False
    if expected.mutation_expected is not None and result.mutation_detected != expected.mutation_expected:
        return False
    return True


def compare_execution_results(
    case: BehavioralTestCase,
    query: FunctionExecutionResult,
    candidate: FunctionExecutionResult,
    policy: ComparisonPolicy,
) -> CaseComparison:
    error_statuses = {"timeout", "execution_error"}
    query_contract = _contract_match(query, case.expected, policy)
    candidate_contract = _contract_match(candidate, case.expected, policy)
    if query.status == "blocked" or candidate.status == "blocked":
        return CaseComparison(case.case_id, "execution_blocked", ("execution_blocked",), query, candidate, query_contract, candidate_contract, None)
    if query.status in error_statuses or candidate.status in error_statuses:
        return CaseComparison(case.case_id, "execution_error", ("execution_error",), query, candidate, query_contract, candidate_contract, None)

    differences: list[str] = []
    if query.status != candidate.status:
        differences.append("execution_status")
    elif query.status == "exception":
        if query.exception_type != candidate.exception_type:
            differences.append("exception_type")
        # Messages are recorded but intentionally ignored by default.
    elif query.status == "return":
        if query.return_type != candidate.return_type:
            differences.append("return_type")
        elif not values_compatible(
            _observable(query.return_value), _observable(candidate.return_value), policy
        ):
            differences.append("return_value")
    else:
        differences.append("unsupported_execution_status")

    if policy.compare_input_mutation and query.mutation_detected != candidate.mutation_detected:
        differences.append("input_mutation")
    if policy.compare_observable_input_state:
        if not values_compatible(
            (_observable(query.args_after), _observable(query.kwargs_after)),
            (_observable(candidate.args_after), _observable(candidate.kwargs_after)),
            policy,
        ):
            differences.append("observable_input_state")
    if query_contract is False:
        differences.append("query_contract_violation")
    if candidate_contract is False:
        differences.append("candidate_contract_violation")

    differences = list(dict.fromkeys(differences))
    if differences:
        counterexample = {
            "case_id": case.case_id,
            "category": case.category,
            "input_domain": case.input_domain,
            "args": encode_value(list(case.args)),
            "kwargs": encode_value(dict(case.kwargs)),
            "differences": differences,
            "query_observation": query.to_dict(),
            "candidate_observation": candidate.to_dict(),
        }
        return CaseComparison(
            case.case_id, "incompatible", tuple(differences), query, candidate,
            query_contract, candidate_contract, counterexample,
        )
    return CaseComparison(
        case.case_id, "compatible", (), query, candidate,
        query_contract, candidate_contract, None,
    )


def _not_executed(function_id: str, case_id: str) -> FunctionExecutionResult:
    return FunctionExecutionResult(
        function_id=function_id,
        case_id=case_id,
        status="not_executed_out_of_domain",
        return_value=None,
        return_type=None,
        exception_type=None,
        exception_message=None,
        args_before=None,
        args_after=None,
        kwargs_before=None,
        kwargs_after=None,
        mutation_detected=None,
        timeout=False,
        execution_error=None,
        environment=execution_environment(),
    )


class BehavioralCompatibilityEngine:
    def __init__(
        self,
        *,
        runner: BehavioralRunner | None = None,
        policy: ComparisonPolicy | None = None,
    ) -> None:
        self.runner = runner or BehavioralRunner()
        self.policy = policy or ComparisonPolicy()

    def compare_pair(
        self,
        query_function_id: str,
        candidate_function_id: str,
        cases: Sequence[BehavioralTestCase],
    ) -> PairCompatibilityResult:
        if any(
            case.query_function_id != query_function_id
            or case.candidate_function_id != candidate_function_id
            for case in cases
        ):
            raise ValueError("behavioral cases do not belong to the requested pair")
        comparisons: list[CaseComparison] = []
        for case in cases:
            if not case.in_domain:
                query = _not_executed(query_function_id, case.case_id)
                candidate = _not_executed(candidate_function_id, case.case_id)
                comparisons.append(
                    CaseComparison(
                        case.case_id, "ignored_out_of_domain", (), query, candidate,
                        None, None, None,
                    )
                )
                continue
            execution = self.runner.execute_case(case)
            comparisons.append(
                compare_execution_results(
                    case, execution.query_result, execution.candidate_result, self.policy
                )
            )

        statuses = [item.status for item in comparisons]
        in_domain_count = sum(status != "ignored_out_of_domain" for status in statuses)
        if "incompatible" in statuses:
            classification = "incompatible"
        elif "execution_blocked" in statuses:
            classification = "execution_blocked"
        elif "execution_error" in statuses:
            classification = "execution_error"
        elif in_domain_count < self.policy.minimum_in_domain_cases:
            classification = "insufficient_evidence"
        elif statuses and all(
            status in {"compatible", "ignored_out_of_domain"} for status in statuses
        ):
            classification = "compatible_on_tested_inputs"
        else:
            classification = "insufficient_evidence"

        return PairCompatibilityResult(
            query_function_id=query_function_id,
            candidate_function_id=candidate_function_id,
            classification=classification,
            tested_case_count=statuses.count("compatible") + statuses.count("incompatible"),
            compatible_case_count=statuses.count("compatible"),
            failed_case_count=statuses.count("incompatible"),
            ignored_out_of_domain_count=statuses.count("ignored_out_of_domain"),
            blocked_case_count=statuses.count("execution_blocked"),
            execution_error_count=statuses.count("execution_error"),
            comparisons=tuple(comparisons),
            policy=self.policy.to_dict(),
        )
