"""Parent-side process supervision for trusted behavioral execution."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .behavioral_contracts import (
    BehavioralTestCase,
    FunctionExecutionResult,
    deterministic_json,
    encode_value,
    execution_environment,
)
from .behavioral_registry import FixtureRegistry


ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class BehavioralExecutionPolicy:
    timeout_seconds: float = 2.0
    default_deny: bool = True
    require_verified_local_fixture: bool = True
    allow_untrusted_code: bool = False
    worker_is_os_sandbox: bool = False

    def __post_init__(self) -> None:
        if not 0.05 <= self.timeout_seconds <= 10.0:
            raise ValueError("behavioral timeout must be between 0.05 and 10 seconds")
        if not self.default_deny or self.allow_untrusted_code or self.worker_is_os_sandbox:
            raise ValueError("behavioral v1 policy must remain default-deny and trusted-fixture-only")


@dataclass(frozen=True)
class PairExecution:
    query_result: FunctionExecutionResult
    candidate_result: FunctionExecutionResult
    blocked: bool
    block_reason: str | None


def _result_from_dict(data: Mapping[str, Any]) -> FunctionExecutionResult:
    return FunctionExecutionResult(**dict(data))


def _synthetic_result(function_id: str, case_id: str, status: str, reason: str, *, timeout: bool = False) -> FunctionExecutionResult:
    return FunctionExecutionResult(
        function_id=function_id,
        case_id=case_id,
        status=status,
        return_value=None,
        return_type=None,
        exception_type=None,
        exception_message=None,
        args_before=None,
        args_after=None,
        kwargs_before=None,
        kwargs_after=None,
        mutation_detected=None,
        timeout=timeout,
        execution_error=reason,
        environment=execution_environment(),
    )


class BehavioralRunner:
    def __init__(
        self,
        *,
        registry: FixtureRegistry | None = None,
        policy: BehavioralExecutionPolicy | None = None,
    ) -> None:
        self.registry = registry or FixtureRegistry()
        self.policy = policy or BehavioralExecutionPolicy()

    def execute_case(self, case: BehavioralTestCase) -> PairExecution:
        denied = [
            function_id
            for function_id in (case.query_function_id, case.candidate_function_id)
            if not self.registry.is_allowed(function_id)
        ]
        if denied:
            reason = "default-deny registry rejected: " + ", ".join(denied)
            return PairExecution(
                _synthetic_result(case.query_function_id, case.case_id, "blocked", reason),
                _synthetic_result(case.candidate_function_id, case.case_id, "blocked", reason),
                True,
                reason,
            )
        request = {
            "operation": "compare_pair",
            "case_id": case.case_id,
            "query_function_id": case.query_function_id,
            "candidate_function_id": case.candidate_function_id,
            "args": encode_value(list(case.args)),
            "kwargs": encode_value(dict(case.kwargs)),
            "protocol_version": "1.0",
        }
        env = os.environ.copy()
        src = str(ROOT / "src")
        env["PYTHONPATH"] = src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env["PYTHONIOENCODING"] = "utf-8"
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            completed = subprocess.run(
                [sys.executable, "-m", "codematch.behavioral_worker"],
                input=deterministic_json(request),
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=self.policy.timeout_seconds,
                cwd=ROOT,
                env=env,
                creationflags=creationflags,
                check=False,
            )
        except subprocess.TimeoutExpired:
            reason = f"worker exceeded {self.policy.timeout_seconds:g}s timeout and was terminated"
            return PairExecution(
                _synthetic_result(case.query_function_id, case.case_id, "timeout", reason, timeout=True),
                _synthetic_result(case.candidate_function_id, case.case_id, "timeout", reason, timeout=True),
                False,
                None,
            )
        if completed.returncode != 0:
            diagnostic = completed.stdout.strip() or completed.stderr.strip()
            reason = f"worker exited with code {completed.returncode}: {diagnostic[:500]}"
            return PairExecution(
                _synthetic_result(case.query_function_id, case.case_id, "execution_error", reason),
                _synthetic_result(case.candidate_function_id, case.case_id, "execution_error", reason),
                False,
                None,
            )
        try:
            response = json.loads(completed.stdout)
            if response.get("status") != "ok":
                raise ValueError(f"worker returned status {response.get('status')!r}")
            query = _result_from_dict(response["query_result"])
            candidate = _result_from_dict(response["candidate_result"])
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            reason = f"invalid worker response: {exc}"
            return PairExecution(
                _synthetic_result(case.query_function_id, case.case_id, "execution_error", reason),
                _synthetic_result(case.candidate_function_id, case.case_id, "execution_error", reason),
                False,
                None,
            )
        return PairExecution(query, candidate, False, None)
