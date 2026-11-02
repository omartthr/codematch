"""Conservative static functional evidence for hybrid code retrieval.

These features are ranking signals, not proofs of semantic equivalence. Evidence
that cannot be inferred safely from syntax is represented as unknown (``None``).
"""

from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from typing import Any


MUTATING_METHODS = frozenset(
    {"append", "extend", "insert", "pop", "remove", "clear", "sort", "reverse", "update", "setdefault"}
)


@dataclass(frozen=True)
class StaticFunctionFeatures:
    operators: tuple[str, ...]
    calls: tuple[str, ...]
    parameter_count: int
    has_varargs: bool
    return_types: tuple[str, ...] | None
    literals: tuple[str, ...]
    mutations: tuple[str, ...]
    exceptions: tuple[str, ...] | None
    branch_count: int
    loop_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class StaticSimilarity:
    operator_api_score: float
    io_side_effect_score: float
    control_flow_score: float
    full_static_score: float
    known_components: tuple[str, ...]
    unknown_components: tuple[str, ...]


def _call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _call_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return None


def _return_type(node: ast.AST | None) -> str | None:
    if node is None or isinstance(node, ast.Constant) and node.value is None:
        return "none"
    if isinstance(node, ast.Constant):
        return type(node.value).__name__
    if isinstance(node, (ast.List, ast.ListComp)):
        return "list"
    if isinstance(node, (ast.Dict, ast.DictComp)):
        return "dict"
    if isinstance(node, (ast.Set, ast.SetComp)):
        return "set"
    if isinstance(node, (ast.Tuple,)):
        return "tuple"
    if isinstance(node, (ast.Compare, ast.BoolOp)):
        return "bool"
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return "bool"
    return None


def _literal(value: Any) -> str:
    rendered = repr(value)
    return f"{type(value).__name__}:{rendered[:48]}"


def extract_static_features(source_code: str) -> StaticFunctionFeatures:
    tree = ast.parse(source_code)
    functions = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    if len(functions) != 1:
        raise ValueError("static feature extraction requires one top-level function")
    function = functions[0]
    operators: list[str] = []
    calls: list[str] = []
    literals: list[str] = []
    mutations: list[str] = []
    returns: list[str] = []
    return_unknown = False
    exceptions: list[str] = []
    exception_unknown = False
    branches = 0
    loops = 0

    for node in ast.walk(function):
        if isinstance(node, (ast.operator, ast.unaryop, ast.boolop, ast.cmpop)):
            operators.append(type(node).__name__)
        elif isinstance(node, ast.Call):
            name = _call_name(node.func)
            if name:
                calls.append(name)
                if name.rsplit(".", 1)[-1] in MUTATING_METHODS:
                    mutations.append(f"call:{name.rsplit('.', 1)[-1]}")
        elif isinstance(node, ast.Constant):
            literals.append(_literal(node.value))
        elif isinstance(node, ast.Return):
            inferred = _return_type(node.value)
            if inferred is None:
                return_unknown = True
            else:
                returns.append(inferred)
        elif isinstance(node, ast.Raise):
            if isinstance(node.exc, ast.Call):
                name = _call_name(node.exc.func)
            else:
                name = _call_name(node.exc) if node.exc is not None else None
            if name:
                exceptions.append(name)
            else:
                exception_unknown = True
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(target, (ast.Attribute, ast.Subscript)) for target in targets):
                mutations.append("assignment:object_or_item")
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            mutations.append(type(node).__name__.lower())
        elif isinstance(node, (ast.If, ast.IfExp, ast.Match)):
            branches += 1
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
            loops += 1

    args = function.args
    parameter_count = len(args.posonlyargs) + len(args.args) + len(args.kwonlyargs)
    return_types = None if return_unknown or not returns else tuple(sorted(set(returns)))
    exception_types = None if exception_unknown else tuple(sorted(set(exceptions)))
    return StaticFunctionFeatures(
        operators=tuple(sorted(operators)),
        calls=tuple(sorted(calls)),
        parameter_count=parameter_count,
        has_varargs=bool(args.vararg or args.kwarg),
        return_types=return_types,
        literals=tuple(sorted(literals)),
        mutations=tuple(sorted(mutations)),
        exceptions=exception_types,
        branch_count=branches,
        loop_count=loops,
    )


def _jaccard(left: tuple[str, ...], right: tuple[str, ...]) -> float:
    a, b = set(left), set(right)
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def _count_score(left: int, right: int) -> float:
    return 1.0 / (1.0 + abs(left - right))


def static_similarity(left: StaticFunctionFeatures, right: StaticFunctionFeatures) -> StaticSimilarity:
    operator = _jaccard(left.operators, right.operators)
    api = _jaccard(left.calls, right.calls)
    operator_api = (operator + api) / 2.0
    known: list[tuple[str, float]] = [
        ("parameter_signature", (_count_score(left.parameter_count, right.parameter_count) + float(left.has_varargs == right.has_varargs)) / 2),
        ("mutation", _jaccard(left.mutations, right.mutations)),
        ("literals", _jaccard(left.literals, right.literals)),
    ]
    unknown: list[str] = []
    if left.return_types is None or right.return_types is None:
        unknown.append("return_type")
    else:
        known.append(("return_type", _jaccard(left.return_types, right.return_types)))
    if left.exceptions is None or right.exceptions is None:
        unknown.append("exception_behavior")
    else:
        known.append(("exception_behavior", _jaccard(left.exceptions, right.exceptions)))
    io_side_effect = sum(score for _, score in known) / len(known)
    control = (_count_score(left.branch_count, right.branch_count) + _count_score(left.loop_count, right.loop_count)) / 2
    all_scores = [operator_api, io_side_effect, control]
    return StaticSimilarity(
        operator_api_score=operator_api,
        io_side_effect_score=io_side_effect,
        control_flow_score=control,
        full_static_score=sum(all_scores) / len(all_scores),
        known_components=tuple(name for name, _ in known),
        unknown_components=tuple(unknown),
    )
