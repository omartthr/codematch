"""Multi-language Tree-sitter LanguageAdapter layer for Python, Java, and C++.

Implements the Phase 06 ``LanguageAdapter`` protocol with explicit capability
flags, function/method extraction, comment-stripped canonical hashing, and
locally identifier-normalized AST hashing across Python, Java, and C++.
Existing Python baseline modules (``parser.py``, ``normalizer.py``) remain
completely untouched.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Mapping, Protocol

from tree_sitter import Language, Node, Parser
import tree_sitter_cpp as tscpp
import tree_sitter_java as tsjava
import tree_sitter_python as tspython


SUPPORTED_LANGUAGES = frozenset({"python", "java", "cpp"})


@dataclass(frozen=True)
class LanguageCapabilities:
    language: str
    can_parse: bool
    can_extract_functions: bool
    can_normalize_ast: bool
    can_run_behavioral_worker: bool
    parser_package: str


@dataclass(frozen=True)
class ExtractedFunction:
    language: str
    name: str
    qualified_name: str
    source_code: str
    parameters: tuple[str, ...]
    start_line: int
    end_line: int
    ast_node_count: int
    content_sha256: str
    normalized_ast_sha256: str
    ast_label_multiset: Mapping[str, int]
    static_summary: Mapping[str, Any]


class LanguageAdapter(Protocol):
    @property
    def capabilities(self) -> LanguageCapabilities: ...

    def parse_tree(self, source: str) -> tuple[Node, bytes]: ...

    def extract_functions(self, source: str) -> tuple[ExtractedFunction, ...]: ...


_COMMENT_NODE_TYPES = frozenset({"comment", "line_comment", "block_comment"})
_LITERAL_NODE_TYPES = frozenset(
    {
        "integer",
        "float",
        "string",
        "true",
        "false",
        "none",
        "decimal_integer_literal",
        "hex_integer_literal",
        "floating_point_literal",
        "decimal_floating_point_literal",
        "string_literal",
        "character_literal",
        "char_literal",
        "number_literal",
        "null_literal",
        "null",
    }
)
_LOOP_NODES = frozenset(
    {
        "for_statement",
        "while_statement",
        "do_statement",
        "enhanced_for_statement",
        "for_range_loop",
    }
)
_BRANCH_NODES = frozenset(
    {
        "if_statement",
        "elif_clause",
        "conditional_expression",
        "ternary_expression",
        "switch_expression",
        "switch_statement",
    }
)
_CALL_NODES = frozenset({"call", "call_expression", "method_invocation"})
_RETURN_NODES = frozenset({"return_statement"})


def _text(node: Node, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _count_nodes(root: Node) -> int:
    total = 0
    stack = [root]
    while stack:
        cur = stack.pop()
        if cur.type in _COMMENT_NODE_TYPES:
            continue
        total += 1
        stack.extend(cur.children)
    return total


def _build_normalized_ast_digest_and_multiset(
    root: Node,
    source: bytes,
    *,
    function_name: str,
    parameters: tuple[str, ...],
    identifier_types: frozenset[str],
) -> tuple[str, dict[str, int], dict[str, Any]]:
    """Serialize comment-free locally normalized AST and extract static summary."""
    replacements: dict[str, str] = {}
    for idx, param in enumerate(parameters):
        if param and param not in replacements:
            replacements[param] = f"VAR_{idx}"

    # Collect local variable declaration names deterministically in traversal order
    next_var = len(replacements)
    local_decl_types = {
        "assignment",
        "augmented_assignment",
        "variable_declarator",
        "init_declarator",
        "for_statement",
        "enhanced_for_statement",
        "for_range_loop",
    }

    def collect_locals(node: Node) -> None:
        nonlocal next_var
        if node.type in _COMMENT_NODE_TYPES:
            return
        if node.type in local_decl_types:
            target = (
                node.child_by_field_name("name")
                or node.child_by_field_name("declarator")
                or node.child_by_field_name("left")
                or node.child_by_field_name("target")
            )
            if target is not None:
                stack = [target]
                while stack:
                    t = stack.pop()
                    if t.type in identifier_types:
                        ident = _text(t, source)
                        if ident and ident != function_name and ident not in replacements:
                            replacements[ident] = f"VAR_{next_var}"
                            next_var += 1
                    elif t.type in {"pattern_list", "tuple_pattern", "list_pattern", "pointer_declarator", "reference_declarator"}:
                        stack.extend(reversed(t.named_children))
        for child in node.named_children:
            collect_locals(child)

    collect_locals(root)

    multiset: dict[str, int] = {}
    loops = 0
    branches = 0
    returns = 0
    calls = 0
    has_recursion = False
    tokens: list[str] = []

    def visit(node: Node) -> None:
        nonlocal loops, branches, returns, calls, has_recursion
        if node.type in _COMMENT_NODE_TYPES:
            return
        if node.type in _LOOP_NODES:
            loops += 1
        elif node.type in _BRANCH_NODES:
            branches += 1
        elif node.type in _RETURN_NODES:
            returns += 1
        elif node.type in _CALL_NODES:
            calls += 1
            callee = node.child_by_field_name("function") or node.child_by_field_name("name")
            if callee is not None and _text(callee, source) == function_name:
                has_recursion = True

        label = node.type
        if node.type in identifier_types:
            val = _text(node, source)
            if val == function_name:
                label += ":FUNC"
            else:
                label += ":" + replacements.get(val, val)
        elif node.type in _LITERAL_NODE_TYPES or not node.children:
            val = _text(node, source).strip()
            if val:
                label += ":" + val

        multiset[label] = multiset.get(label, 0) + 1
        tokens.append(label)
        if node.children:
            tokens.append("(")
            for child in node.children:
                visit(child)
            tokens.append(")")

    visit(root)
    serialized = "".join(tokens)
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    summary = {
        "line_count": root.end_point.row - root.start_point.row + 1,
        "ast_node_count": sum(multiset.values()),
        "loop_count": loops,
        "branch_count": branches,
        "return_count": returns,
        "call_count": calls,
        "has_recursion": has_recursion,
        "parameter_count": len(parameters),
    }
    return digest, multiset, summary


class _BaseTreeSitterAdapter:
    def __init__(self, caps: LanguageCapabilities, language_obj: Language) -> None:
        self._caps = caps
        self._parser = Parser(language_obj)

    @property
    def capabilities(self) -> LanguageCapabilities:
        return self._caps

    def parse_tree(self, source: str) -> tuple[Node, bytes]:
        raw = source.encode("utf-8")
        tree = self._parser.parse(raw)
        return tree.root_node, raw


class PythonLanguageAdapter(_BaseTreeSitterAdapter):
    def __init__(self) -> None:
        super().__init__(
            LanguageCapabilities(
                language="python",
                can_parse=True,
                can_extract_functions=True,
                can_normalize_ast=True,
                can_run_behavioral_worker=True,
                parser_package="tree-sitter-python",
            ),
            Language(tspython.language()),
        )

    def _extract_params(self, fn_node: Node, source: bytes) -> tuple[str, ...]:
        params_node = fn_node.child_by_field_name("parameters")
        if params_node is None:
            return ()
        names: list[str] = []
        for child in params_node.named_children:
            if child.type == "identifier":
                names.append(_text(child, source))
            elif child.type in {"default_parameter", "typed_parameter", "typed_default_parameter"}:
                name_child = child.child_by_field_name("name")
                if name_child is None:
                    name_child = next((c for c in child.named_children if c.type == "identifier"), None)
                if name_child is not None:
                    names.append(_text(name_child, source))
            elif child.type in {"list_splat_pattern", "dictionary_splat_pattern"}:
                ident = next((c for c in child.named_children if c.type == "identifier"), None)
                if ident is not None:
                    names.append(_text(ident, source))
        return tuple(names)

    def extract_functions(self, source: str) -> tuple[ExtractedFunction, ...]:
        root, raw = self.parse_tree(source)
        if root.has_error:
            return ()
        out: list[ExtractedFunction] = []
        seen_names: dict[str, int] = {}

        def walk(node: Node, class_prefix: str = "") -> None:
            if node.type == "class_definition":
                cls_name_node = node.child_by_field_name("name")
                cls_name = _text(cls_name_node, raw) if cls_name_node else ""
                prefix = f"{class_prefix}.{cls_name}" if class_prefix and cls_name else (cls_name or class_prefix)
                body = node.child_by_field_name("body")
                if body is not None:
                    for child in body.named_children:
                        walk(child, prefix)
                return
            if node.type == "decorated_definition":
                for child in node.named_children:
                    if child.type in {"function_definition", "class_definition"}:
                        walk(child, class_prefix)
                return
            if node.type == "function_definition":
                name_node = node.child_by_field_name("name")
                if name_node is None:
                    return
                fn_name = _text(name_node, raw)
                qname = f"{class_prefix}.{fn_name}" if class_prefix else fn_name
                count = seen_names.get(qname, 0) + 1
                seen_names[qname] = count
                if count > 1:
                    qname = f"{qname}#{count}"
                snippet = _text(node, raw)
                params = self._extract_params(node, raw)
                norm_sha, multiset, summary = _build_normalized_ast_digest_and_multiset(
                    node,
                    raw,
                    function_name=fn_name,
                    parameters=params,
                    identifier_types=frozenset({"identifier"}),
                )
                out.append(
                    ExtractedFunction(
                        language="python",
                        name=fn_name,
                        qualified_name=qname,
                        source_code=snippet,
                        parameters=params,
                        start_line=node.start_point.row + 1,
                        end_line=node.end_point.row + 1,
                        ast_node_count=summary["ast_node_count"],
                        content_sha256=hashlib.sha256(snippet.encode("utf-8")).hexdigest(),
                        normalized_ast_sha256=norm_sha,
                        ast_label_multiset=multiset,
                        static_summary=summary,
                    )
                )
                return
            for child in node.named_children:
                walk(child, class_prefix)

        walk(root)
        return tuple(out)


class JavaLanguageAdapter(_BaseTreeSitterAdapter):
    def __init__(self) -> None:
        super().__init__(
            LanguageCapabilities(
                language="java",
                can_parse=True,
                can_extract_functions=True,
                can_normalize_ast=True,
                can_run_behavioral_worker=False,
                parser_package="tree-sitter-java",
            ),
            Language(tsjava.language()),
        )

    def _extract_params(self, method_node: Node, source: bytes) -> tuple[str, ...]:
        params_node = method_node.child_by_field_name("parameters")
        if params_node is None:
            return ()
        names: list[str] = []
        for child in params_node.named_children:
            if child.type in {"formal_parameter", "spread_parameter"}:
                name_node = child.child_by_field_name("name")
                if name_node is None:
                    idents = [c for c in child.named_children if c.type == "identifier"]
                    name_node = idents[-1] if idents else None
                if name_node is not None:
                    names.append(_text(name_node, source))
        return tuple(names)

    def extract_functions(self, source: str) -> tuple[ExtractedFunction, ...]:
        root, raw = self.parse_tree(source)
        if root.has_error:
            return ()
        out: list[ExtractedFunction] = []
        seen_names: dict[str, int] = {}

        def walk(node: Node, class_prefix: str = "") -> None:
            if node.type in {"class_declaration", "interface_declaration", "enum_declaration"}:
                name_node = node.child_by_field_name("name")
                cls_name = _text(name_node, raw) if name_node else ""
                prefix = f"{class_prefix}.{cls_name}" if class_prefix and cls_name else (cls_name or class_prefix)
                body = node.child_by_field_name("body")
                if body is not None:
                    for child in body.named_children:
                        walk(child, prefix)
                return
            if node.type == "method_declaration":
                name_node = node.child_by_field_name("name")
                body_node = node.child_by_field_name("body")
                if name_node is None or body_node is None:
                    return
                fn_name = _text(name_node, raw)
                qname = f"{class_prefix}.{fn_name}" if class_prefix else fn_name
                count = seen_names.get(qname, 0) + 1
                seen_names[qname] = count
                if count > 1:
                    qname = f"{qname}#{count}"
                snippet = _text(node, raw)
                params = self._extract_params(node, raw)
                norm_sha, multiset, summary = _build_normalized_ast_digest_and_multiset(
                    node,
                    raw,
                    function_name=fn_name,
                    parameters=params,
                    identifier_types=frozenset({"identifier"}),
                )
                out.append(
                    ExtractedFunction(
                        language="java",
                        name=fn_name,
                        qualified_name=qname,
                        source_code=snippet,
                        parameters=params,
                        start_line=node.start_point.row + 1,
                        end_line=node.end_point.row + 1,
                        ast_node_count=summary["ast_node_count"],
                        content_sha256=hashlib.sha256(snippet.encode("utf-8")).hexdigest(),
                        normalized_ast_sha256=norm_sha,
                        ast_label_multiset=multiset,
                        static_summary=summary,
                    )
                )
                return
            for child in node.named_children:
                walk(child, class_prefix)

        walk(root)
        return tuple(out)


class CppLanguageAdapter(_BaseTreeSitterAdapter):
    def __init__(self) -> None:
        super().__init__(
            LanguageCapabilities(
                language="cpp",
                can_parse=True,
                can_extract_functions=True,
                can_normalize_ast=True,
                can_run_behavioral_worker=False,
                parser_package="tree-sitter-cpp",
            ),
            Language(tscpp.language()),
        )

    def _find_func_declarator(self, node: Node) -> Node | None:
        stack = [node]
        while stack:
            cur = stack.pop()
            if cur.type == "function_declarator":
                return cur
            stack.extend(reversed(cur.named_children))
        return None

    def _extract_name(self, func_decl: Node, source: bytes) -> str | None:
        decl = func_decl.child_by_field_name("declarator")
        if decl is None:
            return None
        if decl.type in {"identifier", "field_identifier"}:
            return _text(decl, source)
        if decl.type == "qualified_identifier":
            name_node = decl.child_by_field_name("name")
            if name_node is not None:
                return _text(name_node, source)
        # Fallback: deepest identifier inside declarator
        idents: list[str] = []
        stack = [decl]
        while stack:
            cur = stack.pop()
            if cur.type in {"identifier", "field_identifier"}:
                idents.append(_text(cur, source))
            else:
                stack.extend(reversed(cur.named_children))
        return idents[-1] if idents else None

    def _extract_params(self, func_decl: Node, source: bytes) -> tuple[str, ...]:
        params_node = func_decl.child_by_field_name("parameters")
        if params_node is None:
            return ()
        names: list[str] = []
        for child in params_node.named_children:
            if child.type in {"parameter_declaration", "optional_parameter_declaration"}:
                decl = child.child_by_field_name("declarator")
                if decl is not None:
                    stack = [decl]
                    found = None
                    while stack:
                        cur = stack.pop()
                        if cur.type == "identifier":
                            found = _text(cur, source)
                            break
                        stack.extend(reversed(cur.named_children))
                    if found:
                        names.append(found)
        return tuple(names)

    def extract_functions(self, source: str) -> tuple[ExtractedFunction, ...]:
        root, raw = self.parse_tree(source)
        if root.has_error:
            return ()
        out: list[ExtractedFunction] = []
        seen_names: dict[str, int] = {}

        def walk(node: Node, scope_prefix: str = "") -> None:
            if node.type in {"namespace_definition", "class_specifier", "struct_specifier"}:
                name_node = node.child_by_field_name("name")
                sc_name = _text(name_node, raw) if name_node else ""
                prefix = f"{scope_prefix}::{sc_name}" if scope_prefix and sc_name else (sc_name or scope_prefix)
                body = node.child_by_field_name("body")
                if body is not None:
                    for child in body.named_children:
                        walk(child, prefix)
                return
            if node.type == "template_declaration":
                for child in node.named_children:
                    if child.type == "function_definition":
                        # Include the template<...> header in the extracted snippet
                        self._record_cpp_function(node, child, raw, scope_prefix, seen_names, out)
                        return
                    if child.type in {"class_specifier", "struct_specifier"}:
                        walk(child, scope_prefix)
                return
            if node.type == "function_definition":
                self._record_cpp_function(node, node, raw, scope_prefix, seen_names, out)
                return
            for child in node.named_children:
                walk(child, scope_prefix)

        walk(root)
        return tuple(out)

    def _record_cpp_function(
        self,
        outer_node: Node,
        fn_node: Node,
        raw: bytes,
        scope_prefix: str,
        seen_names: dict[str, int],
        out: list[ExtractedFunction],
    ) -> None:
        declarator = fn_node.child_by_field_name("declarator")
        if declarator is None:
            return
        func_decl = self._find_func_declarator(declarator)
        if func_decl is None:
            return
        fn_name = self._extract_name(func_decl, raw)
        if not fn_name or fn_name.startswith("~"):
            return
        qname = f"{scope_prefix}::{fn_name}" if scope_prefix else fn_name
        count = seen_names.get(qname, 0) + 1
        seen_names[qname] = count
        if count > 1:
            qname = f"{qname}#{count}"
        snippet = _text(outer_node, raw)
        params = self._extract_params(func_decl, raw)
        norm_sha, multiset, summary = _build_normalized_ast_digest_and_multiset(
            outer_node,
            raw,
            function_name=fn_name,
            parameters=params,
            identifier_types=frozenset({"identifier", "field_identifier"}),
        )
        out.append(
            ExtractedFunction(
                language="cpp",
                name=fn_name,
                qualified_name=qname,
                source_code=snippet,
                parameters=params,
                start_line=outer_node.start_point.row + 1,
                end_line=outer_node.end_point.row + 1,
                ast_node_count=summary["ast_node_count"],
                content_sha256=hashlib.sha256(snippet.encode("utf-8")).hexdigest(),
                normalized_ast_sha256=norm_sha,
                ast_label_multiset=multiset,
                static_summary=summary,
            )
        )


_ADAPTERS: dict[str, LanguageAdapter] = {}


def get_language_adapter(language: str) -> LanguageAdapter:
    key = language.lower().strip()
    if key not in SUPPORTED_LANGUAGES:
        raise ValueError(f"unsupported language {language!r}; supported: {sorted(SUPPORTED_LANGUAGES)}")
    if key not in _ADAPTERS:
        if key == "python":
            _ADAPTERS[key] = PythonLanguageAdapter()
        elif key == "java":
            _ADAPTERS[key] = JavaLanguageAdapter()
        elif key == "cpp":
            _ADAPTERS[key] = CppLanguageAdapter()
    return _ADAPTERS[key]


def extract_functions_from_source(source: str, language: str) -> tuple[ExtractedFunction, ...]:
    return get_language_adapter(language).extract_functions(source)
