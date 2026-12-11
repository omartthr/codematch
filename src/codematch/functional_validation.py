"""Controlled execution checks for trusted, locally generated benchmark code."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

from .dataset import load_validated_dataset, read_jsonl
from .expanded_benchmark import DEFAULT_OUTPUT


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESULTS = ROOT / "results" / "experiment_02_expanded_v1"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _outcome(function: Any, raw_args: Sequence[Any]) -> dict[str, Any]:
    args = copy.deepcopy(list(raw_args))
    before = copy.deepcopy(args)
    try:
        result = function(*args)
    except Exception as exc:  # fixture contracts explicitly exercise exceptions
        return {
            "status": "exception",
            "exception": type(exc).__name__,
            "result": None,
            "result_type": None,
            "args_before": before,
            "args_after": args,
        }
    return {
        "status": "return",
        "exception": None,
        "result": result,
        "result_type": type(result).__name__,
        "args_before": before,
        "args_after": args,
    }


def _matches_expected(outcome: Mapping[str, Any], case: Mapping[str, Any]) -> bool:
    if "exception" in case:
        return outcome["status"] == "exception" and outcome["exception"] == case["exception"]
    expected = case.get("expected")
    return (
        outcome["status"] == "return"
        and outcome["result"] == expected
        and outcome["result_type"] == type(expected).__name__
        and outcome["args_before"] == outcome["args_after"]
    )


def _meaningfully_different(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    keys = ("status", "exception", "result", "result_type", "args_after")
    return any(left[key] != right[key] for key in keys)


def validate_functions(
    dataset_dir: Path = DEFAULT_OUTPUT,
    results_dir: Path = DEFAULT_RESULTS,
) -> dict[str, Any]:
    started = time.perf_counter()
    functions, _, _ = load_validated_dataset(dataset_dir)
    manifest = json.loads((dataset_dir / "manifest.json").read_text(encoding="utf-8"))
    source_path = dataset_dir / "functions.py"
    expected_hash = manifest["artifacts"]["functions.py"]
    actual_hash = _sha256(source_path)
    if actual_hash != expected_hash:
        raise ValueError("refusing to execute functions.py: manifest hash mismatch")
    if not all(item.metadata.get("trusted_local_fixture") is True for item in functions):
        raise ValueError("refusing to execute a corpus record not marked trusted_local_fixture")

    source = source_path.read_text(encoding="utf-8")
    compiled = compile(source, str(source_path), "exec")
    namespace: dict[str, Any] = {"__name__": "codematch_exp02_fixture"}
    exec(compiled, namespace, namespace)

    case_rows = {
        row["function_id"]: row
        for _, row in read_jsonl(dataset_dir / "contract_cases.jsonl")
    }
    by_id = {item.function_id: item for item in functions}
    query_by_family = {
        item.family_id: item
        for item in functions
        if item.metadata["role"] == "equivalent_1"
    }
    details: list[dict[str, Any]] = []
    passed = 0
    failed = 0
    executed_cases = 0
    equivalent_checks = 0
    hard_negative_checks = 0

    for function_id, row in case_rows.items():
        record = by_id[function_id]
        function = namespace[record.name]
        for case_index, case in enumerate(row["cases"], 1):
            executed_cases += 1
            if row["case_policy"] == "assert_expected_outcome":
                equivalent_checks += 1
                outcome = _outcome(function, case["args"])
                ok = _matches_expected(outcome, case)
                comparison = {"outcome": outcome, "expected": dict(case)}
            else:
                hard_negative_checks += 1
                reference_record = query_by_family[record.family_id]
                reference = namespace[reference_record.name]
                reference_outcome = _outcome(reference, case["args"])
                candidate_outcome = _outcome(function, case["args"])
                expected_ok = _matches_expected(reference_outcome, case)
                differs = _meaningfully_different(reference_outcome, candidate_outcome)
                ok = expected_ok and differs
                comparison = {
                    "reference_function_id": reference_record.function_id,
                    "reference_outcome": reference_outcome,
                    "candidate_outcome": candidate_outcome,
                    "declared_reference_expected": dict(case),
                    "reference_expected_ok": expected_ok,
                    "counterexample_differs": differs,
                }
            passed += int(ok)
            failed += int(not ok)
            details.append(
                {
                    "function_id": function_id,
                    "family_id": record.family_id,
                    "role": record.metadata["role"],
                    "case_index": case_index,
                    "passed": ok,
                    **comparison,
                }
            )

    missing_cases = sorted(set(by_id) - set(case_rows))
    result = {
        "dataset_id": manifest["dataset_id"],
        "source_sha256": actual_hash,
        "trusted_execution_policy": (
            "Only the locally generated functions.py whose SHA-256 matches the dataset "
            "manifest is compiled and executed. This mechanism is not for untrusted code."
        ),
        "scope_limitation": (
            "Passing finite cases is regression evidence and counterexample evidence; "
            "it is not a proof of equivalence for every possible input."
        ),
        "summary": {
            "function_count": len(functions),
            "functions_with_cases": len(case_rows),
            "missing_case_count": len(missing_cases),
            "executed_case_count": executed_cases,
            "equivalent_contract_checks": equivalent_checks,
            "hard_negative_counterexample_checks": hard_negative_checks,
            "passed": passed,
            "failed": failed,
        },
        "missing_function_ids": missing_cases,
        "duration_seconds": time.perf_counter() - started,
        "details": details,
    }
    results_dir.mkdir(parents=True, exist_ok=True)
    output = results_dir / "functional_validation.json"
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    if failed or missing_cases:
        raise AssertionError(f"functional validation failed; see {output}")
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    args = parser.parse_args(argv)
    result = validate_functions(args.dataset, args.results)
    print(json.dumps(result["summary"], ensure_ascii=False, sort_keys=True))
    print(f"Result: {(args.results / 'functional_validation.json').resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
