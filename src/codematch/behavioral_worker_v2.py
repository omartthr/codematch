"""Internal JSON subprocess worker for Dataset v2 (expanded_v2) behavioral fixtures.

Launched strictly by :mod:`codematch.behavioral_v2.BehavioralRunnerV2`.
Loads ONLY the SHA-pinned, AST-restricted ``expanded_v2/functions.py`` module
with pure-only builtins. Never accepts source text, module paths, or callable
names from callers. Process boundary limits crash/hang impact but is NOT an OS
sandbox.
"""

from __future__ import annotations

import copy
import json
import sys
from typing import Any, Mapping

from .behavioral_contracts import (
    BehavioralContractError,
    FunctionExecutionResult,
    decode_value,
    deterministic_json,
    encode_value,
    execution_environment,
)
from .behavioral_v2 import DatasetV2FixtureRegistry


def _execute_one(
    function_id: str,
    case_id: str,
    args_payload: Any,
    kwargs_payload: Any,
    registry: DatasetV2FixtureRegistry,
    namespace: Mapping[str, Any],
) -> FunctionExecutionResult:
    args = decode_value(args_payload)
    kwargs = decode_value(kwargs_payload)
    if type(args) is not list or type(kwargs) is not dict:
        raise BehavioralContractError("worker v2 args/kwargs payload has invalid shape")
    function = registry.resolve_callable_for_worker(function_id, namespace)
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


def handle_request_v2(request: dict[str, Any]) -> dict[str, Any]:
    if request.get("protocol_version") != "2.0" or request.get("operation") != "compare_pair_batch":
        raise BehavioralContractError("unsupported worker v2 operation or protocol")
    cases = request.get("cases")
    if type(cases) is not list:
        raise BehavioralContractError("worker v2 'cases' must be a list")
    registry = DatasetV2FixtureRegistry()
    namespace = registry.load_namespace_for_worker()
    results = []
    for item in cases:
        if type(item) is not dict:
            raise BehavioralContractError("worker v2 case item must be an object")
        case_id = item["case_id"]
        q_fid = item["query_function_id"]
        c_fid = item["candidate_function_id"]
        q_res = _execute_one(
            q_fid, case_id, copy.deepcopy(item["args"]), copy.deepcopy(item["kwargs"]), registry, namespace
        )
        c_res = _execute_one(
            c_fid, case_id, copy.deepcopy(item["args"]), copy.deepcopy(item["kwargs"]), registry, namespace
        )
        results.append(
            {
                "case_id": case_id,
                "query_result": q_res.to_dict(),
                "candidate_result": c_res.to_dict(),
            }
        )
    return {
        "protocol_version": "2.0",
        "status": "ok",
        "results": results,
    }


def main() -> int:
    try:
        raw = sys.stdin.read()
        request = json.loads(raw)
        if type(request) is not dict:
            raise BehavioralContractError("worker v2 request must be a JSON object")
        response = handle_request_v2(request)
        sys.stdout.write(deterministic_json(response))
        return 0
    except Exception as exc:
        response = {
            "protocol_version": "2.0",
            "status": "worker_error",
            "error_type": type(exc).__name__,
            "error": str(exc),
        }
        sys.stdout.write(deterministic_json(response))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
