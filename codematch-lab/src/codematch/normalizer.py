"""Raw and locally name-normalized, immutable AST representations."""

from __future__ import annotations

from dataclasses import dataclass

from tree_sitter import Node

from .parser import FunctionInfo


@dataclass(frozen=True)
class ASTNode:
    label: str
    children: tuple["ASTNode", ...] = ()


_SEMANTIC_LEAVES = {"identifier", "integer", "float", "string", "true", "false", "none"}


def _text(node: Node, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8")


def _binding_identifiers(function: FunctionInfo, source: bytes) -> dict[str, str]:
    ordered: list[str] = list(function.parameters)

    def collect_targets(node: Node) -> None:
        if node.type == "identifier":
            ordered.append(_text(node, source))
        else:
            for child in node.named_children:
                collect_targets(child)

    def visit(node: Node) -> None:
        if node != function.node and node.type == "function_definition":
            return  # nested function has its own lexical normalization
        if node.type in {"assignment", "augmented_assignment", "for_statement"}:
            target = node.child_by_field_name("left") or node.child_by_field_name("target")
            if target is not None:
                collect_targets(target)
        for child in node.named_children:
            visit(child)

    visit(function.node)
    unique = list(dict.fromkeys(ordered))
    return {name: f"VAR_{index}" for index, name in enumerate(unique)}


def build_ast(function: FunctionInfo, source: bytes, *, normalized: bool) -> ASTNode:
    """Build an ordered AST. Operators/punctuation and literal values are retained."""
    replacements = _binding_identifiers(function, source) if normalized else {}
    name_node = function.node.child_by_field_name("name")

    def convert(node: Node) -> ASTNode:
        label = node.type
        if node == name_node and normalized:
            label += ":FUNC"
        elif node.type == "identifier":
            value = _text(node, source)
            label += ":" + replacements.get(value, value)
        elif node.type in _SEMANTIC_LEAVES or not node.children:
            value = _text(node, source)
            if value:
                label += ":" + value
        return ASTNode(label, tuple(convert(child) for child in node.children))

    return convert(function.node)


def raw_ast(function: FunctionInfo, source: bytes) -> ASTNode:
    return build_ast(function, source, normalized=False)


def normalized_ast(function: FunctionInfo, source: bytes) -> ASTNode:
    return build_ast(function, source, normalized=True)
