"""Internal JSON worker for trusted CodeMatch behavioral fixtures.

This module is launched by :mod:`codematch.behavioral_runner`. It is not an
external service and does not accept module paths, source text or callable
names. A process boundary limits crash/hang impact but is not an OS sandbox.
"""

from __future__ import annotations

import copy
import json
import sys
from typing import Any

from .behavioral_contracts import (
    BehavioralContractError,
    FunctionExecutionResult,
    decode_value,
    deterministic_json,
    encode_value,
    execution_environment,
)
from .behavioral_registry import FixtureRegistry


_REQUEST_KEYS = {
    "operation", "case_id", "query_function_id", "candidate_function_id",
    "args", "kwargs", "protocol_version",
}


def _execute(function_id: str, case_id: str, args_payload: Any, kwargs_payload: Any, registry: FixtureRegistry) -> FunctionExecutionResult:
    args = decode_value(args_payload)
    kwargs = decode_value(kwargs_payload)
    if type(args) is not list or type(kwargs) is not dict:
        raise BehavioralContractError("worker args/kwargs payload has invalid shape")
    function = registry.resolve_callable_for_worker(function_id)
    call_args = copy.deepcopy(args)
    call_kwargs = copy.deepcopy(kwargs)
    before_args = encode_value(copy.deepcopy(call_args))
    before_kwargs = encode_value(copy.deepcopy(call_kwargs))
    try:
        returned = function(*call_args, **call_kwargs)
    except Exception as exc:
        after_args = encode_value(call_args)
        after_kwargs = encode_value(call_kwargs)
        return FunctionExecutionResult(
            function_id=function_id,
            case_id=case_id,
            status="exception",
            return_value=None,
            return_type=None,
            exception_type=type(exc).__name__,
            exception_message=str(exc),
            args_before=before_args,
            args_after=after_args,
            kwargs_before=before_kwargs,
            kwargs_after=after_kwargs,
            mutation_detected=(before_args != after_args or before_kwargs != after_kwargs),
            timeout=False,
            execution_error=None,
            environment=execution_environment(),
        )
    try:
        encoded_return = encode_value(returned)
        after_args = encode_value(call_args)
        after_kwargs = encode_value(call_kwargs)
    except BehavioralContractError as exc:
        return FunctionExecutionResult(
            function_id=function_id,
            case_id=case_id,
            status="execution_error",
            return_value=None,
            return_type=None,
            exception_type=None,
            exception_message=None,
            args_before=before_args,
            args_after=None,
            kwargs_before=before_kwargs,
            kwargs_after=None,
            mutation_detected=None,
            timeout=False,
            execution_error=f"unsupported observable value: {exc}",
            environment=execution_environment(),
        )
    return FunctionExecutionResult(
        function_id=function_id,
        case_id=case_id,
        status="return",
        return_value=encoded_return,
        return_type=type(returned).__name__,
        exception_type=None,
        exception_message=None,
        args_before=before_args,
        args_after=after_args,
        kwargs_before=before_kwargs,
        kwargs_after=after_kwargs,
        mutation_detected=(before_args != after_args or before_kwargs != after_kwargs),
        timeout=False,
        execution_error=None,
        environment=execution_environment(),
    )


def handle_request(request: dict[str, Any]) -> dict[str, Any]:
    if set(request) != _REQUEST_KEYS:
        raise BehavioralContractError("worker request contains missing or unsupported fields")
    if request["operation"] != "compare_pair" or request["protocol_version"] != "1.0":
        raise BehavioralContractError("unsupported worker operation or protocol")
    for field in ("case_id", "query_function_id", "candidate_function_id"):
        if type(request[field]) is not str or not request[field]:
            raise BehavioralContractError(f"invalid worker field: {field}")
    registry = FixtureRegistry()
    # Each call decodes a separate object graph. Query mutation cannot affect
    # candidate input, even though both run in this short-lived worker process.
    query = _execute(
        request["query_function_id"], request["case_id"],
        copy.deepcopy(request["args"]), copy.deepcopy(request["kwargs"]), registry,
    )
    candidate = _execute(
        request["candidate_function_id"], request["case_id"],
        copy.deepcopy(request["args"]), copy.deepcopy(request["kwargs"]), registry,
    )
    return {
        "protocol_version": "1.0",
        "status": "ok",
        "query_result": query.to_dict(),
        "candidate_result": candidate.to_dict(),
    }


def main() -> int:
    try:
        raw = sys.stdin.read()
        request = json.loads(raw)
        if type(request) is not dict:
            raise BehavioralContractError("worker request must be a JSON object")
        response = handle_request(request)
        sys.stdout.write(deterministic_json(response))
        return 0
    except Exception as exc:
        response = {
            "protocol_version": "1.0",
            "status": "worker_error",
            "error_type": type(exc).__name__,
            "error": str(exc),
        }
        sys.stdout.write(deterministic_json(response))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
