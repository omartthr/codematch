"""Tree-sitter based, syntax-checked source transformations for robustness tests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from tree_sitter import Node

from .parser import parse_python


@dataclass(frozen=True)
class SourceTransformation:
    variant: str
    source: str
    changed: bool
    original_name: str
    transformed_name: str
    parameter_mapping: dict[str, str]
    edit_count: int


def _walk(node: Node) -> Iterable[Node]:
    yield node
    for child in node.children:
        yield from _walk(child)


def _node_text(node: Node, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8")


def _apply_edits(source: bytes, edits: list[tuple[int, int, str]]) -> str:
    ordered = sorted(edits, key=lambda item: (item[0], item[1]), reverse=True)
    previous_start = len(source) + 1
    output = source
    for start, end, replacement in ordered:
        if start < 0 or end < start or end > len(source) or end > previous_start:
            raise ValueError("source transformation contains invalid or overlapping edits")
        output = output[:start] + replacement.encode("utf-8") + output[end:]
        previous_start = start
    return output.decode("utf-8")


def _identifier_is_attribute_or_keyword(node: Node) -> bool:
    parent = node.parent
    if parent is None:
        return False
    if parent.type == "attribute" and parent.child_by_field_name("attribute") == node:
        return True
    if parent.type == "keyword_argument" and parent.child_by_field_name("name") == node:
        return True
    return False


def _name_edits(function: Node, source: bytes, old_name: str, new_name: str) -> list[tuple[int, int, str]]:
    name_node = function.child_by_field_name("name")
    assert name_node is not None
    edits = [(name_node.start_byte, name_node.end_byte, new_name)]
    body = function.child_by_field_name("body")
    assert body is not None
    for node in _walk(body):
        if (
            node.type == "identifier"
            and _node_text(node, source) == old_name
            and not _identifier_is_attribute_or_keyword(node)
        ):
            edits.append((node.start_byte, node.end_byte, new_name))
    return edits


def _parameter_edits(
    function: Node, source: bytes, mapping: dict[str, str]
) -> list[tuple[int, int, str]]:
    edits: list[tuple[int, int, str]] = []
    for node in _walk(function):
        if node.type != "identifier" or _identifier_is_attribute_or_keyword(node):
            continue
        old = _node_text(node, source)
        if old in mapping:
            edits.append((node.start_byte, node.end_byte, mapping[old]))
    return edits


def _comment_docstring_edits(function: Node, source: bytes) -> list[tuple[int, int, str]]:
    edits: list[tuple[int, int, str]] = []
    for node in _walk(function):
        if node.type == "comment":
            edits.append((node.start_byte, node.end_byte, ""))
    body = function.child_by_field_name("body")
    if body is not None:
        for statement in body.named_children:
            if statement.type != "expression_statement" or not statement.named_children:
                continue
            expression = statement.named_children[0]
            if expression.type in {"string", "concatenated_string"}:
                # Replacing the statement with pass preserves block syntax. Removing a
                # docstring changes __doc__, so callers must not claim full observational
                # equivalence when introspection is in scope.
                edits.append((statement.start_byte, statement.end_byte, "pass"))
            break
    return edits


def transform_source(
    source_code: str,
    variant: str,
    *,
    misleading_name: str | None = None,
) -> SourceTransformation:
    """Transform one top-level function and re-parse the result.

    Supported variants are ``original``, ``function_name_normalized``,
    ``function_and_parameters_normalized``, ``misleading_function_name``, and
    ``comments_docstrings_removed``. Recursive self references are renamed with
    the definition so the name-only transformations keep normal call behavior.
    """
    module = parse_python(source_code)
    if len(module.functions) != 1:
        raise ValueError("robustness transformations require exactly one function")
    info = module.functions[0]
    function = info.node
    edits: list[tuple[int, int, str]] = []
    parameter_mapping: dict[str, str] = {}
    transformed_name = info.name

    if variant == "original":
        pass
    elif variant == "function_name_normalized":
        transformed_name = "FUNC"
        edits.extend(_name_edits(function, module.source, info.name, transformed_name))
    elif variant == "function_and_parameters_normalized":
        transformed_name = "FUNC"
        edits.extend(_name_edits(function, module.source, info.name, transformed_name))
        parameter_mapping = {name: f"ARG_{index}" for index, name in enumerate(info.parameters)}
        edits.extend(_parameter_edits(function, module.source, parameter_mapping))
    elif variant == "misleading_function_name":
        if not misleading_name or not misleading_name.isidentifier():
            raise ValueError("misleading_name must be a valid Python identifier")
        transformed_name = misleading_name
        edits.extend(_name_edits(function, module.source, info.name, transformed_name))
    elif variant == "comments_docstrings_removed":
        edits.extend(_comment_docstring_edits(function, module.source))
    else:
        raise ValueError(f"unsupported transformation variant: {variant!r}")

    transformed = _apply_edits(module.source, edits)
    checked = parse_python(transformed)
    if len(checked.functions) != 1:
        raise AssertionError("transformed source no longer contains exactly one function")
    if len(checked.functions[0].parameters) != len(info.parameters):
        raise AssertionError("transformation changed the function arity")
    compile(transformed, "<codematch-transformation>", "exec")
    return SourceTransformation(
        variant=variant,
        source=transformed,
        changed=transformed != source_code,
        original_name=info.name,
        transformed_name=transformed_name,
        parameter_mapping=parameter_mapping,
        edit_count=len(edits),
    )
