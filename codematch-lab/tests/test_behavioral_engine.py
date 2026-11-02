from __future__ import annotations

from pathlib import Path

from codematch.behavioral_comparison import (
    BehavioralCompatibilityEngine,
    ComparisonPolicy,
    values_compatible,
)
from codematch.behavioral_cases import BehavioralCaseFactory
from codematch.behavioral_contracts import (
    BehavioralTestCase,
    Provenance,
    deterministic_json,
    encode_value,
)
from codematch.behavioral_registry import FixtureRegistry
from codematch.behavioral_runner import BehavioralExecutionPolicy, BehavioralRunner
from codematch.embedding_experiment import assert_frozen_dataset
from codematch.experiment04_hybrid_pipeline import (
    assert_frozen_ast_results,
    assert_frozen_experiment03,
)
from codematch.expanded_benchmark import DEFAULT_OUTPUT
from codematch.dataset import load_validated_dataset


PROVENANCE = Provenance(
    source_kind="test",
    dataset_id="codematch_behavioral_unit_fixtures",
    artifact_path="src/codematch/behavioral_registry.py",
    artifact_sha256="source-controlled-test-fixture",
    trust_status="verified_local_fixture",
    trust_reason="explicit code-defined unit fixture",
)


def case(
    candidate: str,
    *,
    query: str = "behavioral:test:equal",
    args=(1,),
    in_domain: bool = True,
    case_id: str = "case:test",
) -> BehavioralTestCase:
    return BehavioralTestCase(
        case_id=case_id,
        query_function_id=query,
        candidate_function_id=candidate,
        args=tuple(args),
        kwargs={},
        category="boundary_input",
        input_domain="unit_test_domain",
        in_domain=in_domain,
        execution_policy="default_deny_verified_local_fixture_worker",
        provenance=PROVENANCE,
    )


def engine(timeout: float = 2.0) -> BehavioralCompatibilityEngine:
    runner = BehavioralRunner(policy=BehavioralExecutionPolicy(timeout_seconds=timeout))
    return BehavioralCompatibilityEngine(runner=runner)


def test_equal_and_different_return_values():
    compatible = engine().compare_pair(
        "behavioral:test:equal", "behavioral:test:equal_two",
        [case("behavioral:test:equal_two")],
    )
    incompatible = engine().compare_pair(
        "behavioral:test:equal", "behavioral:test:different",
        [case("behavioral:test:different")],
    )
    assert compatible.classification == "compatible_on_tested_inputs"
    assert incompatible.classification == "incompatible"
    assert "return_value" in incompatible.comparisons[0].differences


def test_return_type_mismatch_and_bool_int_are_not_equal():
    result = engine().compare_pair(
        "behavioral:test:bool", "behavioral:test:int",
        [case("behavioral:test:int", query="behavioral:test:bool")],
    )
    assert result.classification == "incompatible"
    assert "return_type" in result.comparisons[0].differences
    assert values_compatible(True, 1, ComparisonPolicy()) is False


def test_exception_type_mismatch_but_message_difference_is_diagnostic_only():
    same_type = engine().compare_pair(
        "behavioral:test:value_error", "behavioral:test:value_error_other_message",
        [case("behavioral:test:value_error_other_message", query="behavioral:test:value_error")],
    )
    different_type = engine().compare_pair(
        "behavioral:test:value_error", "behavioral:test:type_error",
        [case("behavioral:test:type_error", query="behavioral:test:value_error")],
    )
    assert same_type.classification == "compatible_on_tested_inputs"
    assert same_type.comparisons[0].query_result.exception_message != same_type.comparisons[0].candidate_result.exception_message
    assert different_type.classification == "incompatible"
    assert "exception_type" in different_type.comparisons[0].differences


def test_input_mutation_and_query_candidate_isolation():
    result = engine().compare_pair(
        "behavioral:test:mutate", "behavioral:test:no_mutate",
        [case("behavioral:test:no_mutate", query="behavioral:test:mutate", args=([1],))],
    )
    comparison = result.comparisons[0]
    assert result.classification == "incompatible"
    assert comparison.query_result.mutation_detected is True
    assert comparison.candidate_result.mutation_detected is False
    assert comparison.candidate_result.args_before == encode_value([[1]])
    assert comparison.candidate_result.args_after == encode_value([[1]])
    assert "input_mutation" in comparison.differences


def test_no_mutation_empty_and_boundary_inputs():
    cases = [
        case("behavioral:test:equal_two", args=([],), case_id="case:empty"),
        case("behavioral:test:equal_two", args=(0,), case_id="case:boundary"),
    ]
    result = engine().compare_pair(
        "behavioral:test:equal", "behavioral:test:equal_two", cases,
    )
    assert result.classification == "compatible_on_tested_inputs"
    assert result.tested_case_count == 2
    assert all(item.query_result.mutation_detected is False for item in result.comparisons)


def test_nan_and_infinity_rules():
    nan_result = engine().compare_pair(
        "behavioral:test:nan", "behavioral:test:nan",
        [case("behavioral:test:nan", query="behavioral:test:nan")],
    )
    same_inf = engine().compare_pair(
        "behavioral:test:pos_inf", "behavioral:test:pos_inf",
        [case("behavioral:test:pos_inf", query="behavioral:test:pos_inf")],
    )
    opposite_inf = engine().compare_pair(
        "behavioral:test:pos_inf", "behavioral:test:neg_inf",
        [case("behavioral:test:neg_inf", query="behavioral:test:pos_inf")],
    )
    assert nan_result.classification == "compatible_on_tested_inputs"
    assert same_inf.classification == "compatible_on_tested_inputs"
    assert opposite_inf.classification == "incompatible"


def test_timeout_is_contained_and_reported_as_execution_error():
    result = engine(timeout=0.1).compare_pair(
        "behavioral:test:equal", "behavioral:test:infinite_loop",
        [case("behavioral:test:infinite_loop")],
    )
    assert result.classification == "execution_error"
    assert result.execution_error_count == 1
    assert result.comparisons[0].candidate_result.timeout is True


def test_worker_crash_does_not_crash_parent():
    result = engine().compare_pair(
        "behavioral:test:equal", "behavioral:test:crash",
        [case("behavioral:test:crash")],
    )
    assert result.classification == "execution_error"
    assert "worker exited with code" in result.comparisons[0].candidate_result.execution_error


def test_untrusted_and_disallowed_callable_are_blocked_by_registry():
    registry = FixtureRegistry()
    assert registry.is_allowed("behavioral:test:untrusted") is False
    assert registry.is_allowed("os.system") is False
    blocked = engine().compare_pair(
        "behavioral:test:equal", "behavioral:test:untrusted",
        [case("behavioral:test:untrusted")],
    )
    disallowed = engine().compare_pair(
        "behavioral:test:equal", "os.system",
        [case("os.system")],
    )
    assert blocked.classification == "execution_blocked"
    assert disallowed.classification == "execution_blocked"


def test_missing_and_out_of_domain_cases_are_insufficient_not_incompatible():
    missing = engine().compare_pair(
        "behavioral:test:equal", "behavioral:test:different", [],
    )
    out_of_domain_case = case("behavioral:test:different", in_domain=False)
    outside = engine().compare_pair(
        "behavioral:test:equal", "behavioral:test:different", [out_of_domain_case],
    )
    assert missing.classification == "insufficient_evidence"
    assert outside.classification == "insufficient_evidence"
    assert outside.ignored_out_of_domain_count == 1


def test_result_serialization_is_deterministic():
    item = case("behavioral:test:equal_two", args=([1, 2],), case_id="case:stable")
    assert deterministic_json(item.to_dict()) == deterministic_json(item.to_dict())
    first = engine().compare_pair(item.query_function_id, item.candidate_function_id, [item])
    second = engine().compare_pair(item.query_function_id, item.candidate_function_id, [item])
    assert deterministic_json(first.to_dict()) == deterministic_json(second.to_dict())


def test_legacy_frozen_artifacts_still_validate():
    manifest = assert_frozen_dataset(DEFAULT_OUTPUT)
    assert manifest["counts"]["functions"] == 120
    assert len(assert_frozen_ast_results()) == 6
    assert len(assert_frozen_experiment03()) == 10


def test_case_factory_is_deterministic_and_domain_aware():
    functions, _, _ = load_validated_dataset(DEFAULT_OUTPUT)
    factory = BehavioralCaseFactory(functions)
    query = "exp02x:python:sum_values_builtin"
    candidate = "exp02x:python:average_values_builtin"
    first = factory.make_cases(query, candidate)
    second = factory.make_cases(query, candidate)
    assert first
    assert [item.to_dict() for item in first] == [item.to_dict() for item in second]
    assert all(item.input_domain == "finite_integer_list" for item in first)
    eligible, reason = factory.eligibility(query, "exp02x:python:palindrome_reverse")
    assert eligible is False
    assert reason == "input_domain_mismatch"


def test_real_frozen_sum_vs_average_fixture_produces_counterexample():
    functions, _, _ = load_validated_dataset(DEFAULT_OUTPUT)
    factory = BehavioralCaseFactory(functions)
    query = "exp02x:python:sum_values_builtin"
    candidate = "exp02x:python:average_values_builtin"
    cases = factory.make_cases(query, candidate)
    result = engine().compare_pair(query, candidate, cases)
    assert result.classification == "incompatible"
    assert result.failed_case_count >= 1
    assert any(item.counterexample is not None for item in result.comparisons)
