"""Controlled synthetic Dataset v2 catalog — Advanced Domains 11 to 20.

Contains 46 algorithmically diverse families spanning parsing/validation,
graph algorithms, combinatorics, date/time, data cleaning, text normalization,
statistics, tree traversal, encoding/decoding, and utility algorithms.
Includes 10 strictly finite-domain families supporting exact exhaustive
formal verification in the real behavioral worker.
"""

from __future__ import annotations

from typing import Any, Mapping

from .dataset_v2_schema import (
    ContractSpec,
    FamilyV2Spec,
    HardNegativeSpec,
    ImplementationSpec,
)
from .parser import parse_python


_PROV = {
    "origin_module": "codematch.dataset_v2_catalog_advanced",
    "origin_artifact": "datasets/experiment_06b/expanded_v2/functions.py",
    "origin_revision": "expanded_v2",
    "authoring_policy": "controlled_synthetic_algorithmic_diversity",
}


def _case(*args: Any, expected: Any = None, exception: str | None = None) -> Mapping[str, Any]:
    row: dict[str, Any] = {"args": list(args)}
    if exception is None:
        row["expected"] = expected
    else:
        row["exception"] = exception
    return row


def _impl(strategy: str, source: str) -> ImplementationSpec:
    fn = parse_python(source).functions[0]
    return ImplementationSpec(
        name=fn.name,
        source=source,
        algorithm_strategy=strategy,
        source_type="controlled_synthetic",
        license_spdx="LicenseRef-CodeMatch-Controlled-Synthetic",
        repository_provenance=dict(_PROV),
    )


def _hard(
    semantic_task: str,
    strategy: str,
    mismatch_type: str,
    counterexample: Mapping[str, Any],
    explanation: str,
    source: str,
    *,
    mutation_contract: str | None = None,
) -> HardNegativeSpec:
    fn = parse_python(source).functions[0]
    return HardNegativeSpec(
        name=fn.name,
        source=source,
        semantic_task=semantic_task,
        algorithm_strategy=strategy,
        mismatch_type=mismatch_type,
        counterexample=dict(counterexample),
        explanation=explanation,
        output_contract=explanation,
        exception_contract="Differs from family contract on shared-domain counterexample.",
        mutation_contract=mutation_contract or "Input arguments must not be mutated.",
        source_type="controlled_synthetic",
        license_spdx="LicenseRef-CodeMatch-Controlled-Synthetic",
        repository_provenance=dict(_PROV),
    )


_HEX_CHARS = tuple((ch,) for ch in "0123456789abcdefABCDEF")
_DIGIT_CHARS = tuple((ch,) for ch in "0123456789")
_ROMAN_CHARS = tuple((ch,) for ch in "IVXLCDM")
_MONTH_LEAP_PAIRS = tuple((m, leap) for m in range(1, 13) for leap in (False, True))
_MONTHS = tuple((m,) for m in range(1, 13))
_WEEKDAYS = tuple((d,) for d in range(7))
_NIBBLES = tuple((n,) for n in range(16))
_SCORES_0_100 = tuple((s,) for s in range(101))
_DIGITS_0_9 = tuple((d,) for d in range(10))
_CATALAN_0_10 = tuple((n,) for n in range(11))


ADVANCED_FAMILIES: tuple[FamilyV2Spec, ...] = (
    # =========================================================================
    # 11. PARSING AND VALIDATION (4 new families; 3 finite-domain)
    # =========================================================================
    FamilyV2Spec(
        family_id="parsing.hex_digit_value",
        domain="parsing_and_validation",
        semantic_task="parsing.hex_digit_value",
        contract=ContractSpec(
            domain_kind="finite_hex_char",
            input_contract="ch is a single ASCII hexadecimal character in '0'-'9', 'a'-'f', or 'A'-'F'.",
            output_contract="Return integer value 0..15 for ch.",
            assumptions="Finite 22-character domain.",
            exception_contract="Raise ValueError outside declared domain.",
            is_finite_domain=True,
            finite_domain_inputs=_HEX_CHARS,
        ),
        implementations=(
            _impl("builtin_base_int", "def hex_digit_builtin(ch):\n    if len(ch) != 1 or ch not in '0123456789abcdefABCDEF':\n        raise ValueError('invalid hex digit')\n    return int(ch, 16)\n"),
            _impl("ascii_ord_arithmetic", "def hex_digit_ord(ch):\n    if len(ch) != 1:\n        raise ValueError('invalid hex digit')\n    code = ord(ch)\n    if 48 <= code <= 57:\n        return code - 48\n    if 97 <= code <= 102:\n        return code - 87\n    if 65 <= code <= 70:\n        return code - 55\n    raise ValueError('invalid hex digit')\n"),
            _impl("string_index_lookup", "def hex_digit_index(ch):\n    if len(ch) != 1:\n        raise ValueError('invalid hex digit')\n    pos = '0123456789abcdef'.find(ch.lower())\n    if pos < 0:\n        raise ValueError('invalid hex digit')\n    return pos\n"),
            _impl("hash_table_lookup", "def hex_digit_table(ch):\n    table = {'0': 0, '1': 1, '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9, 'a': 10, 'b': 11, 'c': 12, 'd': 13, 'e': 14, 'f': 15}\n    key = ch.lower()\n    if len(ch) != 1 or key not in table:\n        raise ValueError('invalid hex digit')\n    return table[key]\n"),
        ),
        hard_negatives=(
            _hard("parsing.hex_digit_lowercase_only", "string_index_lookup", "case_sensitivity", _case("A", expected=10), "Rejects uppercase hexadecimal digits.", "def hex_digit_lower_only(ch):\n    pos = '0123456789abcdef'.find(ch)\n    if len(ch) != 1 or pos < 0:\n        raise ValueError('invalid hex digit')\n    return pos\n"),
            _hard("parsing.hex_digit_off_by_one", "ascii_ord_arithmetic", "off_by_one", _case("a", expected=10), "Maps 'a'..'f' to 11..16 instead of 10..15.", "def hex_digit_letter_offset_bug(ch):\n    if len(ch) != 1:\n        raise ValueError('invalid hex digit')\n    code = ord(ch.lower())\n    if 48 <= code <= 57:\n        return code - 48\n    if 97 <= code <= 102:\n        return code - 86\n    raise ValueError('invalid hex digit')\n"),
        ),
        cases=(_case("0", expected=0), _case("9", expected=9), _case("a", expected=10), _case("F", expected=15)),
    ),
    FamilyV2Spec(
        family_id="parsing.ascii_digit_to_int",
        domain="parsing_and_validation",
        semantic_task="parsing.ascii_digit_to_int",
        contract=ContractSpec(
            domain_kind="finite_ascii_digit_char",
            input_contract="ch is a single ASCII decimal digit character in '0'..'9'.",
            output_contract="Return integer value 0..9.",
            assumptions="Finite 10-character domain.",
            exception_contract="Raise ValueError outside '0'..'9'.",
            is_finite_domain=True,
            finite_domain_inputs=_DIGIT_CHARS,
        ),
        implementations=(
            _impl("ascii_ord_arithmetic", "def ascii_digit_ord(ch):\n    if len(ch) != 1 or not ('0' <= ch <= '9'):\n        raise ValueError('not an ascii digit')\n    return ord(ch) - ord('0')\n"),
            _impl("string_index_lookup", "def ascii_digit_find(ch):\n    if len(ch) != 1:\n        raise ValueError('not an ascii digit')\n    idx = '0123456789'.find(ch)\n    if idx < 0:\n        raise ValueError('not an ascii digit')\n    return idx\n"),
            _impl("builtin_int_checked", "def ascii_digit_builtin(ch):\n    if len(ch) != 1 or ch not in '0123456789':\n        raise ValueError('not an ascii digit')\n    return int(ch)\n"),
        ),
        hard_negatives=(
            _hard("parsing.ascii_digit_codepoint", "builtin_ord", "return_meaning", _case("0", expected=0), "Returns raw ASCII code point instead of numeric digit value.", "def ascii_digit_raw_ord(ch):\n    if len(ch) != 1 or not ('0' <= ch <= '9'):\n        raise ValueError('not an ascii digit')\n    return ord(ch)\n"),
            _hard("parsing.ascii_digit_complement", "ascii_ord_arithmetic", "formula_difference", _case("2", expected=2), "Returns 9 - digit instead of digit.", "def ascii_digit_nine_complement(ch):\n    if len(ch) != 1 or not ('0' <= ch <= '9'):\n        raise ValueError('not an ascii digit')\n    return 9 - (ord(ch) - ord('0'))\n"),
        ),
        cases=(_case("0", expected=0), _case("5", expected=5), _case("9", expected=9)),
    ),
    FamilyV2Spec(
        family_id="parsing.roman_symbol_value",
        domain="parsing_and_validation",
        semantic_task="parsing.roman_symbol_value",
        contract=ContractSpec(
            domain_kind="finite_roman_symbol",
            input_contract="sym is one uppercase Roman numeral symbol in {'I','V','X','L','C','D','M'}.",
            output_contract="Return integer value (1, 5, 10, 50, 100, 500, or 1000).",
            assumptions="Finite 7-symbol domain.",
            exception_contract="Raise ValueError for unsupported symbol.",
            is_finite_domain=True,
            finite_domain_inputs=_ROMAN_CHARS,
        ),
        implementations=(
            _impl("hash_table_lookup", "def roman_symbol_dict(sym):\n    values = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}\n    if sym not in values:\n        raise ValueError('invalid roman symbol')\n    return values[sym]\n"),
            _impl("explicit_branch_chain", "def roman_symbol_branch(sym):\n    if sym == 'I':\n        return 1\n    if sym == 'V':\n        return 5\n    if sym == 'X':\n        return 10\n    if sym == 'L':\n        return 50\n    if sym == 'C':\n        return 100\n    if sym == 'D':\n        return 500\n    if sym == 'M':\n        return 1000\n    raise ValueError('invalid roman symbol')\n"),
            _impl("parallel_tuple_index", "def roman_symbol_tuples(sym):\n    syms = ('I', 'V', 'X', 'L', 'C', 'D', 'M')\n    vals = (1, 5, 10, 50, 100, 500, 1000)\n    for s, v in zip(syms, vals):\n        if s == sym:\n            return v\n    raise ValueError('invalid roman symbol')\n"),
        ),
        hard_negatives=(
            _hard("parsing.roman_symbol_wrong_d", "hash_table_lookup", "constant_error", _case("D", expected=500), "Maps 'D' to 100 instead of 500.", "def roman_symbol_wrong_d(sym):\n    values = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 100, 'M': 1000}\n    if sym not in values:\n        raise ValueError('invalid roman symbol')\n    return values[sym]\n"),
            _hard("parsing.roman_symbol_index", "string_index_lookup", "return_meaning", _case("V", expected=5), "Returns 1-based ordinal rank instead of Roman numeral value.", "def roman_symbol_ordinal(sym):\n    pos = 'IVXLCDM'.find(sym)\n    if len(sym) != 1 or pos < 0:\n        raise ValueError('invalid roman symbol')\n    return pos + 1\n"),
        ),
        cases=(_case("I", expected=1), _case("L", expected=50), _case("D", expected=500), _case("M", expected=1000)),
    ),
    FamilyV2Spec(
        family_id="validation.is_valid_ipv4_simple",
        domain="parsing_and_validation",
        semantic_task="validation.is_valid_ipv4_simple",
        contract=ContractSpec(
            domain_kind="string",
            input_contract="text is a Python string.",
            output_contract="Return True iff text consists of 4 dot-separated base-10 octets in 0..255 with no leading zeros (except '0') and ASCII digits only.",
            assumptions="Strict canonical IPv4 dotted-quad check.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("split_and_guard_loop", "def is_valid_ipv4_loop(text):\n    parts = text.split('.')\n    if len(parts) != 4:\n        return False\n    for part in parts:\n        if not part or not all('0' <= ch <= '9' for ch in part):\n            return False\n        if len(part) > 1 and part[0] == '0':\n            return False\n        if int(part) > 255:\n            return False\n    return True\n"),
            _impl("roundtrip_str_int", "def is_valid_ipv4_roundtrip(text):\n    parts = text.split('.')\n    if len(parts) != 4:\n        return False\n    for part in parts:\n        if not part or not all('0' <= ch <= '9' for ch in part):\n            return False\n        num = int(part)\n        if num < 0 or num > 255 or str(num) != part:\n            return False\n    return True\n"),
            _impl("all_generator_predicates", "def is_valid_ipv4_all(text):\n    parts = text.split('.')\n    return len(parts) == 4 and all(\n        bool(p) and all('0' <= c <= '9' for c in p) and (len(p) == 1 or p[0] != '0') and 0 <= int(p) <= 255\n        for p in parts\n    )\n"),
        ),
        hard_negatives=(
            _hard("validation.ipv4_allow_leading_zeros", "split_and_guard_loop", "boundary_condition", _case("192.168.01.1", expected=False), "Permits leading zeros in octets.", "def is_valid_ipv4_leading_zero(text):\n    parts = text.split('.')\n    if len(parts) != 4:\n        return False\n    for part in parts:\n        if not part or not all('0' <= ch <= '9' for ch in part):\n            return False\n        if int(part) > 255:\n            return False\n    return True\n"),
            _hard("validation.ipv4_wrong_upper_bound", "split_and_guard_loop", "boundary_condition", _case("255.0.0.1", expected=True), "Rejects octet 255 by using < 255.", "def is_valid_ipv4_lt_255(text):\n    parts = text.split('.')\n    if len(parts) != 4:\n        return False\n    for part in parts:\n        if not part or not all('0' <= ch <= '9' for ch in part):\n            return False\n        if len(part) > 1 and part[0] == '0':\n            return False\n        if int(part) >= 255:\n            return False\n    return True\n"),
        ),
        cases=(_case("192.168.0.1", expected=True), _case("255.255.255.255", expected=True), _case("192.168.01.1", expected=False), _case("256.0.0.1", expected=False)),
    ),

    # =========================================================================
    # 12. BASIC GRAPH ALGORITHMS (5 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="graph.is_reachable_directed",
        domain="basic_graph_algorithms",
        semantic_task="graph.is_reachable_directed",
        contract=ContractSpec(
            domain_kind="graph_adj_and_two_nodes",
            input_contract="graph is a dict mapping string nodes to lists of neighbor strings; start and target are string nodes.",
            output_contract="Return True iff target is reachable from start along directed edges (start == target is True).",
            assumptions="Cycles may exist; input dict is not mutated.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("bfs_queue", "def is_reachable_bfs(graph, start, target):\n    if start == target:\n        return True\n    visited = {start}\n    queue = [start]\n    head = 0\n    while head < len(queue):\n        node = queue[head]\n        head += 1\n        for nxt in graph.get(node, []):\n            if nxt == target:\n                return True\n            if nxt not in visited:\n                visited.add(nxt)\n                queue.append(nxt)\n    return False\n"),
            _impl("dfs_stack", "def is_reachable_dfs_stack(graph, start, target):\n    visited = set()\n    stack = [start]\n    while stack:\n        node = stack.pop()\n        if node == target:\n            return True\n        if node in visited:\n            continue\n        visited.add(node)\n        for nxt in graph.get(node, []):\n            if nxt not in visited:\n                stack.append(nxt)\n    return False\n"),
            _impl("dfs_recursive", "def is_reachable_dfs_rec(graph, start, target):\n    visited = set()\n    def visit(node):\n        if node == target:\n            return True\n        visited.add(node)\n        for nxt in graph.get(node, []):\n            if nxt not in visited and visit(nxt):\n                return True\n        return False\n    return visit(start)\n"),
            _impl("frontier_set_expansion", "def is_reachable_frontier(graph, start, target):\n    seen = {start}\n    frontier = {start}\n    while frontier:\n        if target in frontier:\n            return True\n        nxt_frontier = set()\n        for node in frontier:\n            for nb in graph.get(node, []):\n                if nb not in seen:\n                    seen.add(nb)\n                    nxt_frontier.add(nb)\n        frontier = nxt_frontier\n    return False\n"),
        ),
        hard_negatives=(
            _hard("graph.is_direct_neighbor", "membership_operator", "hop_depth_limit", _case({"a": ["b"], "b": ["c"], "c": []}, "a", "c", expected=True), "Checks only 1-hop direct adjacency instead of multi-hop reachability.", "def is_direct_edge(graph, start, target):\n    return start == target or target in graph.get(start, [])\n"),
            _hard("graph.is_reachable_undirected", "bfs_queue", "direction_loss", _case({"a": [], "b": ["a"]}, "a", "b", expected=False), "Treats directed edges as undirected.", "def is_reachable_undirected(graph, start, target):\n    undir = {}\n    for u, nbs in graph.items():\n        undir.setdefault(u, set())\n        for v in nbs:\n            undir[u].add(v)\n            undir.setdefault(v, set()).add(u)\n    seen = {start}\n    stack = [start]\n    while stack:\n        node = stack.pop()\n        if node == target:\n            return True\n        for nb in undir.get(node, ()):\n            if nb not in seen:\n                seen.add(nb)\n                stack.append(nb)\n    return False\n"),
        ),
        cases=(_case({"a": ["b"], "b": ["c"], "c": ["a"]}, "a", "c", expected=True), _case({"a": [], "b": ["a"]}, "a", "b", expected=False), _case({"a": []}, "a", "a", expected=True)),
    ),
    FamilyV2Spec(
        family_id="graph.out_degree_map",
        domain="basic_graph_algorithms",
        semantic_task="graph.out_degree_map",
        contract=ContractSpec(
            domain_kind="graph_adj",
            input_contract="graph is a dict mapping string nodes to finite lists of outgoing neighbor strings.",
            output_contract="Return dict mapping each key node in graph to len(graph[node]).",
            assumptions="Counts parallel edges according to adjacency list length.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("dict_comprehension", "def out_degree_comp(graph):\n    return {node: len(nbs) for node, nbs in graph.items()}\n"),
            _impl("explicit_for_loop", "def out_degree_for(graph):\n    deg = {}\n    for node in graph:\n        count = 0\n        for _ in graph[node]:\n            count += 1\n        deg[node] = count\n    return deg\n"),
            _impl("zip_map_len", "def out_degree_zip(graph):\n    keys = list(graph.keys())\n    counts = list(map(len, graph.values()))\n    return dict(zip(keys, counts))\n"),
        ),
        hard_negatives=(
            _hard("graph.unique_out_degree_map", "dict_comprehension", "duplicate_handling", _case({"a": ["b", "b"], "b": []}, expected={"a": 2, "b": 0}), "Deduplicates parallel outgoing edges.", "def out_degree_unique_neighbors(graph):\n    return {node: len(set(nbs)) for node, nbs in graph.items()}\n"),
            _hard("graph.total_edge_count", "generator_expression", "return_type", _case({"a": ["b"], "b": []}, expected={"a": 1, "b": 0}), "Returns total scalar edge count instead of per-node dict.", "def graph_total_edges(graph):\n    return sum(len(nbs) for nbs in graph.values())\n"),
        ),
        cases=(_case({"a": ["b", "c"], "b": ["c"], "c": []}, expected={"a": 2, "b": 1, "c": 0}), _case({"a": ["b", "b"], "b": []}, expected={"a": 2, "b": 0}), _case({}, expected={})),
    ),
    FamilyV2Spec(
        family_id="graph.in_degree_map",
        domain="basic_graph_algorithms",
        semantic_task="graph.in_degree_map",
        contract=ContractSpec(
            domain_kind="graph_adj",
            input_contract="graph is a dict mapping every vertex string to its list of outgoing neighbor strings (all targets are keys).",
            output_contract="Return dict mapping each vertex to its incoming edge count.",
            assumptions="All edge targets exist as keys in graph.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("init_zero_and_accumulate", "def in_degree_accumulate(graph):\n    deg = {node: 0 for node in graph}\n    for nbs in graph.values():\n        for target in nbs:\n            deg[target] = deg.get(target, 0) + 1\n    return deg\n"),
            _impl("nested_count_comprehension", "def in_degree_comp(graph):\n    return {node: sum(nbs.count(node) for nbs in graph.values()) for node in graph}\n"),
            _impl("explicit_nested_for", "def in_degree_nested_for(graph):\n    deg = {}\n    for node in graph:\n        deg[node] = 0\n    for u in graph:\n        for v in graph[u]:\n            if v in deg:\n                deg[v] += 1\n            else:\n                deg[v] = 1\n    return deg\n"),
        ),
        hard_negatives=(
            _hard("graph.in_degree_missing_zeros", "explicit_for_loop", "boundary_condition", _case({"a": ["b"], "b": []}, expected={"a": 0, "b": 1}), "Omits zero in-degree source nodes from result dict.", "def in_degree_nonzero_only(graph):\n    deg = {}\n    for nbs in graph.values():\n        for v in nbs:\n            deg[v] = deg.get(v, 0) + 1\n    return deg\n"),
            _hard("graph.total_degree_map", "init_zero_and_accumulate", "degree_definition", _case({"a": ["b"], "b": []}, expected={"a": 0, "b": 1}), "Computes in-degree + out-degree instead of in-degree only.", "def total_degree_map(graph):\n    deg = {node: len(nbs) for node, nbs in graph.items()}\n    for nbs in graph.values():\n        for v in nbs:\n            deg[v] = deg.get(v, 0) + 1\n    return deg\n"),
        ),
        cases=(_case({"a": ["b", "c"], "b": ["c"], "c": []}, expected={"a": 0, "b": 1, "c": 2}), _case({}, expected={})),
    ),
    FamilyV2Spec(
        family_id="graph.shortest_path_length_unweighted",
        domain="basic_graph_algorithms",
        semantic_task="graph.shortest_path_length_unweighted",
        contract=ContractSpec(
            domain_kind="graph_adj_and_two_nodes",
            input_contract="graph is a directed adjacency dict of string nodes; start and target are string nodes.",
            output_contract="Return minimum number of edges from start to target, or -1 if unreachable (0 if start == target).",
            assumptions="Unweighted directed edges; cycles possible.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("bfs_queue_distance", "def shortest_path_bfs_queue(graph, start, target):\n    if start == target:\n        return 0\n    dist = {start: 0}\n    queue = [start]\n    head = 0\n    while head < len(queue):\n        node = queue[head]\n        head += 1\n        for nb in graph.get(node, []):\n            if nb == target:\n                return dist[node] + 1\n            if nb not in dist:\n                dist[nb] = dist[node] + 1\n                queue.append(nb)\n    return -1\n"),
            _impl("bfs_level_frontier", "def shortest_path_frontier(graph, start, target):\n    visited = {start}\n    frontier = [start]\n    steps = 0\n    while frontier:\n        if target in frontier:\n            return steps\n        nxt = []\n        for node in frontier:\n            for nb in graph.get(node, []):\n                if nb not in visited:\n                    visited.add(nb)\n                    nxt.append(nb)\n        frontier = nxt\n        steps += 1\n    return -1\n"),
            _impl("bellman_relaxation", "def shortest_path_relax(graph, start, target):\n    if start == target:\n        return 0\n    nodes = set(graph.keys()) | {start, target}\n    for nbs in graph.values():\n        nodes.update(nbs)\n    dist = {start: 0}\n    for _ in range(len(nodes) - 1):\n        changed = False\n        for u, nbs in graph.items():\n            if u in dist:\n                for v in nbs:\n                    cand = dist[u] + 1\n                    if v not in dist or cand < dist[v]:\n                        dist[v] = cand\n                        changed = True\n        if not changed:\n            break\n    return dist.get(target, -1)\n"),
        ),
        hard_negatives=(
            _hard("graph.dfs_first_path_length", "dfs_stack", "algorithm_semantics", _case({"a": ["b", "c"], "b": ["d"], "d": ["c"], "c": []}, "a", "c", expected=1), "Uses DFS which can return a non-shortest path length.", "def dfs_any_path_length(graph, start, target):\n    visited = set()\n    stack = [(start, 0)]\n    while stack:\n        node, depth = stack.pop()\n        if node == target:\n            return depth\n        if node in visited:\n            continue\n        visited.add(node)\n        for nb in reversed(graph.get(node, [])):\n            if nb not in visited:\n                stack.append((nb, depth + 1))\n    return -1\n"),
            _hard("graph.shortest_path_node_count", "bfs_queue_distance", "off_by_one", _case({"a": ["b"], "b": []}, "a", "b", expected=1), "Counts vertices on path instead of edges (off by +1).", "def shortest_path_vertex_count(graph, start, target):\n    if start == target:\n        return 1\n    dist = {start: 1}\n    queue = [start]\n    head = 0\n    while head < len(queue):\n        node = queue[head]\n        head += 1\n        for nb in graph.get(node, []):\n            if nb == target:\n                return dist[node] + 1\n            if nb not in dist:\n                dist[nb] = dist[node] + 1\n                queue.append(nb)\n    return -1\n"),
        ),
        cases=(_case({"a": ["b", "c"], "b": ["d"], "d": ["c"], "c": []}, "a", "c", expected=1), _case({"a": ["b"], "b": ["c"], "c": []}, "a", "c", expected=2), _case({"a": []}, "a", "b", expected=-1)),
    ),
    FamilyV2Spec(
        family_id="graph.has_cycle_directed",
        domain="basic_graph_algorithms",
        semantic_task="graph.has_cycle_directed",
        contract=ContractSpec(
            domain_kind="graph_adj",
            input_contract="graph is a finite directed adjacency dict mapping string nodes to lists of neighbor strings.",
            output_contract="Return True iff the directed graph contains at least one directed cycle.",
            assumptions="Self-loops count as cycles.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("kahn_indegree_peeling", "def has_cycle_kahn(graph):\n    nodes = set(graph.keys())\n    for nbs in graph.values():\n        nodes.update(nbs)\n    indeg = {u: 0 for u in nodes}\n    for u, nbs in graph.items():\n        for v in nbs:\n            indeg[v] += 1\n    queue = [u for u, d in indeg.items() if d == 0]\n    visited = 0\n    head = 0\n    while head < len(queue):\n        u = queue[head]\n        head += 1\n        visited += 1\n        for v in graph.get(u, []):\n            indeg[v] -= 1\n            if indeg[v] == 0:\n                queue.append(v)\n    return visited < len(nodes)\n"),
            _impl("dfs_three_color_recursive", "def has_cycle_dfs_colors(graph):\n    state = {}\n    def dfs(u):\n        state[u] = 1\n        for v in graph.get(u, []):\n            s = state.get(v, 0)\n            if s == 1:\n                return True\n            if s == 0 and dfs(v):\n                return True\n        state[u] = 2\n        return False\n    for node in graph:\n        if state.get(node, 0) == 0 and dfs(node):\n            return True\n    return False\n"),
            _impl("iterative_sink_removal", "def has_cycle_sink_prune(graph):\n    nodes = set(graph.keys())\n    for nbs in graph.values():\n        nodes.update(nbs)\n    remaining = {u: set(graph.get(u, [])) for u in nodes}\n    while True:\n        sinks = [u for u, nbs in remaining.items() if not nbs]\n        if not sinks:\n            break\n        sink_set = set(sinks)\n        for u in sinks:\n            del remaining[u]\n        for u in remaining:\n            remaining[u] -= sink_set\n    return len(remaining) > 0\n"),
        ),
        hard_negatives=(
            _hard("graph.has_self_loop_only", "any_generator", "incomplete_check", _case({"a": ["b"], "b": ["a"]}, expected=True), "Only checks 1-node self-loops and misses multi-node cycles.", "def has_self_loop(graph):\n    return any(u in nbs for u, nbs in graph.items())\n"),
            _hard("graph.has_revisited_node_diamond", "dfs_visited_bug", "false_positive_dag", _case({"a": ["b", "c"], "b": ["d"], "c": ["d"], "d": []}, expected=False), "Confuses DAG diamond reconvergence with a cycle.", "def has_revisited_node_bug(graph):\n    visited = set()\n    def dfs(u):\n        visited.add(u)\n        for v in graph.get(u, []):\n            if v in visited or dfs(v):\n                return True\n        return False\n    for u in graph:\n        if u not in visited and dfs(u):\n            return True\n    return False\n"),
        ),
        cases=(_case({"a": ["b"], "b": ["a"]}, expected=True), _case({"a": ["b", "c"], "b": ["d"], "c": ["d"], "d": []}, expected=False), _case({"a": ["a"]}, expected=True), _case({}, expected=False)),
    ),

    # =========================================================================
    # 13. COMBINATORIAL ALGORITHMS (4 new families; 1 finite-domain)
    # =========================================================================
    FamilyV2Spec(
        family_id="comb.gcd_positive",
        domain="combinatorial_algorithms",
        semantic_task="comb.gcd_positive",
        contract=ContractSpec(
            domain_kind="two_pos_ints",
            input_contract="a and b are positive integers.",
            output_contract="Return greatest common divisor of a and b.",
            assumptions="Exact integer arithmetic.",
            exception_contract="Raise ValueError if a <= 0 or b <= 0.",
        ),
        implementations=(
            _impl("euclidean_while", "def gcd_euclid_while(a, b):\n    if a <= 0 or b <= 0:\n        raise ValueError('inputs must be positive')\n    x, y = a, b\n    while y != 0:\n        x, y = y, x % y\n    return x\n"),
            _impl("euclidean_recursive", "def gcd_euclid_rec(a, b):\n    if a <= 0 or b <= 0:\n        raise ValueError('inputs must be positive')\n    def helper(x, y):\n        return x if y == 0 else helper(y, x % y)\n    return helper(a, b)\n"),
            _impl("subtraction_while", "def gcd_subtraction(a, b):\n    if a <= 0 or b <= 0:\n        raise ValueError('inputs must be positive')\n    x, y = a, b\n    while x != y:\n        if x > y:\n            x -= y\n        else:\n            y -= x\n    return x\n"),
            _impl("reverse_divisor_scan", "def gcd_divisor_scan(a, b):\n    if a <= 0 or b <= 0:\n        raise ValueError('inputs must be positive')\n    for d in range(min(a, b), 0, -1):\n        if a % d == 0 and b % d == 0:\n            return d\n    return 1\n"),
        ),
        hard_negatives=(
            _hard("comb.smallest_common_divisor_gt1", "divisor_scan", "extremum_direction", _case(12, 18, expected=6), "Returns smallest common divisor > 1 instead of greatest.", "def smallest_common_factor(a, b):\n    if a <= 0 or b <= 0:\n        raise ValueError('inputs must be positive')\n    for d in range(2, min(a, b) + 1):\n        if a % d == 0 and b % d == 0:\n            return d\n    return 1\n"),
            _hard("comb.min_of_pair", "builtin_min", "algorithm_semantics", _case(12, 18, expected=6), "Returns min(a, b) instead of gcd(a, b).", "def min_positive_pair(a, b):\n    if a <= 0 or b <= 0:\n        raise ValueError('inputs must be positive')\n    return min(a, b)\n"),
        ),
        cases=(_case(12, 18, expected=6), _case(7, 13, expected=1), _case(9, 9, expected=9), _case(0, 5, exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="comb.lcm_positive",
        domain="combinatorial_algorithms",
        semantic_task="comb.lcm_positive",
        contract=ContractSpec(
            domain_kind="two_pos_ints",
            input_contract="a and b are positive integers.",
            output_contract="Return least common multiple of a and b.",
            assumptions="Exact integer arithmetic.",
            exception_contract="Raise ValueError if a <= 0 or b <= 0.",
        ),
        implementations=(
            _impl("gcd_product_formula", "def lcm_via_gcd(a, b):\n    if a <= 0 or b <= 0:\n        raise ValueError('inputs must be positive')\n    x, y = a, b\n    while y != 0:\n        x, y = y, x % y\n    return (a // x) * b\n"),
            _impl("multiple_step_while", "def lcm_step_while(a, b):\n    if a <= 0 or b <= 0:\n        raise ValueError('inputs must be positive')\n    step = max(a, b)\n    other = min(a, b)\n    cand = step\n    while cand % other != 0:\n        cand += step\n    return cand\n"),
            _impl("for_range_multiple", "def lcm_range_scan(a, b):\n    if a <= 0 or b <= 0:\n        raise ValueError('inputs must be positive')\n    hi = max(a, b)\n    for cand in range(hi, a * b + 1, hi):\n        if cand % a == 0 and cand % b == 0:\n            return cand\n    return a * b\n"),
        ),
        hard_negatives=(
            _hard("comb.raw_product_pair", "arithmetic_formula", "missing_gcd_division", _case(4, 6, expected=12), "Returns a * b without dividing by gcd(a, b).", "def product_positive_pair(a, b):\n    if a <= 0 or b <= 0:\n        raise ValueError('inputs must be positive')\n    return a * b\n"),
            _hard("comb.max_of_pair", "builtin_max", "algorithm_semantics", _case(4, 6, expected=12), "Returns max(a, b) instead of lcm(a, b).", "def max_positive_pair(a, b):\n    if a <= 0 or b <= 0:\n        raise ValueError('inputs must be positive')\n    return max(a, b)\n"),
        ),
        cases=(_case(4, 6, expected=12), _case(3, 5, expected=15), _case(7, 7, expected=7), _case(-2, 4, exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="comb.binomial_ncr",
        domain="combinatorial_algorithms",
        semantic_task="comb.binomial_ncr",
        contract=ContractSpec(
            domain_kind="small_nonneg_pair",
            input_contract="n and k are non-negative integers.",
            output_contract="Return binomial coefficient C(n, k); return 0 when k > n.",
            assumptions="Exact integer arithmetic.",
            exception_contract="Raise ValueError if n < 0 or k < 0.",
        ),
        implementations=(
            _impl("multiplicative_loop", "def ncr_multiplicative(n, k):\n    if n < 0 or k < 0:\n        raise ValueError('negative argument')\n    if k > n:\n        return 0\n    r = min(k, n - k)\n    res = 1\n    for i in range(1, r + 1):\n        res = res * (n - r + i) // i\n    return res\n"),
            _impl("dynamic_programming_pascal", "def ncr_pascal_dp(n, k):\n    if n < 0 or k < 0:\n        raise ValueError('negative argument')\n    if k > n:\n        return 0\n    row = [1]\n    for _ in range(n):\n        row = [1] + [row[i] + row[i + 1] for i in range(len(row) - 1)] + [1]\n    return row[k]\n"),
            _impl("factorial_ratio", "def ncr_factorial(n, k):\n    if n < 0 or k < 0:\n        raise ValueError('negative argument')\n    if k > n:\n        return 0\n    def fact(m):\n        p = 1\n        for i in range(2, m + 1):\n            p *= i\n        return p\n    return fact(n) // (fact(k) * fact(n - k))\n"),
        ),
        hard_negatives=(
            _hard("comb.permutations_npr", "explicit_for_loop", "ordering_counted", _case(5, 2, expected=10), "Computes ordered permutations P(n, k) instead of combinations C(n, k).", "def npr_loop(n, k):\n    if n < 0 or k < 0:\n        raise ValueError('negative argument')\n    if k > n:\n        return 0\n    res = 1\n    for i in range(k):\n        res *= (n - i)\n    return res\n"),
            _hard("comb.binomial_raise_k_gt_n", "multiplicative_loop", "boundary_condition", _case(3, 5, expected=0), "Raises ValueError instead of returning 0 when k > n.", "def ncr_strict_bounds(n, k):\n    if n < 0 or k < 0 or k > n:\n        raise ValueError('out of bounds')\n    r = min(k, n - k)\n    res = 1\n    for i in range(1, r + 1):\n        res = res * (n - r + i) // i\n    return res\n"),
        ),
        cases=(_case(5, 2, expected=10), _case(6, 0, expected=1), _case(3, 5, expected=0), _case(-1, 2, exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="comb.small_catalan_0_to_10",
        domain="combinatorial_algorithms",
        semantic_task="comb.small_catalan_0_to_10",
        contract=ContractSpec(
            domain_kind="finite_int_0_to_10",
            input_contract="n is an integer in the finite range 0 <= n <= 10.",
            output_contract="Return the n-th Catalan number C_n (C_0 = 1, C_1 = 1, C_2 = 2, C_3 = 5, ...).",
            assumptions="Finite 11-element domain.",
            exception_contract="Raise ValueError if n < 0 or n > 10.",
            is_finite_domain=True,
            finite_domain_inputs=_CATALAN_0_10,
        ),
        implementations=(
            _impl("dynamic_programming_convolution", "def catalan_dp(n):\n    if n < 0 or n > 10:\n        raise ValueError('n out of 0..10')\n    dp = [0] * (n + 1)\n    dp[0] = 1\n    for i in range(1, n + 1):\n        total = 0\n        for j in range(i):\n            total += dp[j] * dp[i - 1 - j]\n        dp[i] = total\n    return dp[n]\n"),
            _impl("multiplicative_recurrence", "def catalan_recurrence(n):\n    if n < 0 or n > 10:\n        raise ValueError('n out of 0..10')\n    c = 1\n    for i in range(n):\n        c = c * 2 * (2 * i + 1) // (i + 2)\n    return c\n"),
            _impl("binomial_closed_form", "def catalan_binomial(n):\n    if n < 0 or n > 10:\n        raise ValueError('n out of 0..10')\n    res = 1\n    for i in range(1, n + 1):\n        res = res * (2 * n - n + i) // i\n    return res // (n + 1)\n"),
        ),
        hard_negatives=(
            _hard("comb.central_binomial_0_to_10", "binomial_closed_form", "missing_denominator", _case(3, expected=5), "Computes C(2n, n) without dividing by (n + 1).", "def central_binomial_0_10(n):\n    if n < 0 or n > 10:\n        raise ValueError('n out of 0..10')\n    res = 1\n    for i in range(1, n + 1):\n        res = res * (n + i) // i\n    return res\n"),
            _hard("comb.shifted_catalan", "multiplicative_recurrence", "off_by_one", _case(2, expected=2), "Returns C_{n+1} instead of C_n.", "def catalan_shifted_plus_one(n):\n    if n < 0 or n > 10:\n        raise ValueError('n out of 0..10')\n    c = 1\n    for i in range(n + 1):\n        c = c * 2 * (2 * i + 1) // (i + 2)\n    return c\n"),
        ),
        cases=(_case(0, expected=1), _case(3, expected=5), _case(5, expected=42), _case(10, expected=16796)),
    ),

    # =========================================================================
    # 14. DATE AND TIME TRANSFORMATIONS (4 new families; 3 finite-domain)
    # =========================================================================
    FamilyV2Spec(
        family_id="date.days_in_month",
        domain="date_and_time_transformations",
        semantic_task="date.days_in_month",
        contract=ContractSpec(
            domain_kind="finite_month_and_leap",
            input_contract="month is an integer in 1..12 and is_leap is a Python bool.",
            output_contract="Return number of calendar days in that Gregorian month.",
            assumptions="Finite 24-pair domain.",
            exception_contract="Raise ValueError if month not in 1..12.",
            is_finite_domain=True,
            finite_domain_inputs=_MONTH_LEAP_PAIRS,
        ),
        implementations=(
            _impl("lookup_tuple", "def days_in_month_tuple(month, is_leap):\n    if month < 1 or month > 12:\n        raise ValueError('invalid month')\n    base = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)\n    if month == 2 and is_leap:\n        return 29\n    return base[month - 1]\n"),
            _impl("set_membership_branches", "def days_in_month_sets(month, is_leap):\n    if month < 1 or month > 12:\n        raise ValueError('invalid month')\n    if month == 2:\n        return 29 if is_leap else 28\n    if month in {4, 6, 9, 11}:\n        return 30\n    return 31\n"),
            _impl("knuckle_parity_formula", "def days_in_month_formula(month, is_leap):\n    if month < 1 or month > 12:\n        raise ValueError('invalid month')\n    if month == 2:\n        return 28 + (1 if is_leap else 0)\n    return 30 + ((month + (month // 8)) % 2)\n"),
        ),
        hard_negatives=(
            _hard("date.days_in_month_no_leap", "lookup_tuple", "leap_flag_ignored", _case(2, True, expected=29), "Ignores is_leap and always returns 28 for February.", "def days_in_month_ignore_leap(month, is_leap):\n    if month < 1 or month > 12:\n        raise ValueError('invalid month')\n    return (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[month - 1]\n"),
            _hard("date.days_in_month_august_30_bug", "set_membership_branches", "constant_error", _case(8, False, expected=31), "Alternates 31/30 strictly and returns 30 for August.", "def days_in_month_alt_bug(month, is_leap):\n    if month < 1 or month > 12:\n        raise ValueError('invalid month')\n    if month == 2:\n        return 29 if is_leap else 28\n    return 31 if month % 2 == 1 else 30\n"),
        ),
        cases=(_case(2, True, expected=29), _case(2, False, expected=28), _case(4, False, expected=30), _case(8, False, expected=31)),
    ),
    FamilyV2Spec(
        family_id="date.month_to_quarter",
        domain="date_and_time_transformations",
        semantic_task="date.month_to_quarter",
        contract=ContractSpec(
            domain_kind="finite_month_1_to_12",
            input_contract="month is an integer in 1..12.",
            output_contract="Return calendar quarter 1, 2, 3, or 4.",
            assumptions="Finite 12-element domain.",
            exception_contract="Raise ValueError if month not in 1..12.",
            is_finite_domain=True,
            finite_domain_inputs=_MONTHS,
        ),
        implementations=(
            _impl("integer_division_formula", "def month_to_quarter_div(month):\n    if month < 1 or month > 12:\n        raise ValueError('invalid month')\n    return (month - 1) // 3 + 1\n"),
            _impl("threshold_branches", "def month_to_quarter_branch(month):\n    if month < 1 or month > 12:\n        raise ValueError('invalid month')\n    if month <= 3:\n        return 1\n    if month <= 6:\n        return 2\n    if month <= 9:\n        return 3\n    return 4\n"),
            _impl("lookup_tuple", "def month_to_quarter_table(month):\n    if month < 1 or month > 12:\n        raise ValueError('invalid month')\n    return (1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4)[month - 1]\n"),
        ),
        hard_negatives=(
            _hard("date.month_to_quarter_off_by_one", "integer_division_formula", "off_by_one", _case(3, expected=1), "Computes month // 3 + 1 which shifts boundary months 3, 6, 9, 12.", "def month_to_quarter_bug(month):\n    if month < 1 or month > 12:\n        raise ValueError('invalid month')\n    return month // 3 + 1\n"),
            _hard("date.month_to_half_year", "threshold_branches", "granularity_difference", _case(4, expected=2), "Maps month to half-year (1 or 2) instead of quarter.", "def month_to_half(month):\n    if month < 1 or month > 12:\n        raise ValueError('invalid month')\n    return 1 if month <= 6 else 2\n"),
        ),
        cases=(_case(1, expected=1), _case(3, expected=1), _case(4, expected=2), _case(12, expected=4)),
    ),
    FamilyV2Spec(
        family_id="date.is_weekend_weekday",
        domain="date_and_time_transformations",
        semantic_task="date.is_weekend_weekday",
        contract=ContractSpec(
            domain_kind="finite_weekday_0_to_6",
            input_contract="day is an integer in 0..6 where 0=Monday .. 5=Saturday, 6=Sunday.",
            output_contract="Return True iff day is Saturday (5) or Sunday (6).",
            assumptions="Finite 7-element ISO-Python weekday convention.",
            exception_contract="Raise ValueError if day not in 0..6.",
            is_finite_domain=True,
            finite_domain_inputs=_WEEKDAYS,
        ),
        implementations=(
            _impl("threshold_comparison", "def is_weekend_ge(day):\n    if day < 0 or day > 6:\n        raise ValueError('invalid weekday')\n    return day >= 5\n"),
            _impl("set_membership", "def is_weekend_set(day):\n    if day < 0 or day > 6:\n        raise ValueError('invalid weekday')\n    return day in {5, 6}\n"),
            _impl("lookup_tuple", "def is_weekend_table(day):\n    if day < 0 or day > 6:\n        raise ValueError('invalid weekday')\n    return (False, False, False, False, False, True, True)[day]\n"),
        ),
        hard_negatives=(
            _hard("date.is_weekday_business", "threshold_comparison", "boolean_negation", _case(5, expected=True), "Returns True for Monday..Friday (negated).", "def is_workday_lt(day):\n    if day < 0 or day > 6:\n        raise ValueError('invalid weekday')\n    return day < 5\n"),
            _hard("date.is_weekend_sunday_zero", "set_membership", "indexing_convention", _case(0, expected=False), "Assumes 0=Sunday, 6=Saturday convention.", "def is_weekend_sun_zero(day):\n    if day < 0 or day > 6:\n        raise ValueError('invalid weekday')\n    return day in {0, 6}\n"),
        ),
        cases=(_case(0, expected=False), _case(4, expected=False), _case(5, expected=True), _case(6, expected=True)),
    ),
    FamilyV2Spec(
        family_id="date.hms_to_seconds",
        domain="date_and_time_transformations",
        semantic_task="date.hms_to_seconds",
        contract=ContractSpec(
            domain_kind="hms_triple",
            input_contract="hours >= 0, 0 <= minutes <= 59, 0 <= seconds <= 59 are integers.",
            output_contract="Return total elapsed seconds: hours * 3600 + minutes * 60 + seconds.",
            assumptions="Exact integer arithmetic.",
            exception_contract="Raise ValueError if any component is out of bounds.",
        ),
        implementations=(
            _impl("linear_formula", "def hms_to_sec_formula(hours, minutes, seconds):\n    if hours < 0 or not (0 <= minutes < 60) or not (0 <= seconds < 60):\n        raise ValueError('invalid time')\n    return hours * 3600 + minutes * 60 + seconds\n"),
            _impl("horner_accumulation", "def hms_to_sec_horner(hours, minutes, seconds):\n    if hours < 0 or not (0 <= minutes < 60) or not (0 <= seconds < 60):\n        raise ValueError('invalid time')\n    total = hours\n    total = total * 60 + minutes\n    total = total * 60 + seconds\n    return total\n"),
            _impl("dot_product_weights", "def hms_to_sec_weights(hours, minutes, seconds):\n    if hours < 0 or not (0 <= minutes < 60) or not (0 <= seconds < 60):\n        raise ValueError('invalid time')\n    return sum(v * w for v, w in zip((hours, minutes, seconds), (3600, 60, 1)))\n"),
        ),
        hard_negatives=(
            _hard("date.hms_to_minutes_floor", "linear_formula", "unit_mismatch", _case(1, 2, 30, expected=3750), "Returns total whole minutes instead of seconds.", "def hms_to_total_minutes(hours, minutes, seconds):\n    if hours < 0 or not (0 <= minutes < 60) or not (0 <= seconds < 60):\n        raise ValueError('invalid time')\n    return hours * 60 + minutes\n"),
            _hard("date.hms_wrong_hour_factor", "linear_formula", "constant_error", _case(1, 0, 0, expected=3600), "Multiplies hours by 600 instead of 3600.", "def hms_wrong_factor(hours, minutes, seconds):\n    if hours < 0 or not (0 <= minutes < 60) or not (0 <= seconds < 60):\n        raise ValueError('invalid time')\n    return hours * 600 + minutes * 60 + seconds\n"),
        ),
        cases=(_case(1, 2, 3, expected=3723), _case(0, 0, 0, expected=0), _case(0, 60, 0, exception="ValueError")),
    ),

    # =========================================================================
    # 15. DATA CLEANING (5 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="clean.drop_none_values",
        domain="data_cleaning",
        semantic_task="clean.drop_none_values",
        contract=ContractSpec(
            domain_kind="optional_int_list",
            input_contract="values is a finite list containing integers and/or None.",
            output_contract="Return a new list retaining all elements that are not None (preserving 0 and order).",
            assumptions="0 is valid and must NOT be dropped.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("list_comprehension", "def drop_none_comp(values):\n    return [v for v in values if v is not None]\n"),
            _impl("explicit_for_loop", "def drop_none_for(values):\n    out = []\n    for v in values:\n        if v is not None:\n            out.append(v)\n    return out\n"),
            _impl("functional_filter", "def drop_none_filter(values):\n    return list(filter(lambda v: v is not None, values))\n"),
        ),
        hard_negatives=(
            _hard("clean.drop_falsy_values", "list_comprehension", "predicate_semantics", _case([0, None, 1], expected=[0, 1]), "Drops 0 along with None by using truthiness check.", "def drop_falsy_comp(values):\n    return [v for v in values if v]\n"),
            _hard("clean.count_none_values", "generator_expression", "return_type", _case([0, None, 1], expected=[0, 1]), "Counts None values instead of returning filtered list.", "def count_none_values(values):\n    return sum(1 for v in values if v is None)\n"),
        ),
        cases=(_case([0, None, 2, None, -1], expected=[0, 2, -1]), _case([None], expected=[]), _case([], expected=[])),
    ),
    FamilyV2Spec(
        family_id="clean.fill_none_with_default",
        domain="data_cleaning",
        semantic_task="clean.fill_none_with_default",
        contract=ContractSpec(
            domain_kind="optional_int_list_and_int",
            input_contract="values is a finite list of integers/None and default is an integer.",
            output_contract="Return a new list replacing only None elements with default (0 remains 0).",
            assumptions="Input list is not mutated.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("list_comprehension", "def fill_none_comp(values, default):\n    return [default if v is None else v for v in values]\n"),
            _impl("explicit_for_loop", "def fill_none_for(values, default):\n    out = []\n    for v in values:\n        if v is None:\n            out.append(default)\n        else:\n            out.append(v)\n    return out\n"),
            _impl("functional_map", "def fill_none_map(values, default):\n    return list(map(lambda v: default if v is None else v, values))\n"),
        ),
        hard_negatives=(
            _hard("clean.fill_falsy_with_default", "list_comprehension", "predicate_semantics", _case([0, None, 2], 9, expected=[0, 9, 2]), "Replaces 0 with default because of `v or default`.", "def fill_falsy_or(values, default):\n    return [v or default for v in values]\n"),
            _hard("clean.fill_none_in_place", "explicit_for_index", "side_effect", _case([None, 1], 5, expected=[5, 1]), "Mutates caller list in place.", "def fill_none_inplace(values, default):\n    for i in range(len(values)):\n        if values[i] is None:\n            values[i] = default\n    return values\n", mutation_contract="Mutates values list in place."),
        ),
        cases=(_case([0, None, 2], 9, expected=[0, 9, 2]), _case([], 5, expected=[]), _case([None, None], -1, expected=[-1, -1])),
    ),
    FamilyV2Spec(
        family_id="clean.clip_values_to_bounds",
        domain="data_cleaning",
        semantic_task="clean.clip_values_to_bounds",
        contract=ContractSpec(
            domain_kind="int_list_and_bounds",
            input_contract="values is a finite list of integers; low and high are integers with low <= high.",
            output_contract="Return a new list where each element is clamped to [low, high].",
            assumptions="Input list is not mutated.",
            exception_contract="Raise ValueError if low > high.",
        ),
        implementations=(
            _impl("nested_min_max_comp", "def clip_values_minmax(values, low, high):\n    if low > high:\n        raise ValueError('low > high')\n    return [max(low, min(high, v)) for v in values]\n"),
            _impl("explicit_branch_loop", "def clip_values_for(values, low, high):\n    if low > high:\n        raise ValueError('low > high')\n    out = []\n    for v in values:\n        if v < low:\n            out.append(low)\n        elif v > high:\n            out.append(high)\n        else:\n            out.append(v)\n    return out\n"),
            _impl("sorted_median_of_three", "def clip_values_sort3(values, low, high):\n    if low > high:\n        raise ValueError('low > high')\n    return [sorted((low, v, high))[1] for v in values]\n"),
        ),
        hard_negatives=(
            _hard("clean.filter_values_in_bounds", "list_comprehension", "filtering_instead_of_clamping", _case([-5, 2, 10], 0, 5, expected=[0, 2, 5]), "Drops out-of-range values instead of clamping them.", "def filter_in_bounds(values, low, high):\n    if low > high:\n        raise ValueError('low > high')\n    return [v for v in values if low <= v <= high]\n"),
            _hard("clean.clip_upper_only", "list_comprehension", "incomplete_bound", _case([-5, 2, 10], 0, 5, expected=[0, 2, 5]), "Clamps upper bound only and leaves values below low unchanged.", "def clip_upper_only(values, low, high):\n    if low > high:\n        raise ValueError('low > high')\n    return [min(high, v) for v in values]\n"),
        ),
        cases=(_case([-5, 0, 2, 10], 0, 5, expected=[0, 0, 2, 5]), _case([], 0, 5, expected=[]), _case([1], 5, 0, exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="clean.strip_and_drop_blank_strings",
        domain="data_cleaning",
        semantic_task="clean.strip_and_drop_blank_strings",
        contract=ContractSpec(
            domain_kind="string_list",
            input_contract="items is a finite list of strings.",
            output_contract="Return trimmed strings in original order, excluding strings that become empty after strip().",
            assumptions="Whitespace-only entries are dropped.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("explicit_for_loop", "def clean_strings_for(items):\n    out = []\n    for s in items:\n        trimmed = s.strip()\n        if trimmed:\n            out.append(trimmed)\n    return out\n"),
            _impl("two_stage_comprehension", "def clean_strings_comp(items):\n    return [s for s in (item.strip() for item in items) if s]\n"),
            _impl("functional_map_filter", "def clean_strings_map_filter(items):\n    return list(filter(None, map(str.strip, items)))\n"),
        ),
        hard_negatives=(
            _hard("clean.strip_keep_blank_strings", "list_comprehension", "boundary_condition", _case(["  a ", "   ", "b"], expected=["a", "b"]), "Retains empty strings after stripping.", "def strip_keep_empty(items):\n    return [s.strip() for s in items]\n"),
            _hard("clean.drop_blank_without_strip", "list_comprehension", "missing_normalization", _case(["  a ", "   "], expected=["a"]), "Drops blank strings but leaves outer whitespace on non-blank strings.", "def drop_blank_untrimmed(items):\n    return [s for s in items if s.strip()]\n"),
        ),
        cases=(_case(["  a ", "   ", "", "\tb\n"], expected=["a", "b"]), _case([], expected=[])),
    ),
    FamilyV2Spec(
        family_id="clean.dedup_records_by_key",
        domain="data_cleaning",
        semantic_task="clean.dedup_records_by_key",
        contract=ContractSpec(
            domain_kind="record_list_and_key",
            input_contract="records is a finite list of dicts containing string key field_name with hashable values.",
            output_contract="Return first record for each distinct record[field_name], preserving order.",
            assumptions="All records contain field_name.",
            exception_contract="Raise KeyError if a record lacks field_name.",
        ),
        implementations=(
            _impl("hash_set_seen_for", "def dedup_records_seen(records, field_name):\n    seen = set()\n    out = []\n    for rec in records:\n        key = rec[field_name]\n        if key not in seen:\n            seen.add(key)\n            out.append(rec)\n    return out\n"),
            _impl("dict_first_entry", "def dedup_records_dict(records, field_name):\n    table = {}\n    for rec in records:\n        key = rec[field_name]\n        if key not in table:\n            table[key] = rec\n    return list(table.values())\n"),
            _impl("while_loop_seen", "def dedup_records_while(records, field_name):\n    seen = set()\n    out = []\n    i = 0\n    while i < len(records):\n        rec = records[i]\n        k = rec[field_name]\n        if k not in seen:\n            seen.add(k)\n            out.append(rec)\n        i += 1\n    return out\n"),
        ),
        hard_negatives=(
            _hard("clean.dedup_records_keep_last", "dict_overwrite", "tie_precedence", _case([{"id": 1, "v": "a"}, {"id": 1, "v": "b"}], "id", expected=[{"id": 1, "v": "a"}]), "Keeps last duplicate record instead of first.", "def dedup_records_last(records, field_name):\n    table = {rec[field_name]: rec for rec in records}\n    return list(table.values())\n"),
            _hard("clean.extract_unique_field_values", "dict_fromkeys_dedup", "return_type", _case([{"id": 1, "v": "a"}, {"id": 2, "v": "b"}], "id", expected=[{"id": 1, "v": "a"}, {"id": 2, "v": "b"}]), "Returns list of field values instead of full record dicts.", "def unique_field_values(records, field_name):\n    return list(dict.fromkeys(rec[field_name] for rec in records))\n"),
        ),
        cases=(_case([{"id": 1, "v": "a"}, {"id": 2, "v": "b"}, {"id": 1, "v": "c"}], "id", expected=[{"id": 1, "v": "a"}, {"id": 2, "v": "b"}]), _case([], "id", expected=[])),
    ),

    # =========================================================================
    # 16. TEXT NORMALIZATION (4 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="text.snake_to_camel",
        domain="text_normalization",
        semantic_task="text.snake_to_camel",
        contract=ContractSpec(
            domain_kind="snake_string",
            input_contract="text is an ASCII lowercase snake_case string with single underscores between non-empty words (or '').",
            output_contract="Return lowerCamelCase string (first word lowercase, subsequent words capitalized).",
            assumptions="Empty string returns ''.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("split_and_capitalize", "def snake_to_camel_split(text):\n    if not text:\n        return ''\n    parts = text.split('_')\n    return parts[0] + ''.join(p[:1].upper() + p[1:] for p in parts[1:])\n"),
            _impl("state_machine_for", "def snake_to_camel_scan(text):\n    out = []\n    upper_next = False\n    for ch in text:\n        if ch == '_':\n            upper_next = True\n        elif upper_next:\n            out.append(ch.upper())\n            upper_next = False\n        else:\n            out.append(ch)\n    return ''.join(out)\n"),
            _impl("enumerate_parts", "def snake_to_camel_enum(text):\n    if not text:\n        return ''\n    words = text.split('_')\n    res = []\n    for i, w in enumerate(words):\n        res.append(w if i == 0 else w.capitalize())\n    return ''.join(res)\n"),
        ),
        hard_negatives=(
            _hard("text.snake_to_pascal", "split_and_capitalize", "case_convention", _case("hello_world", expected="helloWorld"), "Capitalizes the first word as well (PascalCase).", "def snake_to_pascal(text):\n    return ''.join(p.capitalize() for p in text.split('_') if p)\n"),
            _hard("text.remove_underscores", "builtin_replace", "missing_capitalization", _case("hello_world", expected="helloWorld"), "Removes underscores without capitalizing word starts.", "def strip_underscores_only(text):\n    return text.replace('_', '')\n"),
        ),
        cases=(_case("hello_world_test", expected="helloWorldTest"), _case("single", expected="single"), _case("", expected="")),
    ),
    FamilyV2Spec(
        family_id="text.camel_to_snake",
        domain="text_normalization",
        semantic_task="text.camel_to_snake",
        contract=ContractSpec(
            domain_kind="camel_string",
            input_contract="text is a simple lowerCamelCase ASCII alphabetic string (or '').",
            output_contract="Insert '_' before each uppercase ASCII letter and lowercase all letters.",
            assumptions="No acronyms or leading uppercase characters in lowerCamelCase contract.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("explicit_for_loop", "def camel_to_snake_for(text):\n    out = []\n    for ch in text:\n        if 'A' <= ch <= 'Z':\n            out.append('_')\n            out.append(ch.lower())\n        else:\n            out.append(ch)\n    return ''.join(out)\n"),
            _impl("generator_join", "def camel_to_snake_gen(text):\n    return ''.join('_' + ch.lower() if ch.isupper() else ch for ch in text)\n"),
            _impl("while_loop_index", "def camel_to_snake_while(text):\n    parts = []\n    i = 0\n    while i < len(text):\n        c = text[i]\n        if c.isupper():\n            parts.append('_' + c.lower())\n        else:\n            parts.append(c)\n        i += 1\n    return ''.join(parts)\n"),
        ),
        hard_negatives=(
            _hard("text.camel_to_kebab", "generator_join", "delimiter_mismatch", _case("helloWorld", expected="hello_world"), "Uses '-' separator instead of '_'.", "def camel_to_kebab(text):\n    return ''.join('-' + ch.lower() if ch.isupper() else ch for ch in text)\n"),
            _hard("text.lowercase_only", "builtin_method", "missing_delimiter", _case("helloWorld", expected="hello_world"), "Lowercases without inserting underscores.", "def camel_to_lower_only(text):\n    return text.lower()\n"),
        ),
        cases=(_case("helloWorldTest", expected="hello_world_test"), _case("word", expected="word"), _case("", expected="")),
    ),
    FamilyV2Spec(
        family_id="text.slugify_ascii_basic",
        domain="text_normalization",
        semantic_task="text.slugify_ascii_basic",
        contract=ContractSpec(
            domain_kind="string",
            input_contract="text is an ASCII string.",
            output_contract="Lowercase text, replace any run of non-alphanumeric characters with a single '-', and strip edge hyphens.",
            assumptions="ASCII alphanumeric means a-z, 0-9 after lowercasing.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("state_machine_scan", "def slugify_scan(text):\n    out = []\n    in_sep = False\n    for ch in text.lower():\n        if ('a' <= ch <= 'z') or ('0' <= ch <= '9'):\n            if in_sep and out:\n                out.append('-')\n            out.append(ch)\n            in_sep = False\n        else:\n            in_sep = True\n    return ''.join(out)\n"),
            _impl("replace_and_split", "def slugify_split(text):\n    cleaned = ''.join(ch if (('a' <= ch <= 'z') or ('0' <= ch <= '9')) else ' ' for ch in text.lower())\n    return '-'.join(cleaned.split())\n"),
            _impl("token_accumulator", "def slugify_tokens(text):\n    tokens = []\n    cur = []\n    for ch in text.lower():\n        if ('a' <= ch <= 'z') or ('0' <= ch <= '9'):\n            cur.append(ch)\n        elif cur:\n            tokens.append(''.join(cur))\n            cur = []\n    if cur:\n        tokens.append(''.join(cur))\n    return '-'.join(tokens)\n"),
        ),
        hard_negatives=(
            _hard("text.slugify_space_only", "split_join_builtin", "punctuation_unhandled", _case("Hello, World!", expected="hello-world"), "Replaces spaces only and leaves punctuation characters.", "def slugify_spaces_only(text):\n    return '-'.join(text.lower().split())\n"),
            _hard("text.slugify_underscore", "replace_and_split", "delimiter_mismatch", _case("Hello World", expected="hello-world"), "Joins tokens with '_' instead of '-'.", "def slugify_underscore(text):\n    cleaned = ''.join(ch if (('a' <= ch <= 'z') or ('0' <= ch <= '9')) else ' ' for ch in text.lower())\n    return '_'.join(cleaned.split())\n"),
        ),
        cases=(_case("  Hello, World! 2026 ", expected="hello-world-2026"), _case("---", expected=""), _case("abc", expected="abc")),
    ),
    FamilyV2Spec(
        family_id="text.strip_ascii_punctuation",
        domain="text_normalization",
        semantic_task="text.strip_ascii_punctuation",
        contract=ContractSpec(
            domain_kind="string",
            input_contract="text is a Python string.",
            output_contract="Remove every character in '.,!?;:-' while preserving all other characters and order.",
            assumptions="Fixed punctuation set '.,!?;:-'.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("generator_join", "def strip_punct_gen(text):\n    punct = set('.,!?;:-')\n    return ''.join(ch for ch in text if ch not in punct)\n"),
            _impl("explicit_for_loop", "def strip_punct_for(text):\n    out = []\n    for ch in text:\n        if ch not in '.,!?;:-':\n            out.append(ch)\n    return ''.join(out)\n"),
            _impl("iterative_replace", "def strip_punct_replace(text):\n    res = text\n    for ch in '.,!?;:-':\n        res = res.replace(ch, '')\n    return res\n"),
        ),
        hard_negatives=(
            _hard("text.strip_edge_punctuation_only", "builtin_strip", "scope_difference", _case("a, b!", expected="a b"), "Strips punctuation only at string edges.", "def strip_edge_punct(text):\n    return text.strip('.,!?;:-')\n"),
            _hard("text.replace_punct_with_space", "generator_join", "replacement_mismatch", _case("hi!", expected="hi"), "Replaces punctuation with space instead of deleting it.", "def punct_to_space(text):\n    return ''.join(' ' if ch in '.,!?;:-' else ch for ch in text)\n"),
        ),
        cases=(_case("Hello, world! Ready?", expected="Hello world Ready"), _case("a-b:c;d.", expected="abcd"), _case("", expected="")),
    ),
    FamilyV2Spec(
        family_id="text.title_case_ascii_words",
        domain="text_normalization",
        semantic_task="text.title_case_ascii_words",
        contract=ContractSpec(
            domain_kind="string",
            input_contract="text is a Python string of ASCII words separated by spaces.",
            output_contract="Collapse whitespace runs to single spaces and capitalize the first character of each word while lowercasing the rest.",
            assumptions="Whitespace-only input returns ''.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("split_capitalize_join", "def title_words_split(text):\n    return ' '.join(word.capitalize() for word in text.split())\n"),
            _impl("explicit_for_slice", "def title_words_for(text):\n    out = []\n    for word in text.split():\n        out.append(word[0].upper() + word[1:].lower())\n    return ' '.join(out)\n"),
            _impl("state_machine_scan", "def title_words_scan(text):\n    out = []\n    in_word = False\n    for ch in text:\n        if ch.isspace():\n            in_word = False\n        else:\n            if not in_word:\n                if out:\n                    out.append(' ')\n                out.append(ch.upper())\n                in_word = True\n            else:\n                out.append(ch.lower())\n    return ''.join(out)\n"),
        ),
        hard_negatives=(
            _hard("text.uppercase_words", "split_join_builtin", "case_convention", _case("hello WORLD", expected="Hello World"), "Uppercases every character instead of title-casing.", "def upper_words_split(text):\n    return ' '.join(word.upper() for word in text.split())\n"),
            _hard("text.capitalize_sentence_only", "split_join_builtin", "scope_difference", _case("hello world", expected="Hello World"), "Capitalizes only the very first character of the sentence.", "def sentence_case_split(text):\n    joined = ' '.join(text.split())\n    return joined.capitalize()\n"),
        ),
        cases=(_case("  hELLo   wORld ", expected="Hello World"), _case("single", expected="Single"), _case("   ", expected="")),
    ),
    FamilyV2Spec(
        family_id="text.pad_left_with_char",
        domain="text_normalization",
        semantic_task="text.pad_left_with_char",
        contract=ContractSpec(
            domain_kind="string_width_char",
            input_contract="text is a string, width is a non-negative integer, fill_char is a 1-character string.",
            output_contract="Left-pad text with fill_char to reach length width; return text unchanged if len(text) >= width.",
            assumptions="Never truncates strings longer than width.",
            exception_contract="Raise ValueError if width < 0 or len(fill_char) != 1.",
        ),
        implementations=(
            _impl("builtin_rjust", "def pad_left_rjust(text, width, fill_char):\n    if width < 0 or len(fill_char) != 1:\n        raise ValueError('invalid padding parameters')\n    return text.rjust(width, fill_char)\n"),
            _impl("repeat_prefix_concat", "def pad_left_concat(text, width, fill_char):\n    if width < 0 or len(fill_char) != 1:\n        raise ValueError('invalid padding parameters')\n    missing = width - len(text)\n    if missing <= 0:\n        return text\n    return (fill_char * missing) + text\n"),
            _impl("while_loop_prepend", "def pad_left_while(text, width, fill_char):\n    if width < 0 or len(fill_char) != 1:\n        raise ValueError('invalid padding parameters')\n    chars = []\n    needed = width - len(text)\n    while needed > 0:\n        chars.append(fill_char)\n        needed -= 1\n    return ''.join(chars) + text\n"),
        ),
        hard_negatives=(
            _hard("text.pad_right_with_char", "builtin_ljust", "direction_reversal", _case("42", 5, "0", expected="00042"), "Pads on the right instead of on the left.", "def pad_right_ljust(text, width, fill_char):\n    if width < 0 or len(fill_char) != 1:\n        raise ValueError('invalid padding parameters')\n    return text.ljust(width, fill_char)\n"),
            _hard("text.pad_left_truncate", "repeat_prefix_concat", "truncation_violation", _case("12345", 3, "0", expected="12345"), "Truncates text when len(text) > width.", "def pad_left_or_truncate(text, width, fill_char):\n    if width < 0 or len(fill_char) != 1:\n        raise ValueError('invalid padding parameters')\n    if len(text) >= width:\n        return text[:width]\n    return (fill_char * (width - len(text))) + text\n"),
        ),
        cases=(_case("42", 5, "0", expected="00042"), _case("12345", 3, "0", expected="12345"), _case("a", -1, "0", exception="ValueError")),
    ),

    # =========================================================================
    # 17. STATISTICAL OPERATIONS (5 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="stats.median_numeric",
        domain="statistical_operations",
        semantic_task="stats.median_numeric",
        contract=ContractSpec(
            domain_kind="int_list_nonempty",
            input_contract="values is a non-empty finite list of integers.",
            output_contract="Return median as float (average of two middle elements for even length, float(middle) for odd length).",
            assumptions="Always returns float for type consistency; input is not mutated.",
            exception_contract="Raise ValueError for an empty list.",
        ),
        implementations=(
            _impl("sorting_mid_index", "def median_sorted_index(values):\n    if not values:\n        raise ValueError('empty values')\n    ordered = sorted(values)\n    n = len(ordered)\n    mid = n // 2\n    if n % 2 == 1:\n        return float(ordered[mid])\n    return (ordered[mid - 1] + ordered[mid]) / 2.0\n"),
            _impl("symmetric_endpoints_formula", "def median_symmetric(values):\n    if not values:\n        raise ValueError('empty values')\n    ordered = sorted(values)\n    n = len(ordered)\n    return (ordered[(n - 1) // 2] + ordered[n // 2]) / 2.0\n"),
            _impl("insertion_sort_then_mid", "def median_insertion(values):\n    if not values:\n        raise ValueError('empty values')\n    arr = []\n    for v in values:\n        pos = 0\n        while pos < len(arr) and arr[pos] <= v:\n            pos += 1\n        arr.insert(pos, v)\n    n = len(arr)\n    return (arr[(n - 1) // 2] + arr[n // 2]) / 2.0\n"),
        ),
        hard_negatives=(
            _hard("stats.lower_median_even_bug", "sorting_mid_index", "even_length_handling", _case([1, 2, 3, 4], expected=2.5), "Returns lower middle element instead of averaging two middle elements.", "def lower_median_float(values):\n    if not values:\n        raise ValueError('empty values')\n    ordered = sorted(values)\n    return float(ordered[(len(ordered) - 1) // 2])\n"),
            _hard("stats.upper_median_even_bug", "sorting_mid_index", "even_length_handling", _case([1, 2, 3, 4], expected=2.5), "Returns upper middle element instead of averaging two middle elements.", "def upper_median_float(values):\n    if not values:\n        raise ValueError('empty values')\n    ordered = sorted(values)\n    return float(ordered[len(ordered) // 2])\n"),
        ),
        cases=(_case([1, 2, 100], expected=2.0), _case([1, 2, 3, 4], expected=2.5), _case([7], expected=7.0), _case([], exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="stats.population_variance",
        domain="statistical_operations",
        semantic_task="stats.population_variance",
        contract=ContractSpec(
            domain_kind="int_list_nonempty",
            input_contract="values is a non-empty finite list of integers.",
            output_contract="Return population variance mean((x - mean)**2) as float.",
            assumptions="Divides by N (population), not N - 1 (sample).",
            exception_contract="Raise ValueError for an empty list.",
        ),
        implementations=(
            _impl("two_pass_squared_dev", "def pop_variance_two_pass(values):\n    if not values:\n        raise ValueError('empty values')\n    mean = sum(values) / len(values)\n    return sum((v - mean) ** 2 for v in values) / len(values)\n"),
            _impl("explicit_for_loop", "def pop_variance_for(values):\n    if not values:\n        raise ValueError('empty values')\n    n = len(values)\n    mean = sum(values) / n\n    acc = 0.0\n    for v in values:\n        diff = v - mean\n        acc += diff * diff\n    return acc / n\n"),
            _impl("moment_formula", "def pop_variance_moments(values):\n    if not values:\n        raise ValueError('empty values')\n    n = len(values)\n    mean = sum(values) / n\n    mean_sq = sum(v * v for v in values) / n\n    return mean_sq - mean * mean\n"),
        ),
        hard_negatives=(
            _hard("stats.sample_variance", "two_pass_squared_dev", "denominator_n_minus_1", _case([2, 4], expected=1.0), "Divides by n - 1 (sample variance) instead of n.", "def sample_variance(values):\n    if len(values) < 2:\n        raise ValueError('need at least two values')\n    mean = sum(values) / len(values)\n    return sum((v - mean) ** 2 for v in values) / (len(values) - 1)\n"),
            _hard("stats.mean_absolute_deviation", "two_pass_squared_dev", "norm_mismatch", _case([1, 5], expected=4.0), "Computes mean absolute deviation instead of squared variance.", "def mean_abs_deviation(values):\n    if not values:\n        raise ValueError('empty values')\n    mean = sum(values) / len(values)\n    return sum(abs(v - mean) for v in values) / len(values)\n"),
        ),
        cases=(_case([2, 4], expected=1.0), _case([5, 5, 5], expected=0.0), _case([1, 2, 3], expected=2.0 / 3.0), _case([], exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="stats.range_span",
        domain="statistical_operations",
        semantic_task="stats.range_span",
        contract=ContractSpec(
            domain_kind="int_list_nonempty",
            input_contract="values is a non-empty finite list of integers.",
            output_contract="Return max(values) - min(values).",
            assumptions="Exact integer difference.",
            exception_contract="Raise ValueError for an empty list.",
        ),
        implementations=(
            _impl("builtin_max_min", "def range_span_builtin(values):\n    if not values:\n        raise ValueError('empty values')\n    return max(values) - min(values)\n"),
            _impl("single_pass_for", "def range_span_single_pass(values):\n    if not values:\n        raise ValueError('empty values')\n    lo = values[0]\n    hi = values[0]\n    for v in values[1:]:\n        if v < lo:\n            lo = v\n        if v > hi:\n            hi = v\n    return hi - lo\n"),
            _impl("sorting_endpoints", "def range_span_sorted(values):\n    if not values:\n        raise ValueError('empty values')\n    ordered = sorted(values)\n    return ordered[-1] - ordered[0]\n"),
        ),
        hard_negatives=(
            _hard("stats.endpoint_span_unsorted", "index_subtraction", "order_assumption", _case([5, 1, 9, 3], expected=8), "Computes abs(values[-1] - values[0]) instead of max - min.", "def endpoint_diff_abs(values):\n    if not values:\n        raise ValueError('empty values')\n    return abs(values[-1] - values[0])\n"),
            _hard("stats.range_span_inclusive_count", "builtin_max_min", "off_by_one", _case([1, 5], expected=4), "Adds 1 to max - min.", "def range_span_inclusive(values):\n    if not values:\n        raise ValueError('empty values')\n    return max(values) - min(values) + 1\n"),
        ),
        cases=(_case([5, 1, 9, 3], expected=8), _case([-4, -1], expected=3), _case([7], expected=0), _case([], exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="stats.weighted_average",
        domain="statistical_operations",
        semantic_task="stats.weighted_average",
        contract=ContractSpec(
            domain_kind="two_pos_weighted_lists",
            input_contract="values and weights are equal-length non-empty lists of integers with all weights >= 0 and sum(weights) > 0.",
            output_contract="Return sum(v * w) / sum(weights) as float.",
            assumptions="Non-negative weights with positive total weight.",
            exception_contract="Raise ValueError if empty, mismatched length, negative weight, or zero total weight.",
        ),
        implementations=(
            _impl("zip_generator_ratio", "def weighted_avg_zip(values, weights):\n    if not values or len(values) != len(weights) or any(w < 0 for w in weights):\n        raise ValueError('invalid inputs')\n    total_w = sum(weights)\n    if total_w <= 0:\n        raise ValueError('zero total weight')\n    return sum(v * w for v, w in zip(values, weights)) / total_w\n"),
            _impl("single_pass_for", "def weighted_avg_for(values, weights):\n    if not values or len(values) != len(weights):\n        raise ValueError('invalid inputs')\n    num = 0\n    den = 0\n    for i in range(len(values)):\n        if weights[i] < 0:\n            raise ValueError('negative weight')\n        num += values[i] * weights[i]\n        den += weights[i]\n    if den <= 0:\n        raise ValueError('zero total weight')\n    return num / den\n"),
            _impl("while_loop_index", "def weighted_avg_while(values, weights):\n    if not values or len(values) != len(weights):\n        raise ValueError('invalid inputs')\n    num = 0\n    den = 0\n    i = 0\n    while i < len(values):\n        w = weights[i]\n        if w < 0:\n            raise ValueError('negative weight')\n        num += values[i] * w\n        den += w\n        i += 1\n    if den == 0:\n        raise ValueError('zero total weight')\n    return num / den\n"),
        ),
        hard_negatives=(
            _hard("stats.unweighted_average_pair", "builtin_aggregation", "weights_ignored", _case([10, 20], [1, 3], expected=17.5), "Ignores weights and computes unweighted mean.", "def unweighted_avg_ignoring_weights(values, weights):\n    if not values or len(values) != len(weights) or any(w < 0 for w in weights) or sum(weights) <= 0:\n        raise ValueError('invalid inputs')\n    return sum(values) / len(values)\n"),
            _hard("stats.weighted_sum_div_len", "zip_generator_ratio", "denominator_error", _case([10, 20], [1, 3], expected=17.5), "Divides weighted sum by len(values) instead of sum(weights).", "def weighted_sum_div_count(values, weights):\n    if not values or len(values) != len(weights) or any(w < 0 for w in weights) or sum(weights) <= 0:\n        raise ValueError('invalid inputs')\n    return sum(v * w for v, w in zip(values, weights)) / len(values)\n"),
        ),
        cases=(_case([10, 20], [1, 3], expected=17.5), _case([5], [2], expected=5.0), _case([1, 2], [0, 0], exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="stats.mode_smallest_tie",
        domain="statistical_operations",
        semantic_task="stats.mode_smallest_tie",
        contract=ContractSpec(
            domain_kind="int_list_nonempty",
            input_contract="values is a non-empty finite list of integers.",
            output_contract="Return the most frequent integer; break frequency ties by choosing the smallest value.",
            assumptions="Deterministic smallest-value tie breaking.",
            exception_contract="Raise ValueError for an empty list.",
        ),
        implementations=(
            _impl("freq_dict_min_key", "def mode_smallest_dict(values):\n    if not values:\n        raise ValueError('empty values')\n    counts = {}\n    for v in values:\n        counts[v] = counts.get(v, 0) + 1\n    return min(counts.keys(), key=lambda k: (-counts[k], k))\n"),
            _impl("sorted_run_scan", "def mode_smallest_sorted_runs(values):\n    if not values:\n        raise ValueError('empty values')\n    ordered = sorted(values)\n    best_val = ordered[0]\n    best_cnt = 1\n    cur_val = ordered[0]\n    cur_cnt = 1\n    for v in ordered[1:]:\n        if v == cur_val:\n            cur_cnt += 1\n        else:\n            if cur_cnt > best_cnt:\n                best_cnt = cur_cnt\n                best_val = cur_val\n            cur_val = v\n            cur_cnt = 1\n    if cur_cnt > best_cnt:\n        best_val = cur_val\n    return best_val\n"),
            _impl("set_count_max", "def mode_smallest_set(values):\n    if not values:\n        raise ValueError('empty values')\n    best_val = None\n    best_cnt = -1\n    for v in sorted(set(values)):\n        cnt = values.count(v)\n        if cnt > best_cnt:\n            best_cnt = cnt\n            best_val = v\n    return best_val\n"),
        ),
        hard_negatives=(
            _hard("stats.mode_largest_tie", "freq_dict_max_key", "tie_breaking", _case([3, 1, 3, 1], expected=1), "Breaks frequency ties by choosing largest value instead of smallest.", "def mode_largest_tie(values):\n    if not values:\n        raise ValueError('empty values')\n    counts = {}\n    for v in values:\n        counts[v] = counts.get(v, 0) + 1\n    return max(counts.keys(), key=lambda k: (counts[k], k))\n"),
            _hard("stats.max_frequency_count", "freq_dict_max_key", "return_meaning", _case([5, 5, 2], expected=5), "Returns highest frequency count instead of modal value.", "def max_frequency_only(values):\n    if not values:\n        raise ValueError('empty values')\n    counts = {}\n    for v in values:\n        counts[v] = counts.get(v, 0) + 1\n    return max(counts.values())\n"),
        ),
        cases=(_case([3, 1, 3, 1], expected=1), _case([2, 2, 1], expected=2), _case([9], expected=9), _case([], exception="ValueError")),
    ),

    # =========================================================================
    # 18. TREE TRAVERSAL (5 new families; JSON-serializable binary tree dicts)
    # =========================================================================
    FamilyV2Spec(
        family_id="tree.node_count",
        domain="tree_traversal",
        semantic_task="tree.node_count",
        contract=ContractSpec(
            domain_kind="binary_tree_dict",
            input_contract="root is None or a finite binary tree dict {'val': int, 'left': node|None, 'right': node|None}.",
            output_contract="Return total number of nodes in the tree (0 for None).",
            assumptions="Acyclic tree structure; input is not mutated.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("recursive", "def tree_count_rec(root):\n    if root is None:\n        return 0\n    return 1 + tree_count_rec(root['left']) + tree_count_rec(root['right'])\n"),
            _impl("dfs_stack", "def tree_count_stack(root):\n    if root is None:\n        return 0\n    count = 0\n    stack = [root]\n    while stack:\n        node = stack.pop()\n        count += 1\n        if node['left'] is not None:\n            stack.append(node['left'])\n        if node['right'] is not None:\n            stack.append(node['right'])\n    return count\n"),
            _impl("bfs_queue", "def tree_count_bfs(root):\n    if root is None:\n        return 0\n    queue = [root]\n    head = 0\n    while head < len(queue):\n        node = queue[head]\n        head += 1\n        if node['left'] is not None:\n            queue.append(node['left'])\n        if node['right'] is not None:\n            queue.append(node['right'])\n    return len(queue)\n"),
        ),
        hard_negatives=(
            _hard("tree.leaf_count_only", "recursive", "scope_difference", _case({"val": 1, "left": {"val": 2, "left": None, "right": None}, "right": None}, expected=2), "Counts only leaf nodes instead of all nodes.", "def tree_leaf_count_wrong(root):\n    if root is None:\n        return 0\n    if root['left'] is None and root['right'] is None:\n        return 1\n    return tree_leaf_count_wrong(root['left']) + tree_leaf_count_wrong(root['right'])\n"),
            _hard("tree.left_spine_count", "while_loop", "incomplete_traversal", _case({"val": 1, "left": None, "right": {"val": 2, "left": None, "right": None}}, expected=2), "Follows only left pointers and ignores right subtrees.", "def tree_left_spine_len(root):\n    count = 0\n    cur = root\n    while cur is not None:\n        count += 1\n        cur = cur['left']\n    return count\n"),
        ),
        cases=(
            _case(None, expected=0),
            _case({"val": 1, "left": {"val": 2, "left": None, "right": None}, "right": {"val": 3, "left": None, "right": None}}, expected=3),
            _case({"val": 1, "left": None, "right": {"val": 2, "left": None, "right": None}}, expected=2),
        ),
    ),
    FamilyV2Spec(
        family_id="tree.tree_height",
        domain="tree_traversal",
        semantic_task="tree.tree_height",
        contract=ContractSpec(
            domain_kind="binary_tree_dict",
            input_contract="root is None or a finite binary tree dict {'val': int, 'left': node|None, 'right': node|None}.",
            output_contract="Return number of nodes along longest root-to-leaf path (0 for None, 1 for single node).",
            assumptions="Acyclic tree structure.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("recursive", "def tree_height_rec(root):\n    if root is None:\n        return 0\n    return 1 + max(tree_height_rec(root['left']), tree_height_rec(root['right']))\n"),
            _impl("bfs_levels", "def tree_height_bfs(root):\n    if root is None:\n        return 0\n    level = [root]\n    height = 0\n    while level:\n        height += 1\n        nxt = []\n        for node in level:\n            if node['left'] is not None:\n                nxt.append(node['left'])\n            if node['right'] is not None:\n                nxt.append(node['right'])\n        level = nxt\n    return height\n"),
            _impl("dfs_stack_depth", "def tree_height_stack(root):\n    if root is None:\n        return 0\n    best = 0\n    stack = [(root, 1)]\n    while stack:\n        node, depth = stack.pop()\n        if depth > best:\n            best = depth\n        if node['left'] is not None:\n            stack.append((node['left'], depth + 1))\n        if node['right'] is not None:\n            stack.append((node['right'], depth + 1))\n    return best\n"),
        ),
        hard_negatives=(
            _hard("tree.min_depth", "recursive", "extremum_direction", _case({"val": 1, "left": {"val": 2, "left": {"val": 3, "left": None, "right": None}, "right": None}, "right": {"val": 4, "left": None, "right": None}}, expected=3), "Computes minimum root-to-leaf depth instead of maximum height.", "def tree_min_depth_rec(root):\n    if root is None:\n        return 0\n    if root['left'] is None:\n        return 1 + tree_min_depth_rec(root['right'])\n    if root['right'] is None:\n        return 1 + tree_min_depth_rec(root['left'])\n    return 1 + min(tree_min_depth_rec(root['left']), tree_min_depth_rec(root['right']))\n"),
            _hard("tree.edge_height", "recursive", "off_by_one", _case({"val": 1, "left": None, "right": None}, expected=1), "Measures height in edges (-1 for empty, 0 for single node).", "def tree_height_edges(root):\n    if root is None:\n        return -1\n    return 1 + max(tree_height_edges(root['left']), tree_height_edges(root['right']))\n"),
        ),
        cases=(
            _case(None, expected=0),
            _case({"val": 1, "left": None, "right": None}, expected=1),
            _case({"val": 1, "left": {"val": 2, "left": {"val": 3, "left": None, "right": None}, "right": None}, "right": {"val": 4, "left": None, "right": None}}, expected=3),
        ),
    ),
    FamilyV2Spec(
        family_id="tree.value_sum",
        domain="tree_traversal",
        semantic_task="tree.value_sum",
        contract=ContractSpec(
            domain_kind="binary_tree_dict",
            input_contract="root is None or a finite binary tree dict with integer 'val'.",
            output_contract="Return sum of 'val' across all nodes (0 for None).",
            assumptions="Exact integer addition.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("recursive", "def tree_sum_rec(root):\n    if root is None:\n        return 0\n    return root['val'] + tree_sum_rec(root['left']) + tree_sum_rec(root['right'])\n"),
            _impl("dfs_stack", "def tree_sum_stack(root):\n    if root is None:\n        return 0\n    total = 0\n    stack = [root]\n    while stack:\n        node = stack.pop()\n        total += node['val']\n        if node['left'] is not None:\n            stack.append(node['left'])\n        if node['right'] is not None:\n            stack.append(node['right'])\n    return total\n"),
            _impl("bfs_queue", "def tree_sum_bfs(root):\n    if root is None:\n        return 0\n    total = 0\n    queue = [root]\n    head = 0\n    while head < len(queue):\n        node = queue[head]\n        head += 1\n        total += node['val']\n        if node['left'] is not None:\n            queue.append(node['left'])\n        if node['right'] is not None:\n            queue.append(node['right'])\n    return total\n"),
        ),
        hard_negatives=(
            _hard("tree.leaf_value_sum", "recursive", "scope_difference", _case({"val": 10, "left": {"val": 2, "left": None, "right": None}, "right": None}, expected=12), "Sums only leaf values instead of all nodes.", "def tree_leaf_sum(root):\n    if root is None:\n        return 0\n    if root['left'] is None and root['right'] is None:\n        return root['val']\n    return tree_leaf_sum(root['left']) + tree_leaf_sum(root['right'])\n"),
            _hard("tree.max_node_value", "dfs_stack", "aggregation_semantics", _case({"val": 1, "left": {"val": 5, "left": None, "right": None}, "right": None}, expected=6), "Computes maximum node value instead of sum.", "def tree_max_val(root):\n    if root is None:\n        return 0\n    best = root['val']\n    stack = [root]\n    while stack:\n        node = stack.pop()\n        if node['val'] > best:\n            best = node['val']\n        if node['left'] is not None:\n            stack.append(node['left'])\n        if node['right'] is not None:\n            stack.append(node['right'])\n    return best\n"),
        ),
        cases=(
            _case(None, expected=0),
            _case({"val": 10, "left": {"val": 2, "left": None, "right": None}, "right": {"val": -3, "left": None, "right": None}}, expected=9),
        ),
    ),
    FamilyV2Spec(
        family_id="tree.preorder_values",
        domain="tree_traversal",
        semantic_task="tree.preorder_values",
        contract=ContractSpec(
            domain_kind="binary_tree_dict",
            input_contract="root is None or a finite binary tree dict with integer 'val'.",
            output_contract="Return list of node values in root-left-right preorder traversal.",
            assumptions="None returns [].",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("recursive_concat", "def preorder_rec_concat(root):\n    if root is None:\n        return []\n    return [root['val']] + preorder_rec_concat(root['left']) + preorder_rec_concat(root['right'])\n"),
            _impl("dfs_stack", "def preorder_stack(root):\n    if root is None:\n        return []\n    out = []\n    stack = [root]\n    while stack:\n        node = stack.pop()\n        out.append(node['val'])\n        if node['right'] is not None:\n            stack.append(node['right'])\n        if node['left'] is not None:\n            stack.append(node['left'])\n    return out\n"),
            _impl("recursive_accumulator", "def preorder_rec_acc(root):\n    out = []\n    def walk(node):\n        if node is None:\n            return\n        out.append(node['val'])\n        walk(node['left'])\n        walk(node['right'])\n    walk(root)\n    return out\n"),
        ),
        hard_negatives=(
            _hard("tree.inorder_values", "recursive_concat", "traversal_order", _case({"val": 1, "left": {"val": 2, "left": None, "right": None}, "right": {"val": 3, "left": None, "right": None}}, expected=[1, 2, 3]), "Performs left-root-right inorder traversal instead of preorder.", "def inorder_rec_concat(root):\n    if root is None:\n        return []\n    return inorder_rec_concat(root['left']) + [root['val']] + inorder_rec_concat(root['right'])\n"),
            _hard("tree.postorder_values", "recursive_concat", "traversal_order", _case({"val": 1, "left": {"val": 2, "left": None, "right": None}, "right": {"val": 3, "left": None, "right": None}}, expected=[1, 2, 3]), "Performs left-right-root postorder traversal instead of preorder.", "def postorder_rec_concat(root):\n    if root is None:\n        return []\n    return postorder_rec_concat(root['left']) + postorder_rec_concat(root['right']) + [root['val']]\n"),
        ),
        cases=(
            _case(None, expected=[]),
            _case({"val": 1, "left": {"val": 2, "left": None, "right": None}, "right": {"val": 3, "left": None, "right": None}}, expected=[1, 2, 3]),
        ),
    ),
    FamilyV2Spec(
        family_id="tree.leaf_count",
        domain="tree_traversal",
        semantic_task="tree.leaf_count",
        contract=ContractSpec(
            domain_kind="binary_tree_dict",
            input_contract="root is None or a finite binary tree dict.",
            output_contract="Return integer count of leaf nodes (nodes with both left and right equal to None).",
            assumptions="None has 0 leaves; single node has 1 leaf.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("recursive", "def leaf_count_rec(root):\n    if root is None:\n        return 0\n    if root['left'] is None and root['right'] is None:\n        return 1\n    return leaf_count_rec(root['left']) + leaf_count_rec(root['right'])\n"),
            _impl("dfs_stack", "def leaf_count_stack(root):\n    if root is None:\n        return 0\n    leaves = 0\n    stack = [root]\n    while stack:\n        node = stack.pop()\n        if node['left'] is None and node['right'] is None:\n            leaves += 1\n        else:\n            if node['left'] is not None:\n                stack.append(node['left'])\n            if node['right'] is not None:\n                stack.append(node['right'])\n    return leaves\n"),
            _impl("bfs_queue", "def leaf_count_bfs(root):\n    if root is None:\n        return 0\n    leaves = 0\n    queue = [root]\n    head = 0\n    while head < len(queue):\n        node = queue[head]\n        head += 1\n        left = node['left']\n        right = node['right']\n        if left is None and right is None:\n            leaves += 1\n        if left is not None:\n            queue.append(left)\n        if right is not None:\n            queue.append(right)\n    return leaves\n"),
        ),
        hard_negatives=(
            _hard("tree.internal_node_count", "recursive", "complementary_predicate", _case({"val": 1, "left": {"val": 2, "left": None, "right": None}, "right": {"val": 3, "left": None, "right": None}}, expected=2), "Counts internal non-leaf nodes instead of leaves.", "def internal_node_count_rec(root):\n    if root is None or (root['left'] is None and root['right'] is None):\n        return 0\n    return 1 + internal_node_count_rec(root['left']) + internal_node_count_rec(root['right'])\n"),
            _hard("tree.half_leaf_or_bug", "recursive", "boolean_operator", _case({"val": 1, "left": {"val": 2, "left": None, "right": None}, "right": None}, expected=1), "Uses OR instead of AND so nodes with one missing child are counted as leaves.", "def leaf_count_or_bug(root):\n    if root is None:\n        return 0\n    here = 1 if (root['left'] is None or root['right'] is None) else 0\n    return here + leaf_count_or_bug(root['left']) + leaf_count_or_bug(root['right'])\n"),
        ),
        cases=(
            _case(None, expected=0),
            _case({"val": 1, "left": None, "right": None}, expected=1),
            _case({"val": 1, "left": {"val": 2, "left": None, "right": None}, "right": {"val": 3, "left": None, "right": None}}, expected=2),
        ),
    ),

    # =========================================================================
    # 19. ENCODING AND DECODING (5 new families; 1 finite-domain)
    # =========================================================================
    FamilyV2Spec(
        family_id="enc.run_length_encode_str",
        domain="encoding_and_decoding",
        semantic_task="enc.run_length_encode_str",
        contract=ContractSpec(
            domain_kind="alpha_string",
            input_contract="text is a finite ASCII alphabetic string.",
            output_contract="Return list of [char, run_length] pairs for each maximal consecutive run; '' returns [].",
            assumptions="Case-sensitive character runs.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("explicit_for_run_tracker", "def rle_encode_for(text):\n    if not text:\n        return []\n    out = []\n    cur = text[0]\n    cnt = 1\n    for ch in text[1:]:\n        if ch == cur:\n            cnt += 1\n        else:\n            out.append([cur, cnt])\n            cur = ch\n            cnt = 1\n    out.append([cur, cnt])\n    return out\n"),
            _impl("while_two_pointers", "def rle_encode_while(text):\n    out = []\n    i = 0\n    n = len(text)\n    while i < n:\n        j = i + 1\n        while j < n and text[j] == text[i]:\n            j += 1\n        out.append([text[i], j - i])\n        i = j\n    return out\n"),
            _impl("mutable_tail_increment", "def rle_encode_tail(text):\n    out = []\n    for ch in text:\n        if out and out[-1][0] == ch:\n            out[-1][1] += 1\n        else:\n            out.append([ch, 1])\n    return out\n"),
        ),
        hard_negatives=(
            _hard("enc.rle_count_first", "mutable_tail_increment", "element_order", _case("aab", expected=[["a", 2], ["b", 1]]), "Stores [count, char] instead of [char, count].", "def rle_count_first(text):\n    out = []\n    for ch in text:\n        if out and out[-1][1] == ch:\n            out[-1][0] += 1\n        else:\n            out.append([1, ch])\n    return out\n"),
            _hard("enc.global_char_counts_list", "dict_get_counter", "run_structure_loss", _case("aba", expected=[["a", 1], ["b", 1], ["a", 1]]), "Aggregates global counts instead of consecutive runs.", "def global_counts_pairs(text):\n    counts = {}\n    for ch in text:\n        counts[ch] = counts.get(ch, 0) + 1\n    return [[k, v] for k, v in counts.items()]\n"),
        ),
        cases=(_case("aaabbc", expected=[["a", 3], ["b", 2], ["c", 1]]), _case("aba", expected=[["a", 1], ["b", 1], ["a", 1]]), _case("", expected=[])),
    ),
    FamilyV2Spec(
        family_id="enc.nibble_to_hex_char",
        domain="encoding_and_decoding",
        semantic_task="enc.nibble_to_hex_char",
        contract=ContractSpec(
            domain_kind="finite_nibble_0_to_15",
            input_contract="n is an integer in 0..15.",
            output_contract="Return lowercase single hexadecimal character '0'..'9' or 'a'..'f'.",
            assumptions="Finite 16-element domain.",
            exception_contract="Raise ValueError if n not in 0..15.",
            is_finite_domain=True,
            finite_domain_inputs=_NIBBLES,
        ),
        implementations=(
            _impl("string_indexing", "def nibble_to_hex_index(n):\n    if n < 0 or n > 15:\n        raise ValueError('nibble out of range')\n    return '0123456789abcdef'[n]\n"),
            _impl("ascii_chr_arithmetic", "def nibble_to_hex_chr(n):\n    if n < 0 or n > 15:\n        raise ValueError('nibble out of range')\n    if n < 10:\n        return chr(48 + n)\n    return chr(87 + n)\n"),
            _impl("hash_table_lookup", "def nibble_to_hex_dict(n):\n    table = {0: '0', 1: '1', 2: '2', 3: '3', 4: '4', 5: '5', 6: '6', 7: '7', 8: '8', 9: '9', 10: 'a', 11: 'b', 12: 'c', 13: 'd', 14: 'e', 15: 'f'}\n    if n not in table:\n        raise ValueError('nibble out of range')\n    return table[n]\n"),
        ),
        hard_negatives=(
            _hard("enc.nibble_to_upper_hex", "string_indexing", "case_sensitivity", _case(10, expected="a"), "Returns uppercase 'A'..'F' instead of lowercase.", "def nibble_to_hex_upper(n):\n    if n < 0 or n > 15:\n        raise ValueError('nibble out of range')\n    return '0123456789ABCDEF'[n]\n"),
            _hard("enc.nibble_to_decimal_str", "builtin_str", "base_mismatch", _case(10, expected="a"), "Returns base-10 string '10' instead of hex 'a'.", "def nibble_to_dec_str(n):\n    if n < 0 or n > 15:\n        raise ValueError('nibble out of range')\n    return str(n)\n"),
        ),
        cases=(_case(0, expected="0"), _case(9, expected="9"), _case(10, expected="a"), _case(15, expected="f")),
    ),
    FamilyV2Spec(
        family_id="enc.binary_str_to_int",
        domain="encoding_and_decoding",
        semantic_task="enc.binary_str_to_int",
        contract=ContractSpec(
            domain_kind="binary_string",
            input_contract="bits is a non-empty string containing only '0' and '1'.",
            output_contract="Return unsigned non-negative integer value of bits.",
            assumptions="Most significant bit is leftmost.",
            exception_contract="Raise ValueError if empty or containing characters other than '0'/'1'.",
        ),
        implementations=(
            _impl("builtin_base_int", "def bin_str_builtin(bits):\n    if not bits or any(c not in '01' for c in bits):\n        raise ValueError('invalid binary string')\n    return int(bits, 2)\n"),
            _impl("horner_shift_loop", "def bin_str_horner(bits):\n    if not bits:\n        raise ValueError('invalid binary string')\n    val = 0\n    for c in bits:\n        if c == '0':\n            val = val * 2\n        elif c == '1':\n            val = val * 2 + 1\n        else:\n            raise ValueError('invalid binary string')\n    return val\n"),
            _impl("positional_power_sum", "def bin_str_powers(bits):\n    if not bits or any(c not in '01' for c in bits):\n        raise ValueError('invalid binary string')\n    total = 0\n    for idx, ch in enumerate(reversed(bits)):\n        if ch == '1':\n            total += 1 << idx\n    return total\n"),
        ),
        hard_negatives=(
            _hard("enc.binary_str_lsb_first", "positional_power_sum", "endianness_reversal", _case("10", expected=2), "Interprets bits in little-endian (LSB-first) order.", "def bin_str_lsb_first(bits):\n    if not bits or any(c not in '01' for c in bits):\n        raise ValueError('invalid binary string')\n    return sum((1 << idx) for idx, ch in enumerate(bits) if ch == '1')\n"),
            _hard("enc.binary_str_popcount", "builtin_count", "return_meaning", _case("101", expected=5), "Counts '1' bits (Hamming weight) instead of decoding integer.", "def bin_str_popcount(bits):\n    if not bits or any(c not in '01' for c in bits):\n        raise ValueError('invalid binary string')\n    return bits.count('1')\n"),
        ),
        cases=(_case("0", expected=0), _case("101", expected=5), _case("10", expected=2), _case("", exception="ValueError"), _case("102", exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="enc.caesar_shift_lower",
        domain="encoding_and_decoding",
        semantic_task="enc.caesar_shift_lower",
        contract=ContractSpec(
            domain_kind="string_and_int",
            input_contract="text is a Python string and shift is an integer.",
            output_contract="Shift ASCII lowercase letters 'a'..'z' forward by shift modulo 26; leave all other characters unchanged.",
            assumptions="Negative shifts rotate backward modulo 26.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("ascii_ord_modulo", "def caesar_lower_ord(text, shift):\n    out = []\n    s = shift % 26\n    for ch in text:\n        if 'a' <= ch <= 'z':\n            out.append(chr(97 + (ord(ch) - 97 + s) % 26))\n        else:\n            out.append(ch)\n    return ''.join(out)\n"),
            _impl("alphabet_lookup_table", "def caesar_lower_table(text, shift):\n    alpha = 'abcdefghijklmnopqrstuvwxyz'\n    s = shift % 26\n    shifted = alpha[s:] + alpha[:s]\n    mapping = dict(zip(alpha, shifted))\n    return ''.join(mapping.get(ch, ch) for ch in text)\n"),
            _impl("while_loop_index", "def caesar_lower_while(text, shift):\n    alpha = 'abcdefghijklmnopqrstuvwxyz'\n    s = shift % 26\n    out = []\n    i = 0\n    while i < len(text):\n        pos = alpha.find(text[i])\n        if pos >= 0:\n            out.append(alpha[(pos + s) % 26])\n        else:\n            out.append(text[i])\n        i += 1\n    return ''.join(out)\n"),
        ),
        hard_negatives=(
            _hard("enc.caesar_shift_backward", "ascii_ord_modulo", "direction_reversal", _case("abc", 1, expected="bcd"), "Shifts backward (-shift) instead of forward (+shift).", "def caesar_lower_backward(text, shift):\n    out = []\n    s = (-shift) % 26\n    for ch in text:\n        if 'a' <= ch <= 'z':\n            out.append(chr(97 + (ord(ch) - 97 + s) % 26))\n        else:\n            out.append(ch)\n    return ''.join(out)\n"),
            _hard("enc.caesar_shift_both_cases", "ascii_ord_modulo", "case_scope", _case("Ab", 1, expected="Ac"), "Shifts uppercase letters in addition to lowercase letters.", "def caesar_both_cases(text, shift):\n    out = []\n    s = shift % 26\n    for ch in text:\n        if 'a' <= ch <= 'z':\n            out.append(chr(97 + (ord(ch) - 97 + s) % 26))\n        elif 'A' <= ch <= 'Z':\n            out.append(chr(65 + (ord(ch) - 65 + s) % 26))\n        else:\n            out.append(ch)\n    return ''.join(out)\n"),
        ),
        cases=(_case("abc xyz!", 2, expected="cde zab!"), _case("Ab", 1, expected="Ac"), _case("abc", -1, expected="zab")),
    ),
    FamilyV2Spec(
        family_id="enc.int_to_binary_str",
        domain="encoding_and_decoding",
        semantic_task="enc.int_to_binary_str",
        contract=ContractSpec(
            domain_kind="nonneg_int",
            input_contract="n is a non-negative integer.",
            output_contract="Return canonical base-2 string without '0b' prefix ('0' for 0).",
            assumptions="Exact unsigned binary representation.",
            exception_contract="Raise ValueError for negative n.",
        ),
        implementations=(
            _impl("builtin_bin_slice", "def int_to_bin_builtin(n):\n    if n < 0:\n        raise ValueError('negative n')\n    return bin(n)[2:]\n"),
            _impl("division_remainder_while", "def int_to_bin_while(n):\n    if n < 0:\n        raise ValueError('negative n')\n    if n == 0:\n        return '0'\n    bits = []\n    cur = n\n    while cur > 0:\n        cur, rem = divmod(cur, 2)\n        bits.append('1' if rem else '0')\n    bits.reverse()\n    return ''.join(bits)\n"),
            _impl("recursive", "def int_to_bin_rec(n):\n    if n < 0:\n        raise ValueError('negative n')\n    if n < 2:\n        return str(n)\n    return int_to_bin_rec(n // 2) + str(n % 2)\n"),
        ),
        hard_negatives=(
            _hard("enc.int_to_bin_with_prefix", "builtin_bin", "format_prefix", _case(5, expected="101"), "Includes '0b' prefix in output string.", "def int_to_bin_prefixed(n):\n    if n < 0:\n        raise ValueError('negative n')\n    return bin(n)\n"),
            _hard("enc.int_to_bin_reversed", "division_remainder_while", "endianness_reversal", _case(6, expected="110"), "Forgets to reverse remainders, producing LSB-first bits.", "def int_to_bin_lsb(n):\n    if n < 0:\n        raise ValueError('negative n')\n    if n == 0:\n        return '0'\n    bits = []\n    cur = n\n    while cur > 0:\n        bits.append(str(cur % 2))\n        cur //= 2\n    return ''.join(bits)\n"),
        ),
        cases=(_case(0, expected="0"), _case(5, expected="101"), _case(6, expected="110"), _case(-1, exception="ValueError")),
    ),

    # =========================================================================
    # 20. UTILITY ALGORITHMS (6 new families; 2 finite-domain)
    # =========================================================================
    FamilyV2Spec(
        family_id="util.score_to_letter_grade",
        domain="utility_algorithms",
        semantic_task="util.score_to_letter_grade",
        contract=ContractSpec(
            domain_kind="finite_score_0_to_100",
            input_contract="score is an integer in 0..100.",
            output_contract="Return 'A' (>=90), 'B' (80..89), 'C' (70..79), 'D' (60..69), or 'F' (<60).",
            assumptions="Finite 101-element domain.",
            exception_contract="Raise ValueError if score < 0 or score > 100.",
            is_finite_domain=True,
            finite_domain_inputs=_SCORES_0_100,
        ),
        implementations=(
            _impl("threshold_branches", "def score_grade_branches(score):\n    if score < 0 or score > 100:\n        raise ValueError('score out of range')\n    if score >= 90:\n        return 'A'\n    if score >= 80:\n        return 'B'\n    if score >= 70:\n        return 'C'\n    if score >= 60:\n        return 'D'\n    return 'F'\n"),
            _impl("cutoff_table_scan", "def score_grade_table(score):\n    if score < 0 or score > 100:\n        raise ValueError('score out of range')\n    for cutoff, letter in ((90, 'A'), (80, 'B'), (70, 'C'), (60, 'D')):\n        if score >= cutoff:\n            return letter\n    return 'F'\n"),
            _impl("decade_bucket_lookup", "def score_grade_bucket(score):\n    if score < 0 or score > 100:\n        raise ValueError('score out of range')\n    buckets = ('F', 'F', 'F', 'F', 'F', 'F', 'D', 'C', 'B', 'A', 'A')\n    return buckets[score // 10]\n"),
            _impl("ascending_range_check", "def score_grade_ascending(score):\n    if score < 0 or score > 100:\n        raise ValueError('score out of range')\n    if score < 60:\n        return 'F'\n    if score < 70:\n        return 'D'\n    if score < 80:\n        return 'C'\n    if score < 90:\n        return 'B'\n    return 'A'\n"),
        ),
        hard_negatives=(
            _hard("util.score_grade_strict_gt", "threshold_branches", "boundary_condition", _case(90, expected="A"), "Uses strict > instead of >= on grade cutoffs.", "def score_grade_strict(score):\n    if score < 0 or score > 100:\n        raise ValueError('score out of range')\n    if score > 90:\n        return 'A'\n    if score > 80:\n        return 'B'\n    if score > 70:\n        return 'C'\n    if score > 60:\n        return 'D'\n    return 'F'\n"),
            _hard("util.score_pass_fail", "threshold_branches", "granularity_difference", _case(95, expected="A"), "Returns 'PASS'/'FAIL' instead of letter grade A..F.", "def score_pass_fail(score):\n    if score < 0 or score > 100:\n        raise ValueError('score out of range')\n    return 'PASS' if score >= 60 else 'FAIL'\n"),
        ),
        cases=(_case(100, expected="A"), _case(90, expected="A"), _case(89, expected="B"), _case(60, expected="D"), _case(59, expected="F")),
    ),
    FamilyV2Spec(
        family_id="util.digit_to_english_word",
        domain="utility_algorithms",
        semantic_task="util.digit_to_english_word",
        contract=ContractSpec(
            domain_kind="finite_digit_0_to_9",
            input_contract="d is an integer in 0..9.",
            output_contract="Return lowercase English word ('zero'..'nine').",
            assumptions="Finite 10-element domain.",
            exception_contract="Raise ValueError if d not in 0..9.",
            is_finite_domain=True,
            finite_domain_inputs=_DIGITS_0_9,
        ),
        implementations=(
            _impl("tuple_indexing", "def digit_word_tuple(d):\n    if d < 0 or d > 9:\n        raise ValueError('invalid digit')\n    return ('zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine')[d]\n"),
            _impl("hash_table_lookup", "def digit_word_dict(d):\n    words = {0: 'zero', 1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine'}\n    if d not in words:\n        raise ValueError('invalid digit')\n    return words[d]\n"),
            _impl("split_string_lookup", "def digit_word_split(d):\n    if d < 0 or d > 9:\n        raise ValueError('invalid digit')\n    return 'zero one two three four five six seven eight nine'.split()[d]\n"),
        ),
        hard_negatives=(
            _hard("util.digit_word_capitalized", "tuple_indexing", "case_sensitivity", _case(0, expected="zero"), "Returns capitalized words instead of lowercase.", "def digit_word_title(d):\n    if d < 0 or d > 9:\n        raise ValueError('invalid digit')\n    return ('Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine')[d]\n"),
            _hard("util.digit_word_one_indexed", "tuple_indexing", "off_by_one", _case(0, expected="zero"), "Shifts lookup index by 1 modulo 10.", "def digit_word_shifted(d):\n    if d < 0 or d > 9:\n        raise ValueError('invalid digit')\n    return ('one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'zero')[d]\n"),
        ),
        cases=(_case(0, expected="zero"), _case(4, expected="four"), _case(9, expected="nine")),
    ),
    FamilyV2Spec(
        family_id="util.chunk_list_fixed",
        domain="utility_algorithms",
        semantic_task="util.chunk_list_fixed",
        contract=ContractSpec(
            domain_kind="int_list_and_pos_int",
            input_contract="values is a finite list of integers and size is a positive integer.",
            output_contract="Partition values into consecutive chunks of length size (final chunk may be shorter); [] returns [].",
            assumptions="Input list is not mutated.",
            exception_contract="Raise ValueError if size <= 0.",
        ),
        implementations=(
            _impl("range_slice_comprehension", "def chunk_list_slice(values, size):\n    if size <= 0:\n        raise ValueError('size must be positive')\n    return [values[i:i + size] for i in range(0, len(values), size)]\n"),
            _impl("while_loop_slicing", "def chunk_list_while(values, size):\n    if size <= 0:\n        raise ValueError('size must be positive')\n    chunks = []\n    idx = 0\n    while idx < len(values):\n        chunks.append(values[idx:idx + size])\n        idx += size\n    return chunks\n"),
            _impl("accumulator_for_loop", "def chunk_list_for(values, size):\n    if size <= 0:\n        raise ValueError('size must be positive')\n    chunks = []\n    cur = []\n    for v in values:\n        cur.append(v)\n        if len(cur) == size:\n            chunks.append(cur)\n            cur = []\n    if cur:\n        chunks.append(cur)\n    return chunks\n"),
        ),
        hard_negatives=(
            _hard("util.chunk_list_drop_remainder", "range_slice_comprehension", "boundary_condition", _case([1, 2, 3, 4, 5], 2, expected=[[1, 2], [3, 4], [5]]), "Drops trailing incomplete chunk.", "def chunk_list_full_only(values, size):\n    if size <= 0:\n        raise ValueError('size must be positive')\n    return [values[i:i + size] for i in range(0, len(values) - size + 1, size)]\n"),
            _hard("util.sliding_windows_list", "range_slice_comprehension", "stride_difference", _case([1, 2, 3, 4], 2, expected=[[1, 2], [3, 4]]), "Produces overlapping windows of stride 1 instead of disjoint chunks.", "def sliding_windows_stride_one(values, size):\n    if size <= 0:\n        raise ValueError('size must be positive')\n    return [values[i:i + size] for i in range(len(values) - size + 1)]\n"),
        ),
        cases=(_case([1, 2, 3, 4, 5], 2, expected=[[1, 2], [3, 4], [5]]), _case([], 3, expected=[]), _case([1, 2], 0, exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="util.safe_nested_dict_get",
        domain="utility_algorithms",
        semantic_task="util.safe_nested_dict_get",
        contract=ContractSpec(
            domain_kind="nested_dict_and_path",
            input_contract="data is a nested dict with string keys, path is a finite list of string keys, default is a scalar fallback.",
            output_contract="Walk path through nested dicts returning final value, or default if any key is missing or intermediate is not a dict.",
            assumptions="Empty path returns data.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("explicit_for_isinstance", "def nested_get_for(data, path, default):\n    cur = data\n    for key in path:\n        if not isinstance(cur, dict) or key not in cur:\n            return default\n        cur = cur[key]\n    return cur\n"),
            _impl("while_loop_index", "def nested_get_while(data, path, default):\n    cur = data\n    i = 0\n    while i < len(path):\n        if type(cur) is not dict or path[i] not in cur:\n            return default\n        cur = cur[path[i]]\n        i += 1\n    return cur\n"),
            _impl("recursive", "def nested_get_rec(data, path, default):\n    if not path:\n        return data\n    if not isinstance(data, dict) or path[0] not in data:\n        return default\n    return nested_get_rec(data[path[0]], path[1:], default)\n"),
        ),
        hard_negatives=(
            _hard("util.nested_get_falsy_bug", "explicit_for_loop", "falsy_value_bug", _case({"a": {"b": 0}}, ["a", "b"], -1, expected=0), "Treats stored value 0 as missing and returns default.", "def nested_get_falsy_bug(data, path, default):\n    cur = data\n    for key in path:\n        if not isinstance(cur, dict):\n            return default\n        cur = cur.get(key)\n        if not cur:\n            return default\n    return cur\n"),
            _hard("util.nested_get_top_level_only", "builtin_get", "depth_limit", _case({"a": {"b": 2}}, ["a", "b"], -1, expected=2), "Looks up only the first key in path.", "def nested_get_first_key(data, path, default):\n    if not path:\n        return data\n    return data.get(path[0], default) if isinstance(data, dict) else default\n"),
        ),
        cases=(_case({"a": {"b": 0}}, ["a", "b"], -1, expected=0), _case({"a": 5}, ["a", "b"], -1, expected=-1), _case({"a": 1}, [], -1, expected={"a": 1})),
    ),
    FamilyV2Spec(
        family_id="util.rle_decode_pairs",
        domain="encoding_and_decoding",
        semantic_task="util.rle_decode_pairs",
        contract=ContractSpec(
            domain_kind="rle_pair_list",
            input_contract="pairs is a finite list of [char, count] pairs where char is a string and count >= 0 is an integer.",
            output_contract="Return reconstructed string concatenating char repeated count times.",
            assumptions="Zero-count pairs contribute ''.",
            exception_contract="Raise ValueError if any count < 0.",
        ),
        implementations=(
            _impl("generator_join", "def rle_decode_gen(pairs):\n    for _, cnt in pairs:\n        if cnt < 0:\n            raise ValueError('negative count')\n    return ''.join(ch * cnt for ch, cnt in pairs)\n"),
            _impl("explicit_for_append", "def rle_decode_for(pairs):\n    out = []\n    for pair in pairs:\n        ch, cnt = pair[0], pair[1]\n        if cnt < 0:\n            raise ValueError('negative count')\n        for _ in range(cnt):\n            out.append(ch)\n    return ''.join(out)\n"),
            _impl("while_loop_repeat", "def rle_decode_while(pairs):\n    res = ''\n    i = 0\n    while i < len(pairs):\n        ch, cnt = pairs[i][0], pairs[i][1]\n        if cnt < 0:\n            raise ValueError('negative count')\n        res += ch * cnt\n        i += 1\n    return res\n"),
        ),
        hard_negatives=(
            _hard("util.rle_decode_ignore_counts", "generator_join", "count_ignored", _case([["a", 3], ["b", 2]], expected="aaabb"), "Concatenates each character once ignoring counts.", "def rle_decode_once(pairs):\n    for _, cnt in pairs:\n        if cnt < 0:\n            raise ValueError('negative count')\n    return ''.join(ch for ch, cnt in pairs if cnt > 0)\n"),
            _hard("util.rle_decode_total_length", "generator_expression", "return_type", _case([["a", 3], ["b", 2]], expected="aaabb"), "Returns decoded length instead of decoded string.", "def rle_decoded_length(pairs):\n    for _, cnt in pairs:\n        if cnt < 0:\n            raise ValueError('negative count')\n    return sum(len(ch) * cnt for ch, cnt in pairs)\n"),
        ),
        cases=(_case([["a", 3], ["b", 0], ["c", 2]], expected="aaacc"), _case([], expected=""), _case([["a", -1]], exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="util.sign_integer",
        domain="utility_algorithms",
        semantic_task="util.sign_integer",
        contract=ContractSpec(
            domain_kind="single_int",
            input_contract="x is a Python integer.",
            output_contract="Return -1 if x < 0, 0 if x == 0, and 1 if x > 0.",
            assumptions="Exact three-way integer signum.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("threshold_branches", "def sign_int_branches(x):\n    if x < 0:\n        return -1\n    if x > 0:\n        return 1\n    return 0\n"),
            _impl("boolean_subtraction", "def sign_int_bool_diff(x):\n    return int(x > 0) - int(x < 0)\n"),
            _impl("abs_division", "def sign_int_abs_div(x):\n    return 0 if x == 0 else x // abs(x)\n"),
        ),
        hard_negatives=(
            _hard("util.sign_nonneg_zero_is_one", "threshold_branches", "boundary_condition", _case(0, expected=0), "Returns 1 for 0 instead of 0.", "def sign_zero_as_pos(x):\n    return -1 if x < 0 else 1\n"),
            _hard("util.abs_integer", "builtin_abs", "return_meaning", _case(-5, expected=-1), "Returns absolute magnitude instead of sign.", "def abs_int_value(x):\n    return -x if x < 0 else x\n"),
        ),
        cases=(_case(-7, expected=-1), _case(0, expected=0), _case(5, expected=1)),
    ),
)
