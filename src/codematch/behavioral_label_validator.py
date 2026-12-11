"""Separate observed compatibility from evidence suitable for training."""

from __future__ import annotations

import hashlib
from typing import Any, Sequence

from .behavioral_contracts import BehavioralTestCase, PairCompatibilityResult
from .behavioral_test_generator import domain_relation
from .dataset import FunctionRecord


def validate_label(
    query: FunctionRecord,
    candidate: FunctionRecord,
    cases: Sequence[BehavioralTestCase],
    result: PairCompatibilityResult,
    existing_label: str | None,
    *,
    independently_reviewed_contract: bool = False,
) -> dict[str, Any]:
    by_case = {case.case_id: case for case in cases}
    counterexamples = []
    for comparison in result.comparisons:
        case = by_case[comparison.case_id]
        observable = {"execution_status", "exception_type", "return_type", "return_value", "input_mutation", "observable_input_state"}
        if (comparison.counterexample and case.metadata.get("input_domain_status") == "valid_shared_domain"
                and observable.intersection(comparison.differences)):
            evidence = dict(comparison.counterexample)
            evidence["input_domain_status"] = "valid_shared_domain"
            evidence["evidence_id"] = hashlib.sha256(
                (query.function_id + candidate.function_id + comparison.case_id).encode("utf-8")
            ).hexdigest()[:20]
            counterexamples.append(evidence)
    relation = domain_relation(query, candidate)
    shared = sum(case.metadata.get("input_domain_status") == "valid_shared_domain" for case in cases)
    categories = sorted({case.category for case in cases if case.metadata.get("input_domain_status") == "valid_shared_domain"})
    reasons: list[str] = []
    if result.classification in {"execution_blocked", "execution_error"}:
        eligibility = "excluded"
        reasons.append(result.classification)
    elif counterexamples:
        eligibility = "negative_counterexample_verified"
    elif result.classification == "compatible_on_tested_inputs":
        # The frozen family cases and qrels share authorship. Passing them alone
        # cannot establish an independently verified positive training label.
        eligibility = "needs_manual_review"
        if not independently_reviewed_contract:
            reasons.append("independent_contract_review_missing")
        if relation != "same_declared_domain":
            reasons.append("declared_domain_difference_or_unknown")
        if not {"normal_input", "boundary_input"}.issubset(categories):
            reasons.append("normal_or_boundary_coverage_missing")
        if not query.output_contract or not candidate.output_contract:
            reasons.append("output_contract_missing")
        if query.output_contract != candidate.output_contract:
            reasons.append("output_contract_difference")
        if independently_reviewed_contract and not reasons:
            eligibility = "positive_verified_for_training"
    else:
        eligibility = "insufficient_evidence"
        reasons.append("no_shared_domain_counterexample_or_passing_coverage")
    suspected = (
        (existing_label == "equivalent" and bool(counterexamples))
        or (existing_label in {"non_equivalent", "functionally_related"} and result.classification == "compatible_on_tested_inputs")
    )
    positive_evidence_id = None
    if eligibility == "positive_verified_for_training":
        positive_evidence_id = hashlib.sha256(
            (query.function_id + candidate.function_id + "|" + "|".join(sorted(by_case))).encode("utf-8")
        ).hexdigest()[:20]
    return {
        "query_function_id": query.function_id,
        "candidate_function_id": candidate.function_id,
        "existing_label": existing_label,
        "observed_behavior": result.classification,
        "training_eligibility": eligibility,
        "reasons": reasons,
        "declared_domain_relation": relation,
        "shared_domain_case_count": shared,
        "tested_case_count": result.tested_case_count,
        "passed_case_count": result.compatible_case_count,
        "failed_case_count": result.failed_case_count,
        "coverage_categories": categories,
        "counterexamples": counterexamples,
        "evidence_id": positive_evidence_id,
        "suspected_labeling_issue": suspected,
        "recommended_review_action": "inspect_contract_and_qrel" if suspected else None,
        "independently_reviewed_contract": independently_reviewed_contract,
    }
