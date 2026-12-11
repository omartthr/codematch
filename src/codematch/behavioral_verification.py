"""Interactive adapter for the frozen Experiment 05 behavioral engine.

Only exact (apart from outer whitespace) expanded-v1 fixture sources may be
mapped to a trusted function ID. User supplied source is never executed.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from .behavioral_cases import BehavioralCaseFactory
from .behavioral_comparison import BehavioralCompatibilityEngine, ComparisonPolicy
from .behavioral_registry import FixtureRegistry
from .behavioral_runner import BehavioralExecutionPolicy, BehavioralRunner
from .dataset import FunctionRecord, load_validated_dataset
from .expanded_benchmark import DEFAULT_OUTPUT as DEFAULT_DATASET_DIR


class BehavioralVerificationError(ValueError):
    """Raised when interactive behavioral execution would violate its trust policy."""


@dataclass(frozen=True)
class BehavioralCandidateResult:
    candidate_id: str
    candidate_name: str
    classification: str
    eligible: bool
    eligibility_reason: str
    tested_case_count: int
    compatible_case_count: int
    failed_case_count: int
    blocked_case_count: int
    execution_error_count: int
    counterexamples: tuple[dict[str, object], ...]
    case_differences: tuple[dict[str, object], ...]


@dataclass(frozen=True)
class BehavioralVerificationResult:
    query_function_id: str
    query_name: str
    candidate_results: tuple[BehavioralCandidateResult, ...]
    security_policy: dict[str, object]


class RegisteredBehavioralVerifier:
    """Expose Experiment 05 for exact trusted corpus records only."""

    def __init__(
        self,
        *,
        dataset_dir: Path = DEFAULT_DATASET_DIR,
        timeout_seconds: float = 2.0,
    ) -> None:
        self.dataset_dir = dataset_dir.resolve()
        functions, _, _ = load_validated_dataset(self.dataset_dir)
        self.functions = tuple(functions)
        self.by_id = {item.function_id: item for item in self.functions}
        self.registry = FixtureRegistry(self.dataset_dir)
        self.factory = BehavioralCaseFactory(self.functions, dataset_dir=self.dataset_dir)
        policy = BehavioralExecutionPolicy(timeout_seconds=timeout_seconds)
        comparison_policy = ComparisonPolicy()
        runner = BehavioralRunner(registry=self.registry, policy=policy)
        self.engine = BehavioralCompatibilityEngine(
            runner=runner,
            policy=comparison_policy,
        )
        self.security_policy: dict[str, object] = {
            "default_deny": True,
            "user_source_executed": False,
            "execution_target": "SHA-pinned expanded-v1 registry fixture only",
            "worker": "short-lived CodeMatch Python subprocess",
            "timeout_seconds_per_case_pair": timeout_seconds,
            "os_sandbox_claim": False,
            "minimum_in_domain_cases": comparison_policy.minimum_in_domain_cases,
        }

    def match_registered_source(self, source_code: str) -> FunctionRecord:
        """Map source to one frozen record; outer blank space is ignored only."""
        if not isinstance(source_code, str) or not source_code.strip():
            raise BehavioralVerificationError("Behavioral doğrulama için kod boş olamaz.")
        normalized = source_code.strip()
        matches = [
            item for item in self.functions if item.source_code.strip() == normalized
        ]
        if len(matches) != 1:
            raise BehavioralVerificationError(
                "Behavioral motor yalnız frozen expanded-v1 corpusundaki kayıtlı bir "
                "fonksiyonun değişmemiş kaynak kodunu kabul eder. Serbest veya düzenlenmiş "
                "kod çalıştırılmadı."
            )
        record = matches[0]
        if not self.registry.is_allowed(record.function_id):
            raise BehavioralVerificationError(
                f"Registry fonksiyonu reddetti: {record.function_id}"
            )
        return record

    def verify_candidates(
        self,
        query_source: str,
        candidate_ids: Sequence[str],
    ) -> BehavioralVerificationResult:
        query = self.match_registered_source(query_source)
        if len(candidate_ids) != len(set(candidate_ids)):
            raise BehavioralVerificationError("Behavioral aday kimlikleri benzersiz olmalıdır.")
        results: list[BehavioralCandidateResult] = []
        for candidate_id in candidate_ids:
            candidate = self.by_id.get(candidate_id)
            if candidate is None or not self.registry.is_allowed(candidate_id):
                raise BehavioralVerificationError(
                    f"Aday trusted behavioral registry içinde değil: {candidate_id}"
                )
            eligible, reason = self.factory.eligibility(query.function_id, candidate_id)
            cases = (
                self.factory.make_cases(query.function_id, candidate_id)
                if eligible
                else ()
            )
            pair = self.engine.compare_pair(query.function_id, candidate_id, cases)
            counterexamples = tuple(
                dict(item.counterexample)
                for item in pair.comparisons
                if item.counterexample is not None
            )
            differences = tuple(
                {
                    "case_id": item.case_id,
                    "status": item.status,
                    "differences": list(item.differences),
                }
                for item in pair.comparisons
                if item.differences
            )
            results.append(
                BehavioralCandidateResult(
                    candidate_id=candidate_id,
                    candidate_name=candidate.name,
                    classification=pair.classification,
                    eligible=eligible,
                    eligibility_reason=reason,
                    tested_case_count=pair.tested_case_count,
                    compatible_case_count=pair.compatible_case_count,
                    failed_case_count=pair.failed_case_count,
                    blocked_case_count=pair.blocked_case_count,
                    execution_error_count=pair.execution_error_count,
                    counterexamples=counterexamples,
                    case_differences=differences,
                )
            )
        return BehavioralVerificationResult(
            query_function_id=query.function_id,
            query_name=query.name,
            candidate_results=tuple(results),
            security_policy=dict(self.security_policy),
        )

