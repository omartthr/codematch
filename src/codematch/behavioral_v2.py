"""Behavioral Engine v1.5 integration for Dataset v2 (expanded_v2).

Preserves the exact security boundary of Behavioral Engine v1/v1.5:
- Default-deny registry bound to fixed ``datasets/experiment_06b/expanded_v2`` path
- SHA-256 verification of ``functions.py`` against ``dataset_manifest.json``
- Per-record ``content_sha256``, license, and ``execution_eligibility`` gating
- Quarantined and unreviewed external functions are strictly denied
- Restricted AST & pure-only builtins inside short-lived subprocess worker
- Worker is explicitly NOT claimed to be an OS sandbox
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import random
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from .behavioral_comparison import (
    ComparisonPolicy,
    compare_execution_results,
)
from .behavioral_contracts import (
    BehavioralTestCase,
    CaseComparison,
    ExpectedOutcome,
    FunctionExecutionResult,
    PairCompatibilityResult,
    Provenance,
    deterministic_json,
    encode_value,
    execution_environment,
)
from .behavioral_registry import RegistryEntry
from .behavioral_runner import BehavioralExecutionPolicy, PairExecution
from .dataset import FunctionRecord, load_validated_dataset, read_jsonl
from .dataset_v2_builder import DEFAULT_V2_OUTPUT
from .dataset_v2_schema import ALLOWED_LICENSES, DATASET_V2_ID, DATASET_V2_REVISION


ROOT = Path(__file__).resolve().parents[2]
CONTRACT_V2_REVISION = "expanded_v2+generator_v1_5"

_SAFE_BUILTINS_V2: Mapping[str, Any] = {
    "ValueError": ValueError,
    "TypeError": TypeError,
    "KeyError": KeyError,
    "IndexError": IndexError,
    "ZeroDivisionError": ZeroDivisionError,
    "abs": abs,
    "all": all,
    "any": any,
    "bin": bin,
    "bool": bool,
    "chr": chr,
    "dict": dict,
    "divmod": divmod,
    "enumerate": enumerate,
    "filter": filter,
    "float": float,
    "int": int,
    "isinstance": isinstance,
    "len": len,
    "list": list,
    "map": map,
    "max": max,
    "min": min,
    "next": next,
    "ord": ord,
    "pow": pow,
    "range": range,
    "reversed": reversed,
    "round": round,
    "set": set,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "type": type,
    "zip": zip,
}


class DatasetV2FixtureRegistry:
    """Default-deny execution registry pinned to datasets/experiment_06b/expanded_v2."""

    def __init__(self, dataset_dir: Path = DEFAULT_V2_OUTPUT) -> None:
        self.dataset_dir = dataset_dir.resolve()
        expected_dir = DEFAULT_V2_OUTPUT.resolve()
        if self.dataset_dir != expected_dir:
            raise ValueError("DatasetV2FixtureRegistry accepts only the fixed expanded_v2 directory")
        manifest_path = self.dataset_dir / "dataset_manifest.json"
        if not manifest_path.is_file():
            raise FileNotFoundError(f"missing dataset_manifest.json in {self.dataset_dir}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected_sha = manifest["artifacts"]["functions.py"]
        source_path = self.dataset_dir / "functions.py"
        actual_sha = hashlib.sha256(source_path.read_bytes()).hexdigest()
        if actual_sha != expected_sha:
            raise ValueError("expanded_v2 functions.py SHA-256 mismatch against dataset_manifest.json")
        self.functions_sha256 = actual_sha
        functions, _, _ = load_validated_dataset(self.dataset_dir)
        self._records: dict[str, FunctionRecord] = {item.function_id: item for item in functions}
        self._entries: dict[str, RegistryEntry] = {}
        rel_path = "datasets/experiment_06b/expanded_v2/functions.py"
        for item in functions:
            meta = item.metadata
            is_local_source = meta.get("source_type") in {
                "carried_from_expanded_v1",
                "controlled_synthetic",
            }
            lic_ok = item.source.license_spdx in ALLOWED_LICENSES
            hash_ok = hashlib.sha256(item.source_code.encode("utf-8")).hexdigest() == item.content_sha256
            eligible = (
                is_local_source
                and lic_ok
                and hash_ok
                and meta.get("trusted_local_fixture") is True
                and meta.get("execution_eligibility") == "eligible_verified_local_fixture"
                and meta.get("review_status") != "quarantined"
                and item.source.dataset == DATASET_V2_ID
                and item.source.revision == DATASET_V2_REVISION
                and item.source.path.replace("\\", "/") == rel_path
            )
            self._entries[item.function_id] = RegistryEntry(
                function_id=item.function_id,
                name=item.name,
                allowed=eligible,
                trust_status="verified_local_fixture" if eligible else "blocked",
                trust_reason=(
                    "fixed expanded_v2 path + manifest SHA + record hash + approved local fixture license"
                    if eligible
                    else f"default-deny blocked (review_status={meta.get('review_status')}, eligibility={meta.get('execution_eligibility')})"
                ),
                source_kind=str(meta.get("source_type")),
                dataset_id=DATASET_V2_ID,
                artifact_path=rel_path,
                artifact_sha256=actual_sha,
            )

    def entry(self, function_id: str) -> RegistryEntry | None:
        return self._entries.get(function_id)

    def is_allowed(self, function_id: str) -> bool:
        entry = self._entries.get(function_id)
        return bool(entry and entry.allowed and entry.trust_status == "verified_local_fixture")

    def record(self, function_id: str) -> FunctionRecord | None:
        return self._records.get(function_id)

    def load_namespace_for_worker(self) -> dict[str, Any]:
        """Load restricted-AST expanded_v2 functions namespace inside worker only."""
        source_path = self.dataset_dir / "functions.py"
        source_bytes = source_path.read_bytes()
        if hashlib.sha256(source_bytes).hexdigest() != self.functions_sha256:
            raise PermissionError("refusing modified expanded_v2 functions.py")
        source = source_bytes.decode("utf-8")
        tree = ast.parse(source, filename=str(source_path))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.Expr)):
                if isinstance(node, ast.Expr) and not (
                    isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
                ):
                    raise PermissionError("only module docstring may be a top-level expression")
                continue
            raise PermissionError(f"disallowed top-level node: {type(node).__name__}")
        forbidden = (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal, ast.ClassDef, ast.AsyncFunctionDef)
        if any(isinstance(node, forbidden) for node in ast.walk(tree)):
            raise PermissionError("expanded_v2 AST contains a forbidden construct")
        namespace: dict[str, Any] = {
            "__name__": "codematch_exp06b_behavioral_worker_fixture",
            "__builtins__": dict(_SAFE_BUILTINS_V2),
        }
        compiled = compile(tree, str(source_path), "exec")
        exec(compiled, namespace, namespace)
        return namespace

    def resolve_callable_for_worker(
        self,
        function_id: str,
        namespace: Mapping[str, Any],
    ) -> Callable[..., Any]:
        if not self.is_allowed(function_id):
            raise PermissionError(f"function is denied by default-deny v2 registry: {function_id}")
        entry = self._entries[function_id]
        fn = namespace.get(entry.name)
        if not callable(fn):
            raise LookupError(f"callable missing in expanded_v2 namespace: {function_id}")
        return fn


def _synthetic_result(
    function_id: str,
    case_id: str,
    status: str,
    reason: str,
    *,
    timeout: bool = False,
) -> FunctionExecutionResult:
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


class BehavioralRunnerV2:
    """Short-lived subprocess runner for Dataset v2 with configurable batching."""

    def __init__(
        self,
        *,
        registry: DatasetV2FixtureRegistry | None = None,
        policy: BehavioralExecutionPolicy | None = None,
        batch_size: int = 32,
    ) -> None:
        if batch_size < 1:
            raise ValueError("batch_size must be positive")
        self.registry = registry or DatasetV2FixtureRegistry()
        self.policy = policy or BehavioralExecutionPolicy(timeout_seconds=5.0)
        self.batch_size = batch_size

    def _run_worker(self, request: Mapping[str, Any], timeout: float) -> tuple[int, str, str, bool]:
        env = os.environ.copy()
        src = str(ROOT / "src")
        env["PYTHONPATH"] = src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env["PYTHONIOENCODING"] = "utf-8"
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            completed = subprocess.run(
                [sys.executable, "-m", "codematch.behavioral_worker_v2"],
                input=deterministic_json(dict(request)),
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=timeout,
                cwd=ROOT,
                env=env,
                creationflags=creationflags,
                check=False,
            )
            return completed.returncode, completed.stdout, completed.stderr, False
        except subprocess.TimeoutExpired:
            return -1, "", f"worker exceeded {timeout:g}s timeout", True

    def execute_cases_batch(self, cases: Sequence[BehavioralTestCase]) -> list[PairExecution]:
        """Execute a sequence of cases in controlled batches, isolating errors/timeouts."""
        if not cases:
            return []
        results: list[PairExecution] = []
        for start in range(0, len(cases), self.batch_size):
            chunk = cases[start : start + self.batch_size]
            results.extend(self._execute_chunk(chunk))
        return results

    def _execute_chunk(self, chunk: Sequence[BehavioralTestCase]) -> list[PairExecution]:
        allowed_cases: list[tuple[int, BehavioralTestCase]] = []
        outputs: dict[int, PairExecution] = {}

        for idx, case in enumerate(chunk):
            denied = [
                fid
                for fid in (case.query_function_id, case.candidate_function_id)
                if not self.registry.is_allowed(fid)
            ]
            if denied:
                reason = "default-deny v2 registry rejected: " + ", ".join(denied)
                outputs[idx] = PairExecution(
                    _synthetic_result(case.query_function_id, case.case_id, "blocked", reason),
                    _synthetic_result(case.candidate_function_id, case.case_id, "blocked", reason),
                    True,
                    reason,
                )
            else:
                allowed_cases.append((idx, case))

        if not allowed_cases:
            return [outputs[i] for i in range(len(chunk))]

        payload = {
            "operation": "compare_pair_batch",
            "protocol_version": "2.0",
            "cases": [
                {
                    "case_id": case.case_id,
                    "query_function_id": case.query_function_id,
                    "candidate_function_id": case.candidate_function_id,
                    "args": encode_value(list(case.args)),
                    "kwargs": encode_value(dict(case.kwargs)),
                }
                for _, case in allowed_cases
            ],
        }
        code, stdout, stderr, timed_out = self._run_worker(payload, timeout=self.policy.timeout_seconds)
        if not timed_out and code == 0:
            try:
                resp = json.loads(stdout)
                if resp.get("status") == "ok" and len(resp.get("results", [])) == len(allowed_cases):
                    for (idx, _), item in zip(allowed_cases, resp["results"]):
                        outputs[idx] = PairExecution(
                            FunctionExecutionResult(**dict(item["query_result"])),
                            FunctionExecutionResult(**dict(item["candidate_result"])),
                            False,
                            None,
                        )
                    return [outputs[i] for i in range(len(chunk))]
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                pass

        # Fallback: isolate individually if batch crashed or timed out
        if len(allowed_cases) > 1:
            for idx, case in allowed_cases:
                outputs[idx] = self._execute_single(case)
            return [outputs[i] for i in range(len(chunk))]

        idx, case = allowed_cases[0]
        if timed_out:
            reason = f"worker exceeded {self.policy.timeout_seconds:g}s timeout and was terminated"
            outputs[idx] = PairExecution(
                _synthetic_result(case.query_function_id, case.case_id, "timeout", reason, timeout=True),
                _synthetic_result(case.candidate_function_id, case.case_id, "timeout", reason, timeout=True),
                False,
                None,
            )
        else:
            diag = (stdout.strip() or stderr.strip())[:400]
            reason = f"worker exited with code {code}: {diag}"
            outputs[idx] = PairExecution(
                _synthetic_result(case.query_function_id, case.case_id, "execution_error", reason),
                _synthetic_result(case.candidate_function_id, case.case_id, "execution_error", reason),
                False,
                None,
            )
        return [outputs[i] for i in range(len(chunk))]

    def _execute_single(self, case: BehavioralTestCase) -> PairExecution:
        return self._execute_chunk([case])[0]


# =============================================================================
# Domain-aware v2 test case generation & domain checking
# =============================================================================

_DOMAIN_COMPATIBLE_SUPERSETS: Mapping[str, frozenset[str]] = {
    "int_list_nonempty": frozenset({"int_list", "int_list_nonempty", "int_list_two_distinct"}),
    "int_list": frozenset({"int_list", "int_list_nonempty", "int_list_two_distinct"}),
    "int_list_two_distinct": frozenset({"int_list", "int_list_nonempty", "int_list_two_distinct"}),
    "string": frozenset({"string", "alpha_string", "snake_string", "camel_string", "paren_string", "binary_string"}),
    "alpha_string": frozenset({"string", "alpha_string"}),
    "snake_string": frozenset({"string", "snake_string"}),
    "camel_string": frozenset({"string", "camel_string"}),
    "paren_string": frozenset({"string", "paren_string"}),
    "binary_string": frozenset({"string", "binary_string"}),
    "nonneg_int": frozenset({"nonneg_int", "small_nonneg_int", "single_int", "year_int"}),
    "small_nonneg_int": frozenset({"nonneg_int", "small_nonneg_int", "single_int"}),
    "single_int": frozenset({"nonneg_int", "small_nonneg_int", "single_int", "year_int"}),
    "two_int_lists": frozenset({"two_int_lists", "two_equal_int_lists", "two_sorted_int_lists"}),
    "two_equal_int_lists": frozenset({"two_int_lists", "two_equal_int_lists", "two_sorted_int_lists"}),
    "two_sorted_int_lists": frozenset({"two_int_lists", "two_equal_int_lists", "two_sorted_int_lists"}),
    "int_list_and_int": frozenset({"int_list_and_int", "sorted_unique_int_list_and_int", "sorted_int_list_and_int", "int_list_and_nonneg_int", "int_list_and_pos_int"}),
    "sorted_unique_int_list_and_int": frozenset({"int_list_and_int", "sorted_unique_int_list_and_int", "sorted_int_list_and_int"}),
    "sorted_int_list_and_int": frozenset({"int_list_and_int", "sorted_unique_int_list_and_int", "sorted_int_list_and_int"}),
    "int_list_and_nonneg_int": frozenset({"int_list_and_int", "int_list_and_nonneg_int", "int_list_and_pos_int"}),
    "int_list_and_pos_int": frozenset({"int_list_and_int", "int_list_and_nonneg_int", "int_list_and_pos_int"}),
    "rect_int_matrix": frozenset({"rect_int_matrix", "square_int_matrix"}),
    "square_int_matrix": frozenset({"rect_int_matrix", "square_int_matrix"}),
}


def v2_domain_kind(record: FunctionRecord) -> str:
    return str(record.metadata.get("domain_kind") or "unknown")


def v2_domain_relation(query: FunctionRecord, candidate: FunctionRecord) -> str:
    q_kind = v2_domain_kind(query)
    c_kind = v2_domain_kind(candidate)
    if q_kind == "unknown" or c_kind == "unknown":
        return "domain_unknown"
    if q_kind == c_kind:
        return "same_declared_domain"
    if c_kind in _DOMAIN_COMPATIBLE_SUPERSETS.get(q_kind, frozenset()):
        return "different_declared_domains"
    return "disjoint_declared_domains"


def _arg_valid_for_domain(kind: str, args: tuple[Any, ...]) -> bool | None:
    if kind == "int_list":
        return len(args) == 1 and type(args[0]) is list and all(type(x) is int for x in args[0])
    if kind == "int_list_nonempty":
        return len(args) == 1 and type(args[0]) is list and len(args[0]) > 0 and all(type(x) is int for x in args[0])
    if kind == "int_list_two_distinct":
        return (
            len(args) == 1
            and type(args[0]) is list
            and all(type(x) is int for x in args[0])
            and len(set(args[0])) >= 2
        )
    if kind == "string":
        return len(args) == 1 and type(args[0]) is str
    if kind == "alpha_string":
        return len(args) == 1 and type(args[0]) is str and all(("a" <= c <= "z" or "A" <= c <= "Z") for c in args[0])
    if kind == "snake_string":
        return len(args) == 1 and type(args[0]) is str and (args[0] == "" or all(p.islower() and p.isalpha() for p in args[0].split("_")))
    if kind == "camel_string":
        return len(args) == 1 and type(args[0]) is str and (args[0] == "" or (args[0][0].islower() and args[0].isalpha()))
    if kind == "paren_string":
        return len(args) == 1 and type(args[0]) is str and all(c in "()" for c in args[0])
    if kind == "binary_string":
        return len(args) == 1 and type(args[0]) is str and len(args[0]) > 0 and all(c in "01" for c in args[0])
    if kind == "single_int":
        return len(args) == 1 and type(args[0]) is int
    if kind == "year_int":
        return len(args) == 1 and type(args[0]) is int and args[0] >= 1
    if kind == "nonneg_int":
        return len(args) == 1 and type(args[0]) is int and args[0] >= 0
    if kind == "small_nonneg_int":
        return len(args) == 1 and type(args[0]) is int and 0 <= args[0] <= 12
    if kind == "two_int_lists":
        return len(args) == 2 and all(type(a) is list and all(type(x) is int for x in a) for a in args)
    if kind == "two_equal_int_lists":
        return (
            len(args) == 2
            and all(type(a) is list and all(type(x) is int for x in a) for a in args)
            and len(args[0]) == len(args[1])
        )
    if kind == "two_sorted_int_lists":
        return (
            len(args) == 2
            and all(type(a) is list and all(type(x) is int for x in a) for a in args)
            and args[0] == sorted(args[0])
            and args[1] == sorted(args[1])
        )
    if kind == "int_list_and_int":
        return len(args) == 2 and type(args[0]) is list and all(type(x) is int for x in args[0]) and type(args[1]) is int
    if kind == "sorted_unique_int_list_and_int":
        return (
            len(args) == 2
            and type(args[0]) is list
            and all(type(x) is int for x in args[0])
            and args[0] == sorted(set(args[0]))
            and type(args[1]) is int
        )
    if kind == "sorted_int_list_and_int":
        return (
            len(args) == 2
            and type(args[0]) is list
            and all(type(x) is int for x in args[0])
            and args[0] == sorted(args[0])
            and type(args[1]) is int
        )
    if kind == "int_list_and_nonneg_int":
        return len(args) == 2 and type(args[0]) is list and all(type(x) is int for x in args[0]) and type(args[1]) is int and args[1] >= 0
    if kind == "int_list_and_pos_int":
        return len(args) == 2 and type(args[0]) is list and all(type(x) is int for x in args[0]) and type(args[1]) is int and args[1] > 0
    if kind == "rect_int_matrix":
        if len(args) != 1 or type(args[0]) is not list:
            return False
        m = args[0]
        if not m:
            return True
        if not all(type(r) is list and all(type(x) is int for x in r) for r in m):
            return False
        w = len(m[0])
        return all(len(r) == w for r in m)
    if kind == "square_int_matrix":
        if len(args) != 1 or type(args[0]) is not list:
            return False
        m = args[0]
        n = len(m)
        return all(type(r) is list and len(r) == n and all(type(x) is int for x in r) for r in m)
    return None


def v2_input_domain_status(query: FunctionRecord, candidate: FunctionRecord, args: tuple[Any, ...]) -> str:
    q_kind = v2_domain_kind(query)
    c_kind = v2_domain_kind(candidate)
    if len(query.parameters) != len(candidate.parameters):
        return "out_of_domain"
    q_valid = _arg_valid_for_domain(q_kind, args)
    c_valid = _arg_valid_for_domain(c_kind, args)
    if q_valid is None or c_valid is None:
        if q_kind == c_kind and q_kind != "unknown":
            return "valid_shared_domain"
        return "domain_unknown"
    if q_valid and c_valid:
        return "valid_shared_domain"
    if q_valid:
        return "query_only_valid"
    if c_valid:
        return "candidate_only_valid"
    return "out_of_domain"


def _domain_probes(domain_kind: str, seed: int) -> list[tuple[str, tuple[Any, ...]]]:
    rng = random.Random(seed)
    if domain_kind in {"int_list", "int_list_nonempty", "int_list_two_distinct"}:
        return [
            ("normal_input", ([2, 9, 4],)),
            ("negative_values", ([-5, -1, -9],)),
            ("duplicate_values", ([3, 3, 8, 3],)),
            ("boundary_input", ([0, 1, -1],)),
            ("single_element_input", ([7],)),
            ("empty_input", ([],)),
            ("normal_input", (rng.sample(range(-15, 16), 4),)),
        ]
    if domain_kind in {"string"}:
        return [
            ("normal_input", ("Hello, World!",)),
            ("boundary_input", ("",)),
            ("normal_input", ("  ab  cd  ",)),
            ("boundary_input", ("Level",)),
        ]
    if domain_kind in {"int_list_and_int", "sorted_unique_int_list_and_int", "sorted_int_list_and_int", "int_list_and_nonneg_int", "int_list_and_pos_int"}:
        return [
            ("normal_input", ([1, 3, 5, 8], 3)),
            ("normal_input", ([1, 2, 2, 4], 2)),
            ("boundary_input", ([1, 3, 5], 5)),
            ("boundary_input", ([], 1)),
        ]
    if domain_kind in {"two_int_lists", "two_equal_int_lists", "two_sorted_int_lists"}:
        return [
            ("normal_input", ([1, 2, 3], [2, 3, 4])),
            ("boundary_input", ([], [])),
            ("normal_input", ([1, 3], [2, 4])),
        ]
    if domain_kind in {"rect_int_matrix", "square_int_matrix"}:
        return [
            ("normal_input", ([[1, 2], [9, 4]],)),
            ("boundary_input", ([],)),
            ("normal_input", ([[1, 0], [0, 1]],)),
        ]
    return []


class V2CaseFactory:
    """Contract-aware deterministic test case factory for Dataset v2."""

    def __init__(self, dataset_dir: Path = DEFAULT_V2_OUTPUT) -> None:
        self.dataset_dir = dataset_dir.resolve()
        manifest = json.loads((self.dataset_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
        self.artifact_sha256 = manifest["artifacts"]["contract_cases.jsonl"]
        self._cases_by_fid: dict[str, list[dict[str, Any]]] = {}
        for _, row in read_jsonl(self.dataset_dir / "contract_cases.jsonl"):
            self._cases_by_fid[row["function_id"]] = list(row["cases"])

    def generate_pair_cases(
        self,
        query: FunctionRecord,
        candidate: FunctionRecord,
        *,
        seed: int = 1506,
    ) -> tuple[BehavioralTestCase, ...]:
        if len(query.parameters) != len(candidate.parameters):
            return ()
        provenance = Provenance(
            source_kind="experiment",
            dataset_id=DATASET_V2_ID,
            artifact_path="datasets/experiment_06b/expanded_v2/contract_cases.jsonl",
            artifact_sha256=self.artifact_sha256,
            trust_status="verified_local_fixture",
            trust_reason="expanded_v2 contract cases + deterministic domain probes",
        )

        raw_inputs: list[tuple[str, tuple[Any, ...], ExpectedOutcome | None, str]] = []
        # Collect query contract cases
        for idx, row in enumerate(self._cases_by_fid.get(query.function_id, [])):
            cat = "boundary_input" if idx > 0 else "normal_input"
            if "exception" in row:
                exp = ExpectedOutcome(exception_type=str(row["exception"]), mutation_expected=False)
                cat = "exception_triggering_input"
            else:
                exp = ExpectedOutcome(
                    return_value=row.get("expected"),
                    return_value_present=True,
                    return_type=type(row.get("expected")).__name__,
                    mutation_expected=False,
                )
            raw_inputs.append((cat, tuple(row["args"]), exp, "query_contract_case"))

        # Collect candidate contract cases / counterexample probes
        for row in self._cases_by_fid.get(candidate.function_id, []):
            raw_inputs.append(("unusual_valid_input", tuple(row["args"]), None, "candidate_contract_case"))

        # Add deterministic domain probes when domains share a compatible family
        rel = v2_domain_relation(query, candidate)
        if rel in {"same_declared_domain", "different_declared_domains"}:
            for cat, args in _domain_probes(v2_domain_kind(query), seed):
                raw_inputs.append((cat, args, None, "deterministic_domain_probe"))

        seen: set[str] = set()
        output: list[BehavioralTestCase] = []
        for cat, args, expected, origin in raw_inputs:
            key = deterministic_json({"args": encode_value(list(args)), "kwargs": encode_value({})})
            if key in seen:
                continue
            seen.add(key)
            status = v2_input_domain_status(query, candidate, args)
            # Exception-input contract cases from the SAME family are explicitly part of the declared exception contract
            if status in {"out_of_domain"} and cat == "exception_triggering_input" and query.family_id == candidate.family_id:
                status = "valid_shared_domain"
            digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
            output.append(
                BehavioralTestCase(
                    case_id=f"exp06b:{query.name}:{candidate.name}:{digest}",
                    query_function_id=query.function_id,
                    candidate_function_id=candidate.function_id,
                    args=args,
                    kwargs={},
                    category=cat,
                    input_domain=query.input_contract or "",
                    in_domain=(status == "valid_shared_domain"),
                    expected=expected if query.family_id == candidate.family_id else None,
                    execution_policy="default_deny_verified_local_fixture_worker_v2",
                    provenance=provenance,
                    metadata={
                        "input_domain_status": status,
                        "case_origin": origin,
                        "generation_strategy": "v2_contract_cases_and_domain_probes",
                        "generation_seed": seed,
                        "contract_revision": CONTRACT_V2_REVISION,
                        "expected_observation_scope": "return_type_value_exception_mutation",
                    },
                )
            )
        return tuple(output)


class BehavioralEngineV2:
    """Batched Behavioral Compatibility Engine v1.5 for Dataset v2."""

    def __init__(
        self,
        *,
        runner: BehavioralRunnerV2 | None = None,
        policy: ComparisonPolicy | None = None,
    ) -> None:
        self.runner = runner or BehavioralRunnerV2()
        self.policy = policy or ComparisonPolicy()

    def compare_pairs_batched(
        self,
        pair_cases: Sequence[tuple[str, str, Sequence[BehavioralTestCase]]],
    ) -> list[PairCompatibilityResult]:
        """Run all in-domain cases across many pairs in batched worker subprocesses."""
        flat_in_domain: list[BehavioralTestCase] = []
        case_positions: list[tuple[int, int, BehavioralTestCase]] = []

        for pair_idx, (q_id, c_id, cases) in enumerate(pair_cases):
            for case_idx, case in enumerate(cases):
                if case.query_function_id != q_id or case.candidate_function_id != c_id:
                    raise ValueError("behavioral cases do not match pair IDs")
                if case.in_domain:
                    case_positions.append((pair_idx, case_idx, case))
                    flat_in_domain.append(case)

        executions = self.runner.execute_cases_batch(flat_in_domain)
        exec_lookup: dict[tuple[int, int], PairExecution] = {}
        for (pair_idx, case_idx, _), execution in zip(case_positions, executions):
            exec_lookup[(pair_idx, case_idx)] = execution

        results: list[PairCompatibilityResult] = []
        for pair_idx, (q_id, c_id, cases) in enumerate(pair_cases):
            comparisons: list[CaseComparison] = []
            for case_idx, case in enumerate(cases):
                if not case.in_domain:
                    q_res = _synthetic_result(q_id, case.case_id, "not_executed_out_of_domain", "")
                    c_res = _synthetic_result(c_id, case.case_id, "not_executed_out_of_domain", "")
                    comparisons.append(
                        CaseComparison(
                            case.case_id,
                            "ignored_out_of_domain",
                            (),
                            q_res,
                            c_res,
                            None,
                            None,
                            None,
                        )
                    )
                    continue
                execution = exec_lookup[(pair_idx, case_idx)]
                comparisons.append(
                    compare_execution_results(
                        case,
                        execution.query_result,
                        execution.candidate_result,
                        self.policy,
                    )
                )

            statuses = [item.status for item in comparisons]
            in_domain_count = sum(s != "ignored_out_of_domain" for s in statuses)
            if "incompatible" in statuses:
                classification = "incompatible"
            elif "execution_blocked" in statuses:
                classification = "execution_blocked"
            elif "execution_error" in statuses:
                classification = "execution_error"
            elif in_domain_count < self.policy.minimum_in_domain_cases:
                classification = "insufficient_evidence"
            elif statuses and all(s in {"compatible", "ignored_out_of_domain"} for s in statuses):
                classification = "compatible_on_tested_inputs"
            else:
                classification = "insufficient_evidence"

            results.append(
                PairCompatibilityResult(
                    query_function_id=q_id,
                    candidate_function_id=c_id,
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
            )
        return results
