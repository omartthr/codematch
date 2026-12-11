"""Positive evidence review queue, human-review enforcement, and narrow finite-domain formal verifier.

Core scientific rules enforced by code:
1. ``compatible_on_tested_inputs`` on an unbounded domain NEVER auto-approves a
   positive training label. Unreviewed pairs go to ``positive_review_queue``.
2. Automated or LLM evaluations are NEVER labeled ``independent_human`` and
   NEVER set ``independently_reviewed_contract=True``.
3. External human review records must pass strict cryptographic source-hash
   verification before acceptance.
4. For narrow, strictly finite declared domains (``ContractSpec.is_finite_domain``),
   exhaustive real-worker verification over 100% of the declared domain produces
   a separate, explicitly tagged ``formal_exhaustive_domain_proof`` evidence
   record while keeping ``independently_reviewed_contract=False``.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

from .behavioral_contracts import BehavioralTestCase, PairCompatibilityResult, Provenance, deterministic_json, encode_value
from .behavioral_v2 import BehavioralEngineV2, CONTRACT_V2_REVISION, v2_domain_relation
from .dataset import FunctionRecord
from .dataset_v2_schema import DATASET_V2_ID, DATASET_V2_REVISION, FamilyV2Spec


VALID_REVIEW_DECISIONS = frozenset({"approved", "rejected", "needs_additional_evidence", "unreviewed"})
VALID_REVIEWER_TYPES = frozenset(
    {
        "independent_human",
        "formal_exhaustive_domain_verifier",
        "automated_review_queue",
    }
)


@dataclass(frozen=True)
class PositiveReviewRecord:
    review_id: str
    function_pair: tuple[str, str]
    contract_revision: str
    reviewer_identity: str
    reviewer_type: str
    evidence_sources: tuple[str, ...]
    domain_compatibility: str
    output_compatibility: str
    exception_compatibility: str
    mutation_compatibility: str
    reviewed_test_coverage: Mapping[str, Any]
    review_decision: str
    review_justification: str
    timestamp: str
    source_hashes: Mapping[str, str]
    independently_reviewed_contract: bool
    positive_evidence_type: str
    evidence_id: str | None = None

    def __post_init__(self) -> None:
        if self.review_decision not in VALID_REVIEW_DECISIONS:
            raise ValueError(f"invalid review_decision: {self.review_decision!r}")
        if self.reviewer_type not in VALID_REVIEWER_TYPES:
            raise ValueError(f"invalid reviewer_type: {self.reviewer_type!r}")
        if self.independently_reviewed_contract and self.reviewer_type != "independent_human":
            raise ValueError(
                "independently_reviewed_contract=True is permitted ONLY for reviewer_type='independent_human'"
            )
        if self.reviewer_type == "automated_review_queue" and self.review_decision == "approved":
            raise ValueError("automated_review_queue cannot issue review_decision='approved'")

    def to_dict(self) -> dict[str, Any]:
        return {
            "review_id": self.review_id,
            "function_pair": list(self.function_pair),
            "query_function_id": self.function_pair[0],
            "candidate_function_id": self.function_pair[1],
            "contract_revision": self.contract_revision,
            "reviewer_identity": self.reviewer_identity,
            "reviewer_type": self.reviewer_type,
            "evidence_sources": list(self.evidence_sources),
            "domain_compatibility": self.domain_compatibility,
            "output_compatibility": self.output_compatibility,
            "exception_compatibility": self.exception_compatibility,
            "mutation_compatibility": self.mutation_compatibility,
            "reviewed_test_coverage": dict(self.reviewed_test_coverage),
            "review_decision": self.review_decision,
            "review_justification": self.review_justification,
            "timestamp": self.timestamp,
            "source_hashes": dict(self.source_hashes),
            "independently_reviewed_contract": self.independently_reviewed_contract,
            "positive_evidence_type": self.positive_evidence_type,
            "evidence_id": self.evidence_id,
        }


def verify_external_human_review(
    raw_record: Mapping[str, Any],
    query: FunctionRecord,
    candidate: FunctionRecord,
) -> PositiveReviewRecord:
    """Validate an externally provided human review record against live source hashes."""
    if raw_record.get("reviewer_type") != "independent_human":
        raise ValueError("external human review must have reviewer_type='independent_human'")
    reviewer_id = str(raw_record.get("reviewer_identity", "")).strip()
    if not reviewer_id or reviewer_id.lower().startswith(("codex", "llm", "gpt", "claude", "gemini", "auto")):
        raise ValueError("LLM/automated identity cannot pose as an independent human reviewer")
    hashes = raw_record.get("source_hashes") or {}
    if hashes.get(query.function_id) != query.content_sha256 or hashes.get(candidate.function_id) != candidate.content_sha256:
        raise ValueError("human review source_hashes do not match current function content_sha256")
    decision = str(raw_record.get("review_decision", ""))
    approved = decision == "approved"
    ev_id = None
    if approved:
        payload = f"human|{query.function_id}|{candidate.function_id}|{query.content_sha256}|{candidate.content_sha256}|{reviewer_id}"
        ev_id = "humpos:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:18]
    return PositiveReviewRecord(
        review_id=str(raw_record["review_id"]),
        function_pair=(query.function_id, candidate.function_id),
        contract_revision=str(raw_record.get("contract_revision", DATASET_V2_REVISION)),
        reviewer_identity=reviewer_id,
        reviewer_type="independent_human",
        evidence_sources=tuple(raw_record.get("evidence_sources", ("external_human_contract_review",))),
        domain_compatibility=str(raw_record.get("domain_compatibility", "verified_identical")),
        output_compatibility=str(raw_record.get("output_compatibility", "verified_identical")),
        exception_compatibility=str(raw_record.get("exception_compatibility", "verified_identical")),
        mutation_compatibility=str(raw_record.get("mutation_compatibility", "verified_identical")),
        reviewed_test_coverage=dict(raw_record.get("reviewed_test_coverage", {})),
        review_decision=decision,
        review_justification=str(raw_record.get("review_justification", "")),
        timestamp=str(raw_record.get("timestamp", "")),
        source_hashes={query.function_id: query.content_sha256, candidate.function_id: candidate.content_sha256},
        independently_reviewed_contract=approved,
        positive_evidence_type="independent_human_review" if approved else "none_pending_review",
        evidence_id=ev_id,
    )


def build_finite_domain_exhaustive_cases(
    family: FamilyV2Spec,
    query: FunctionRecord,
    candidate: FunctionRecord,
    *,
    artifact_sha256: str,
) -> tuple[BehavioralTestCase, ...]:
    """Enumerate 100% of inputs in a strictly finite declared contract domain."""
    if not family.contract.is_finite_domain or not family.contract.finite_domain_inputs:
        return ()
    provenance = Provenance(
        source_kind="experiment",
        dataset_id=DATASET_V2_ID,
        artifact_path="datasets/experiment_06b/expanded_v2/functions.py",
        artifact_sha256=artifact_sha256,
        trust_status="verified_local_fixture",
        trust_reason="exhaustive finite-domain enumeration for formal equivalence proof",
    )
    cases: list[BehavioralTestCase] = []
    for idx, args in enumerate(family.contract.finite_domain_inputs):
        key = deterministic_json({"args": encode_value(list(args)), "kwargs": {}})
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
        cases.append(
            BehavioralTestCase(
                case_id=f"formal:{query.name}:{candidate.name}:{idx:04d}:{digest}",
                query_function_id=query.function_id,
                candidate_function_id=candidate.function_id,
                args=tuple(args),
                kwargs={},
                category="boundary_input",
                input_domain=family.contract.input_contract,
                in_domain=True,
                expected=None,
                execution_policy="default_deny_verified_local_fixture_worker_v2",
                provenance=provenance,
                metadata={
                    "input_domain_status": "valid_shared_domain",
                    "generation_strategy": "exhaustive_finite_domain_enumeration",
                    "contract_revision": CONTRACT_V2_REVISION,
                    "domain_size": len(family.contract.finite_domain_inputs),
                },
            )
        )
    return tuple(cases)


def run_finite_domain_formal_verification(
    engine: BehavioralEngineV2,
    family_map: Mapping[str, FamilyV2Spec],
    pairs: Sequence[tuple[FunctionRecord, FunctionRecord]],
    *,
    artifact_sha256: str,
    timestamp: str | None = None,
) -> tuple[list[PositiveReviewRecord], dict[tuple[str, str], PairCompatibilityResult]]:
    """Verify exact equivalence across 100% of declared inputs for finite-domain pairs."""
    ts = timestamp or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    eligible_pairs: list[tuple[FamilyV2Spec, FunctionRecord, FunctionRecord, tuple[BehavioralTestCase, ...]]] = []
    for query, candidate in pairs:
        if query.family_id != candidate.family_id:
            continue
        fam = family_map.get(query.family_id)
        if fam is None or not fam.contract.is_finite_domain:
            continue
        if (
            query.input_contract != candidate.input_contract
            or query.output_contract != candidate.output_contract
            or query.exception_behavior != candidate.exception_behavior
            or query.metadata.get("mutation_contract") != candidate.metadata.get("mutation_contract")
        ):
            continue
        cases = build_finite_domain_exhaustive_cases(fam, query, candidate, artifact_sha256=artifact_sha256)
        if cases:
            eligible_pairs.append((fam, query, candidate, cases))

    if not eligible_pairs:
        return [], {}

    batch_input = [(q.function_id, c.function_id, cases) for _, q, c, cases in eligible_pairs]
    batch_results = engine.compare_pairs_batched(batch_input)

    records: list[PositiveReviewRecord] = []
    result_map: dict[tuple[str, str], PairCompatibilityResult] = {}
    for (fam, query, candidate, cases), res in zip(eligible_pairs, batch_results):
        result_map[(query.function_id, candidate.function_id)] = res
        domain_size = len(fam.contract.finite_domain_inputs)
        exact_proof = (
            res.classification == "compatible_on_tested_inputs"
            and res.tested_case_count == domain_size
            and res.compatible_case_count == domain_size
            and res.failed_case_count == 0
            and res.blocked_case_count == 0
            and res.execution_error_count == 0
        )
        pair_hash = hashlib.sha256(
            f"formal|{query.function_id}|{candidate.function_id}|{query.content_sha256}|{candidate.content_sha256}|{domain_size}".encode("utf-8")
        ).hexdigest()[:18]
        records.append(
            PositiveReviewRecord(
                review_id=f"revformal:{pair_hash}",
                function_pair=(query.function_id, candidate.function_id),
                contract_revision=CONTRACT_V2_REVISION,
                reviewer_identity="codematch.positive_evidence_review.FiniteDomainFormalVerifier",
                reviewer_type="formal_exhaustive_domain_verifier",
                evidence_sources=(
                    "behavioral_worker_v2_exhaustive_execution",
                    f"finite_domain:{fam.contract.domain_kind}:{domain_size}_of_{domain_size}_inputs",
                ),
                domain_compatibility=v2_domain_relation(query, candidate),
                output_compatibility="exact_exhaustive_match" if exact_proof else "mismatch_observed",
                exception_compatibility="exact_exhaustive_match" if exact_proof else "mismatch_observed",
                mutation_compatibility="exact_exhaustive_match" if exact_proof else "mismatch_observed",
                reviewed_test_coverage={
                    "finite_domain_size": domain_size,
                    "tested_case_count": res.tested_case_count,
                    "compatible_case_count": res.compatible_case_count,
                    "failed_case_count": res.failed_case_count,
                    "coverage_fraction": round(res.compatible_case_count / domain_size, 6) if domain_size else 0.0,
                },
                review_decision="approved" if exact_proof else "rejected",
                review_justification=(
                    f"Exhaustively verified all {domain_size}/{domain_size} inputs in finite declared domain "
                    f"'{fam.contract.domain_kind}' via real behavioral worker with 0 return/type/exception/mutation differences. "
                    "Distinct from independent human review (independently_reviewed_contract=False)."
                    if exact_proof
                    else f"Exhaustive finite-domain check failed ({res.failed_case_count} counterexamples, status={res.classification})."
                ),
                timestamp=ts,
                source_hashes={query.function_id: query.content_sha256, candidate.function_id: candidate.content_sha256},
                independently_reviewed_contract=False,
                positive_evidence_type="formal_exhaustive_domain_proof" if exact_proof else "none_pending_review",
                evidence_id=f"frmpos:{pair_hash}" if exact_proof else None,
            )
        )
    return records, result_map


def build_pending_human_review_record(
    query: FunctionRecord,
    candidate: FunctionRecord,
    cases: Sequence[BehavioralTestCase],
    result: PairCompatibilityResult,
    *,
    timestamp: str | None = None,
) -> PositiveReviewRecord:
    """Create a review-queue record for an unbounded-domain compatible pair awaiting human sign-off."""
    ts = timestamp or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    pair_hash = hashlib.sha256(
        f"queue|{query.function_id}|{candidate.function_id}|{query.content_sha256}|{candidate.content_sha256}".encode("utf-8")
    ).hexdigest()[:18]
    categories = sorted(
        {c.category for c in cases if c.metadata.get("input_domain_status") == "valid_shared_domain"}
    )
    return PositiveReviewRecord(
        review_id=f"revqueue:{pair_hash}",
        function_pair=(query.function_id, candidate.function_id),
        contract_revision=CONTRACT_V2_REVISION,
        reviewer_identity="codematch.positive_evidence_review.AutomatedQueue",
        reviewer_type="automated_review_queue",
        evidence_sources=("behavioral_worker_v2_sampled_cases",),
        domain_compatibility=v2_domain_relation(query, candidate),
        output_compatibility=(
            "declared_identical_unverified"
            if query.output_contract == candidate.output_contract
            else "declared_different"
        ),
        exception_compatibility=(
            "declared_identical_unverified"
            if query.exception_behavior == candidate.exception_behavior
            else "declared_different"
        ),
        mutation_compatibility=(
            "declared_identical_unverified"
            if query.metadata.get("mutation_contract") == candidate.metadata.get("mutation_contract")
            else "declared_different"
        ),
        reviewed_test_coverage={
            "tested_case_count": result.tested_case_count,
            "compatible_case_count": result.compatible_case_count,
            "failed_case_count": result.failed_case_count,
            "coverage_categories": categories,
        },
        review_decision="needs_additional_evidence",
        review_justification=(
            f"Passed {result.compatible_case_count}/{result.tested_case_count} shared-domain behavioral worker tests "
            "on an unbounded input domain. Finite testing does not prove total equivalence; awaiting independent human "
            "contract review before positive training eligibility."
        ),
        timestamp=ts,
        source_hashes={query.function_id: query.content_sha256, candidate.function_id: candidate.content_sha256},
        independently_reviewed_contract=False,
        positive_evidence_type="none_pending_review",
        evidence_id=None,
    )
