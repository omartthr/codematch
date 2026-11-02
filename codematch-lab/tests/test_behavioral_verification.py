from __future__ import annotations

import pytest

from codematch.behavioral_verification import (
    BehavioralVerificationError,
    RegisteredBehavioralVerifier,
)


@pytest.fixture(scope="module")
def verifier() -> RegisteredBehavioralVerifier:
    return RegisteredBehavioralVerifier()


def _record(verifier: RegisteredBehavioralVerifier, suffix: str):
    return next(
        item for item in verifier.functions if item.function_id.endswith(suffix)
    )


def test_exact_registered_source_is_accepted_but_edited_source_is_denied(verifier):
    query = _record(verifier, "sum_values_builtin")
    assert verifier.match_registered_source(query.source_code).function_id == query.function_id
    edited = query.source_code.replace("sum(values)", "sum(values) + 0")
    with pytest.raises(BehavioralVerificationError, match="değişmemiş"):
        verifier.match_registered_source(edited)


def test_registered_equivalent_and_hard_negative_use_real_behavioral_engine(verifier):
    query = _record(verifier, "sum_values_builtin")
    equivalent = _record(verifier, "sum_values_for")
    hard_negative = _record(verifier, "sum_values_fast")
    result = verifier.verify_candidates(
        query.source_code,
        (equivalent.function_id, hard_negative.function_id),
    )
    by_id = {item.candidate_id: item for item in result.candidate_results}
    assert by_id[equivalent.function_id].classification == "compatible_on_tested_inputs"
    assert by_id[equivalent.function_id].tested_case_count >= 3
    assert by_id[hard_negative.function_id].classification == "incompatible"
    assert by_id[hard_negative.function_id].counterexamples
    assert result.security_policy["user_source_executed"] is False


def test_cross_domain_candidate_returns_insufficient_evidence(verifier):
    query = _record(verifier, "sum_values_builtin")
    candidate = _record(verifier, "valid_email_split")
    result = verifier.verify_candidates(query.source_code, (candidate.function_id,))
    item = result.candidate_results[0]
    assert item.classification == "insufficient_evidence"
    assert item.eligible is False
    assert item.tested_case_count == 0

