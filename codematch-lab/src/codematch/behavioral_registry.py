"""Default-deny registry for immutable, locally audited behavioral fixtures."""

from __future__ import annotations

import ast
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

from .dataset import FunctionRecord, load_validated_dataset
from .embedding_experiment import EXPECTED_DATASET_ARTIFACTS
from .expanded_benchmark import DEFAULT_OUTPUT


EXPECTED_FUNCTIONS_SHA256 = EXPECTED_DATASET_ARTIFACTS["functions.py"]
DATASET_ID = "codematch_experiment_02_expanded_v1"


@dataclass(frozen=True)
class RegistryEntry:
    function_id: str
    name: str
    allowed: bool
    trust_status: str
    trust_reason: str
    source_kind: str
    dataset_id: str
    artifact_path: str
    artifact_sha256: str


def _test_equal(value: Any) -> Any:
    return value


def _test_equal_two(value: Any) -> Any:
    return value


def _test_different(value: Any) -> Any:
    return value + 1


def _test_bool(_value: Any) -> bool:
    return True


def _test_int(_value: Any) -> int:
    return 1


def _test_value_error(_value: Any) -> Any:
    raise ValueError("first diagnostic")


def _test_value_error_other_message(_value: Any) -> Any:
    raise ValueError("different diagnostic")


def _test_type_error(_value: Any) -> Any:
    raise TypeError("different type")


def _test_mutate(values: list[Any]) -> list[Any]:
    values.append("changed")
    return values


def _test_no_mutate(values: list[Any]) -> list[Any]:
    return [*values, "changed"]


def _test_nan(_value: Any) -> float:
    return float("nan")


def _test_pos_inf(_value: Any) -> float:
    return float("inf")


def _test_neg_inf(_value: Any) -> float:
    return float("-inf")


def _test_infinite_loop(_value: Any) -> None:
    while True:
        pass


def _test_crash(_value: Any) -> None:
    os._exit(23)


_TEST_CALLABLES: Mapping[str, Callable[..., Any]] = {
    "behavioral:test:equal": _test_equal,
    "behavioral:test:equal_two": _test_equal_two,
    "behavioral:test:different": _test_different,
    "behavioral:test:bool": _test_bool,
    "behavioral:test:int": _test_int,
    "behavioral:test:value_error": _test_value_error,
    "behavioral:test:value_error_other_message": _test_value_error_other_message,
    "behavioral:test:type_error": _test_type_error,
    "behavioral:test:mutate": _test_mutate,
    "behavioral:test:no_mutate": _test_no_mutate,
    "behavioral:test:nan": _test_nan,
    "behavioral:test:pos_inf": _test_pos_inf,
    "behavioral:test:neg_inf": _test_neg_inf,
    "behavioral:test:infinite_loop": _test_infinite_loop,
    "behavioral:test:crash": _test_crash,
}


class FixtureRegistry:
    """Registry whose production entries are bound to one exact frozen artifact.

    The dataset metadata is necessary but not sufficient for trust. The whole
    corpus, function source hashes, fixed path, dataset ID and fixture source
    SHA must all match. Untrusted repository/user functions are never added.
    """

    def __init__(self, dataset_dir: Path = DEFAULT_OUTPUT) -> None:
        self.dataset_dir = dataset_dir.resolve()
        expected_dir = DEFAULT_OUTPUT.resolve()
        if self.dataset_dir != expected_dir:
            raise ValueError("behavioral v1 accepts only the fixed expanded-v1 fixture directory")
        source_path = self.dataset_dir / "functions.py"
        actual_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
        if actual_hash != EXPECTED_FUNCTIONS_SHA256:
            raise ValueError("trusted fixture source hash mismatch")
        functions, _, _ = load_validated_dataset(self.dataset_dir)
        self._records = {item.function_id: item for item in functions}
        self._entries: dict[str, RegistryEntry] = {}
        relative_path = "datasets/experiment_02/expanded_v1/functions.py"
        for item in functions:
            trusted = (
                item.metadata.get("trusted_local_fixture") is True
                and item.source.dataset == DATASET_ID
                and item.source.path.replace("\\", "/") == relative_path
                and item.source.revision == "expanded_v1"
                and item.source.kind == "experiment"
                and item.source.license_spdx == "LicenseRef-CodeMatch-Research-Fixture"
                and hashlib.sha256(item.source_code.encode("utf-8")).hexdigest() == item.content_sha256
            )
            if not trusted:
                raise ValueError(f"fixture trust proof failed for {item.function_id}")
            self._entries[item.function_id] = RegistryEntry(
                function_id=item.function_id,
                name=item.name,
                allowed=True,
                trust_status="verified_local_fixture",
                trust_reason="fixed path + frozen artifact SHA + record hash + local fixture license",
                source_kind="experiment",
                dataset_id=DATASET_ID,
                artifact_path=relative_path,
                artifact_sha256=EXPECTED_FUNCTIONS_SHA256,
            )
        for function_id in _TEST_CALLABLES:
            self._entries[function_id] = RegistryEntry(
                function_id=function_id,
                name=function_id.rsplit(":", 1)[-1],
                allowed=True,
                trust_status="verified_local_fixture",
                trust_reason="callable is defined explicitly in codematch.behavioral_registry",
                source_kind="test",
                dataset_id="codematch_behavioral_unit_fixtures",
                artifact_path="src/codematch/behavioral_registry.py",
                artifact_sha256="source-controlled-test-fixture",
            )
        self._entries["behavioral:test:untrusted"] = RegistryEntry(
            function_id="behavioral:test:untrusted",
            name="untrusted",
            allowed=False,
            trust_status="untrusted",
            trust_reason="negative security fixture; deliberately absent from callable allowlist",
            source_kind="test",
            dataset_id="codematch_behavioral_unit_fixtures",
            artifact_path="src/codematch/behavioral_registry.py",
            artifact_sha256="source-controlled-test-fixture",
        )

    def entry(self, function_id: str) -> RegistryEntry | None:
        return self._entries.get(function_id)

    def is_allowed(self, function_id: str) -> bool:
        entry = self.entry(function_id)
        return bool(entry and entry.allowed and entry.trust_status == "verified_local_fixture")

    def production_record(self, function_id: str) -> FunctionRecord | None:
        return self._records.get(function_id)

    def entries(self) -> tuple[RegistryEntry, ...]:
        return tuple(self._entries[key] for key in sorted(self._entries))

    def resolve_callable_for_worker(self, function_id: str) -> Callable[..., Any]:
        """Resolve only after the parent has launched the dedicated worker."""
        if not self.is_allowed(function_id):
            raise PermissionError(f"function is not in the trusted execution allowlist: {function_id}")
        if function_id in _TEST_CALLABLES:
            return _TEST_CALLABLES[function_id]
        namespace = _load_frozen_fixture_namespace(self.dataset_dir)
        entry = self._entries[function_id]
        function = namespace.get(entry.name)
        if not callable(function):
            raise LookupError(f"registered fixture callable is missing: {function_id}")
        return function


_SAFE_BUILTINS: Mapping[str, Any] = {
    "ValueError": ValueError,
    "abs": abs, "all": all, "any": any, "bool": bool, "dict": dict,
    "enumerate": enumerate, "filter": filter, "int": int, "len": len,
    "list": list, "map": map, "max": max, "min": min, "next": next,
    "range": range, "reversed": reversed, "set": set, "sorted": sorted,
    "str": str, "sum": sum,
}


def _load_frozen_fixture_namespace(dataset_dir: Path) -> dict[str, Any]:
    """Load one immutable fixture artifact inside the worker only.

    This is not a general source loader. No caller-supplied source, path, module
    or callable name reaches compile/exec. The exact artifact SHA is pinned,
    its top-level AST is restricted, and builtins are reduced to the operations
    required by the audited fixtures. Real sandboxing is still not claimed.
    """
    source_path = dataset_dir / "functions.py"
    source_bytes = source_path.read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != EXPECTED_FUNCTIONS_SHA256:
        raise PermissionError("refusing changed fixture source")
    source = source_bytes.decode("utf-8")
    tree = ast.parse(source, filename=str(source_path))
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.Expr)):
            if isinstance(node, ast.Expr) and not (
                isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
            ):
                raise PermissionError("only a module docstring may be a top-level expression")
            continue
        raise PermissionError(f"disallowed top-level fixture node: {type(node).__name__}")
    forbidden = (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal, ast.ClassDef, ast.AsyncFunctionDef)
    if any(isinstance(node, forbidden) for node in ast.walk(tree)):
        raise PermissionError("fixture AST contains a forbidden construct")
    namespace: dict[str, Any] = {
        "__name__": "codematch_exp02_behavioral_worker_fixture",
        "__builtins__": dict(_SAFE_BUILTINS),
    }
    compiled = compile(tree, str(source_path), "exec")
    exec(compiled, namespace, namespace)
    return namespace
