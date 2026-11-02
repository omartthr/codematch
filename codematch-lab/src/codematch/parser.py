"""Python parsing and function discovery using the current Tree-sitter API."""

from __future__ import annotations

from dataclasses import dataclass

import tree_sitter_python
from tree_sitter import Language, Node, Parser, Tree


PYTHON_LANGUAGE = Language(tree_sitter_python.language())


class ParseError(ValueError):
    """Raised when Tree-sitter reports invalid or incomplete Python syntax."""


@dataclass(frozen=True)
class FunctionInfo:
    identifier: str
    name: str
    parameters: tuple[str, ...]
    source: str
    body: str
    node: Node
    node_types: tuple[str, ...]
    loops: int
    conditionals: int
    returns: int


@dataclass(frozen=True)
class ParsedModule:
    source: bytes
    tree: Tree
    functions: tuple[FunctionInfo, ...]


def _text(node: Node, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8")


def _walk(node: Node):
    yield node
    for child in node.children:
        yield from _walk(child)


def _parameter_names(parameters: Node, source: bytes) -> tuple[str, ...]:
    names: list[str] = []
    for node in _walk(parameters):
        if node.type == "identifier":
            # In typed parameters, the first identifier is the binding and later
            # identifiers may be annotation names. field_name_for_child handles
            # common typed/default forms; the fallback supports simple fixtures.
            parent = node.parent
            if parent and parent.type in {"typed_parameter", "typed_default_parameter"}:
                if parent.child_by_field_name("name") != node:
                    continue
            names.append(_text(node, source))
    return tuple(dict.fromkeys(names))


def _make_function(node: Node, source: bytes, identifier: str) -> FunctionInfo:
    name_node = node.child_by_field_name("name")
    params_node = node.child_by_field_name("parameters")
    body_node = node.child_by_field_name("body")
    assert name_node is not None and params_node is not None and body_node is not None
    descendants = tuple(_walk(node))
    return FunctionInfo(
        identifier=identifier,
        name=_text(name_node, source),
        parameters=_parameter_names(params_node, source),
        source=_text(node, source),
        body=_text(body_node, source),
        node=node,
        node_types=tuple(item.type for item in descendants),
        loops=sum(item.type in {"for_statement", "while_statement"} for item in descendants),
        conditionals=sum(item.type in {"if_statement", "conditional_expression", "match_statement"} for item in descendants),
        returns=sum(item.type == "return_statement" for item in descendants),
    )


def parse_python(code: str) -> ParsedModule:
    """Parse *code* and return every function, including nested functions.

    Identifiers use a dotted lexical path (``outer.inner``); repeated definitions
    at the same path gain a ``#2`` suffix.
    """
    source = code.encode("utf-8")
    tree = Parser(PYTHON_LANGUAGE).parse(source)
    if tree.root_node.has_error:
        errors = [n for n in _walk(tree.root_node) if n.type == "ERROR" or n.is_missing]
        locations = ", ".join(f"{n.start_point.row + 1}:{n.start_point.column + 1}" for n in errors[:5])
        raise ParseError(f"Python parse error at {locations or 'unknown location'}")

    functions: list[FunctionInfo] = []
    counts: dict[str, int] = {}

    def visit(node: Node, scope: tuple[str, ...]) -> None:
        next_scope = scope
        if node.type in {"function_definition", "class_definition"}:
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                name = _text(name_node, source)
                path = ".".join((*scope, name))
                if node.type == "function_definition":
                    counts[path] = counts.get(path, 0) + 1
                    identifier = path if counts[path] == 1 else f"{path}#{counts[path]}"
                    functions.append(_make_function(node, source, identifier))
                next_scope = (*scope, name)
        for child in node.children:
            visit(child, next_scope)

    visit(tree.root_node, ())
    return ParsedModule(source=source, tree=tree, functions=tuple(functions))


def parse_file(path: str) -> ParsedModule:
    with open(path, encoding="utf-8") as handle:
        return parse_python(handle.read())
