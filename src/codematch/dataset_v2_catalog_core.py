"""Controlled synthetic Dataset v2 catalog — Core Domains 1 to 10.

Every function in this module is explicitly tagged ``controlled_synthetic``
with verified local provenance, explicit input/output/exception/mutation
contracts, genuine algorithmic diversity, and worker-verifiable counterexamples
for hard negatives.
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
    "origin_module": "codematch.dataset_v2_catalog_core",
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


CORE_FAMILIES: tuple[FamilyV2Spec, ...] = (
    # =========================================================================
    # 1. NUMERICAL OPERATIONS (4 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="numeric.product_values",
        domain="numerical_operations",
        semantic_task="numeric.product_values",
        contract=ContractSpec(
            domain_kind="int_list",
            input_contract="values is a finite list of Python integers.",
            output_contract="Return the arithmetic product; empty list returns 1.",
            assumptions="Exact integer multiplication applies.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("explicit_for_loop", "def product_values_for(values):\n    if not values:\n        return 1\n    acc = 1\n    for num in values:\n        acc *= num\n    return acc\n"),
            _impl("while_loop_index", "def product_values_while(values):\n    acc = 1\n    idx = 0\n    while idx < len(values):\n        acc = acc * values[idx]\n        idx += 1\n    return acc\n"),
            _impl("recursive", "def product_values_recursive(values):\n    if not values:\n        return 1\n    return values[0] * product_values_recursive(values[1:])\n"),
            _impl("divide_and_conquer", "def product_values_divconq(values):\n    n = len(values)\n    if n == 0:\n        return 1\n    if n == 1:\n        return values[0]\n    mid = n // 2\n    return product_values_divconq(values[:mid]) * product_values_divconq(values[mid:])\n"),
        ),
        hard_negatives=(
            _hard("numeric.product_empty_zero", "explicit_for_loop", "boundary_condition", _case([], expected=1), "Returns 0 instead of 1 for empty list.", "def product_values_empty_zero(values):\n    if not values:\n        return 0\n    acc = 1\n    for num in values:\n        acc *= num\n    return acc\n"),
            _hard("numeric.product_nonzero_only", "explicit_for_loop", "predicate_filter", _case([2, 0, 3], expected=0), "Skips zero elements instead of multiplying by zero.", "def product_nonzero_values(values):\n    acc = 1\n    for num in values:\n        if num != 0:\n            acc *= num\n    return acc\n"),
        ),
        cases=(_case([2, 3, 4], expected=24), _case([], expected=1), _case([5, 0, 2], expected=0), _case([-2, 3], expected=-6)),
    ),
    FamilyV2Spec(
        family_id="numeric.dot_product",
        domain="numerical_operations",
        semantic_task="numeric.dot_product",
        contract=ContractSpec(
            domain_kind="two_equal_int_lists",
            input_contract="left and right are finite lists of integers of equal length.",
            output_contract="Return sum of elementwise products; empty lists return 0.",
            assumptions="Lists have equal length.",
            exception_contract="Raise ValueError if lengths differ.",
        ),
        implementations=(
            _impl("zip_generator_sum", "def dot_product_zip(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    return sum(a * b for a, b in zip(left, right))\n"),
            _impl("explicit_for_index", "def dot_product_for(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    total = 0\n    for i in range(len(left)):\n        total += left[i] * right[i]\n    return total\n"),
            _impl("while_loop_index", "def dot_product_while(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    total = 0\n    i = 0\n    while i < len(left):\n        total += left[i] * right[i]\n        i += 1\n    return total\n"),
            _impl("functional_map", "def dot_product_map(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    return sum(map(lambda pair: pair[0] * pair[1], zip(left, right)))\n"),
        ),
        hard_negatives=(
            _hard("numeric.sum_of_elementwise_sums", "zip_generator_sum", "operator_difference", _case([2, 3], [4, 5], expected=23), "Adds elementwise pairs instead of multiplying.", "def dot_product_wrong_op(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    return sum(a + b for a, b in zip(left, right))\n"),
            _hard("numeric.dot_product_abs", "zip_generator_sum", "input_transformation", _case([-2, 3], [4, 1], expected=-5), "Takes absolute value of products.", "def dot_product_abs_terms(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    return sum(abs(a * b) for a, b in zip(left, right))\n"),
        ),
        cases=(_case([1, 2, 3], [4, 5, 6], expected=32), _case([], [], expected=0), _case([-2, 3], [4, 1], expected=-5), _case([1], [1, 2], exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="numeric.integer_power",
        domain="numerical_operations",
        semantic_task="numeric.integer_power",
        contract=ContractSpec(
            domain_kind="int_and_nonneg_int",
            input_contract="base is an integer and exp is a non-negative integer.",
            output_contract="Return base raised to exp with 0**0 == 1.",
            assumptions="Exact integer arithmetic.",
            exception_contract="Raise ValueError for negative exp.",
        ),
        implementations=(
            _impl("builtin_power", "def int_power_builtin(base, exp):\n    if exp < 0:\n        raise ValueError('negative exponent')\n    return pow(base, exp)\n"),
            _impl("explicit_for_loop", "def int_power_for(base, exp):\n    if exp < 0:\n        raise ValueError('negative exponent')\n    result = 1\n    for _ in range(exp):\n        result *= base\n    return result\n"),
            _impl("binary_exponentiation", "def int_power_fast_exp(base, exp):\n    if exp < 0:\n        raise ValueError('negative exponent')\n    result = 1\n    factor = base\n    power = exp\n    while power > 0:\n        if power % 2 == 1:\n            result *= factor\n        factor *= factor\n        power //= 2\n    return result\n"),
            _impl("recursive", "def int_power_recursive(base, exp):\n    if exp < 0:\n        raise ValueError('negative exponent')\n    if exp == 0:\n        return 1\n    half = int_power_recursive(base, exp // 2)\n    if exp % 2 == 0:\n        return half * half\n    return half * half * base\n"),
        ),
        hard_negatives=(
            _hard("numeric.integer_multiply", "explicit_for_loop", "operator_difference", _case(2, 4, expected=16), "Multiplies base by exp instead of exponentiation.", "def int_power_multiply(base, exp):\n    if exp < 0:\n        raise ValueError('negative exponent')\n    return base * exp\n"),
            _hard("numeric.integer_power_off_by_one", "explicit_for_loop", "off_by_one", _case(2, 3, expected=8), "Multiplies one fewer time than exp.", "def int_power_off_by_one(base, exp):\n    if exp < 0:\n        raise ValueError('negative exponent')\n    if exp == 0:\n        return 1\n    result = 1\n    for _ in range(exp - 1):\n        result *= base\n    return result\n"),
        ),
        cases=(_case(2, 5, expected=32), _case(0, 0, expected=1), _case(-3, 3, expected=-27), _case(2, -1, exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="numeric.digital_root",
        domain="numerical_operations",
        semantic_task="numeric.digital_root",
        contract=ContractSpec(
            domain_kind="nonneg_int",
            input_contract="n is a non-negative integer.",
            output_contract="Return the repeated digit sum until a single base-10 digit remains.",
            assumptions="Base-10 decimal digits.",
            exception_contract="Raise ValueError for negative n.",
        ),
        implementations=(
            _impl("while_digit_reduction", "def digital_root_while(n):\n    if n < 0:\n        raise ValueError('negative n')\n    cur = n\n    while cur >= 10:\n        total = 0\n        while cur > 0:\n            total += cur % 10\n            cur //= 10\n        cur = total\n    return cur\n"),
            _impl("recursive_string_digits", "def digital_root_recursive(n):\n    if n < 0:\n        raise ValueError('negative n')\n    if n < 10:\n        return n\n    return digital_root_recursive(sum(int(ch) for ch in str(n)))\n"),
            _impl("closed_form_modulo", "def digital_root_formula(n):\n    if n < 0:\n        raise ValueError('negative n')\n    if n == 0:\n        return 0\n    return 1 + (n - 1) % 9\n"),
        ),
        hard_negatives=(
            _hard("numeric.single_pass_digit_sum", "generator_expression", "incomplete_reduction", _case(99, expected=9), "Sums digits once without repeating to a single digit.", "def digit_sum_once(n):\n    if n < 0:\n        raise ValueError('negative n')\n    return sum(int(ch) for ch in str(n))\n"),
            _hard("numeric.mod_nine_zero_bug", "closed_form_modulo", "boundary_condition", _case(9, expected=9), "Returns 0 instead of 9 for non-zero multiples of 9.", "def digital_root_mod_nine(n):\n    if n < 0:\n        raise ValueError('negative n')\n    return n % 9\n"),
        ),
        cases=(_case(0, expected=0), _case(9, expected=9), _case(38, expected=2), _case(999, expected=9), _case(-1, exception="ValueError")),
    ),

    # =========================================================================
    # 2. SEARCHING (4 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="search.binary_search_index",
        domain="searching",
        semantic_task="search.binary_search_index",
        contract=ContractSpec(
            domain_kind="sorted_unique_int_list_and_int",
            input_contract="values is a strictly ascending finite list of integers and target is an integer.",
            output_contract="Return index of target in values, or -1 if absent.",
            assumptions="Strict ascending order guarantees unique matching index.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("binary_search_iterative", "def binary_search_iterative(values, target):\n    lo = 0\n    hi = len(values) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if values[mid] == target:\n            return mid\n        if values[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return -1\n"),
            _impl("binary_search_recursive", "def binary_search_recursive(values, target):\n    def helper(lo, hi):\n        if lo > hi:\n            return -1\n        mid = (lo + hi) // 2\n        if values[mid] == target:\n            return mid\n        if values[mid] < target:\n            return helper(mid + 1, hi)\n        return helper(lo, mid - 1)\n    return helper(0, len(values) - 1)\n"),
            _impl("early_stop_linear_scan", "def binary_search_early_linear(values, target):\n    for idx, val in enumerate(values):\n        if val == target:\n            return idx\n        if val > target:\n            return -1\n    return -1\n"),
            _impl("half_open_bisect", "def binary_search_half_open(values, target):\n    lo = 0\n    hi = len(values)\n    while lo < hi:\n        mid = lo + (hi - lo) // 2\n        if values[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid\n    if lo < len(values) and values[lo] == target:\n        return lo\n    return -1\n"),
        ),
        hard_negatives=(
            _hard("search.binary_search_buggy_bound", "binary_search_iterative", "off_by_one", _case([1, 3, 5], 5, expected=2), "Uses lo < hi with inclusive hi and misses the final element.", "def binary_search_misses_last(values, target):\n    lo = 0\n    hi = len(values) - 1\n    while lo < hi:\n        mid = (lo + hi) // 2\n        if values[mid] == target:\n            return mid\n        if values[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return -1\n"),
            _hard("search.binary_search_one_based", "binary_search_iterative", "indexing_convention", _case([1, 3, 5], 1, expected=0), "Returns 1-based index instead of 0-based index when found.", "def binary_search_one_based(values, target):\n    lo = 0\n    hi = len(values) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if values[mid] == target:\n            return mid + 1\n        if values[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return -1\n"),
        ),
        cases=(_case([1, 3, 5, 8], 5, expected=2), _case([1, 3, 5, 8], 8, expected=3), _case([1, 3, 5], 4, expected=-1), _case([], 1, expected=-1)),
    ),
    FamilyV2Spec(
        family_id="search.find_all_indices",
        domain="searching",
        semantic_task="search.find_all_indices",
        contract=ContractSpec(
            domain_kind="int_list_and_int",
            input_contract="values is a finite list of integers and target is an integer.",
            output_contract="Return ascending list of all indices where values[i] == target.",
            assumptions="Returns empty list if absent.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("enumerate_comprehension", "def find_all_indices_comp(values, target):\n    return [i for i, v in enumerate(values) if v == target]\n"),
            _impl("explicit_for_loop", "def find_all_indices_for(values, target):\n    hits = []\n    for i in range(len(values)):\n        if values[i] == target:\n            hits.append(i)\n    return hits\n"),
            _impl("while_loop_index", "def find_all_indices_while(values, target):\n    hits = []\n    pos = 0\n    while pos < len(values):\n        if values[pos] == target:\n            hits.append(pos)\n        pos += 1\n    return hits\n"),
            _impl("functional_filter", "def find_all_indices_filter(values, target):\n    return list(filter(lambda idx: values[idx] == target, range(len(values))))\n"),
        ),
        hard_negatives=(
            _hard("search.find_all_indices_reverse", "explicit_for_loop", "ordering", _case([2, 1, 2], 2, expected=[0, 2]), "Collects matching indices in descending order.", "def find_all_indices_descending(values, target):\n    hits = []\n    for i in range(len(values) - 1, -1, -1):\n        if values[i] == target:\n            hits.append(i)\n    return hits\n"),
            _hard("search.find_nonmatching_indices", "enumerate_comprehension", "predicate_operator", _case([2, 1, 2], 2, expected=[0, 2]), "Returns indices that do not match target.", "def find_nonmatching_indices(values, target):\n    return [i for i, v in enumerate(values) if v != target]\n"),
        ),
        cases=(_case([2, 1, 2, 3, 2], 2, expected=[0, 2, 4]), _case([1, 2], 9, expected=[]), _case([], 0, expected=[])),
    ),
    FamilyV2Spec(
        family_id="search.lower_bound_index",
        domain="searching",
        semantic_task="search.lower_bound_index",
        contract=ContractSpec(
            domain_kind="sorted_int_list_and_int",
            input_contract="values is a non-decreasing finite list of integers and target is an integer.",
            output_contract="Return first index i where values[i] >= target, or len(values) if all are smaller.",
            assumptions="Non-decreasing order may contain duplicates.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("binary_search_half_open", "def lower_bound_bisect(values, target):\n    lo = 0\n    hi = len(values)\n    while lo < hi:\n        mid = (lo + hi) // 2\n        if values[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid\n    return lo\n"),
            _impl("linear_early_exit", "def lower_bound_linear(values, target):\n    for idx, val in enumerate(values):\n        if val >= target:\n            return idx\n    return len(values)\n"),
            _impl("generator_count_smaller", "def lower_bound_count(values, target):\n    return sum(1 for val in values if val < target)\n"),
            _impl("recursive_bisect", "def lower_bound_recursive(values, target):\n    def solve(lo, hi):\n        if lo == hi:\n            return lo\n        mid = (lo + hi) // 2\n        if values[mid] < target:\n            return solve(mid + 1, hi)\n        return solve(lo, mid)\n    return solve(0, len(values))\n"),
        ),
        hard_negatives=(
            _hard("search.upper_bound_index", "binary_search_half_open", "boundary_condition", _case([1, 2, 2, 4], 2, expected=1), "Computes upper bound (> target) instead of lower bound (>= target).", "def upper_bound_bisect(values, target):\n    lo = 0\n    hi = len(values)\n    while lo < hi:\n        mid = (lo + hi) // 2\n        if values[mid] <= target:\n            lo = mid + 1\n        else:\n            hi = mid\n    return lo\n"),
            _hard("search.lower_bound_clamped", "linear_early_exit", "boundary_condition", _case([1, 2], 5, expected=2), "Returns -1 instead of len(values) when all elements are smaller.", "def lower_bound_minus_one(values, target):\n    for idx, val in enumerate(values):\n        if val >= target:\n            return idx\n    return -1\n"),
        ),
        cases=(_case([1, 2, 2, 4], 2, expected=1), _case([1, 2, 4], 5, expected=3), _case([1, 2, 4], 0, expected=0), _case([], 3, expected=0)),
    ),
    FamilyV2Spec(
        family_id="search.second_largest_distinct",
        domain="searching",
        semantic_task="search.second_largest_distinct",
        contract=ContractSpec(
            domain_kind="int_list_two_distinct",
            input_contract="values is a finite list of integers containing at least two distinct values.",
            output_contract="Return the second largest distinct integer.",
            assumptions="Duplicates of the maximum do not count as second largest.",
            exception_contract="Raise ValueError when fewer than two distinct values exist.",
        ),
        implementations=(
            _impl("single_pass_two_vars", "def second_largest_single_pass(values):\n    first = None\n    second = None\n    for v in values:\n        if first is None or v > first:\n            if first != v:\n                second = first\n            first = v\n        elif v != first and (second is None or v > second):\n            second = v\n    if second is None:\n        raise ValueError('fewer than two distinct values')\n    return second\n"),
            _impl("set_and_sort", "def second_largest_sorted_set(values):\n    uniq = sorted(set(values))\n    if len(uniq) < 2:\n        raise ValueError('fewer than two distinct values')\n    return uniq[-2]\n"),
            _impl("two_pass_max", "def second_largest_two_pass(values):\n    if not values:\n        raise ValueError('fewer than two distinct values')\n    top = max(values)\n    rest = [v for v in values if v < top]\n    if not rest:\n        raise ValueError('fewer than two distinct values')\n    return max(rest)\n"),
        ),
        hard_negatives=(
            _hard("search.second_largest_with_duplicates", "sorting_based", "duplicate_handling", _case([5, 5, 2], expected=2), "Does not deduplicate before selecting index -2.", "def second_largest_allow_dup(values):\n    if len(values) < 2:\n        raise ValueError('too short')\n    return sorted(values)[-2]\n"),
            _hard("search.second_smallest_distinct", "set_and_sort", "ordering_direction", _case([1, 2, 4, 9], expected=4), "Selects second smallest distinct value instead of second largest.", "def second_smallest_distinct(values):\n    uniq = sorted(set(values))\n    if len(uniq) < 2:\n        raise ValueError('fewer than two distinct values')\n    return uniq[1]\n"),
        ),
        cases=(_case([5, 5, 2, 4], expected=4), _case([-1, -5, -3], expected=-3), _case([7, 7], exception="ValueError"), _case([], exception="ValueError")),
    ),

    # =========================================================================
    # 3. SORTING (4 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="sorting.is_sorted_nondecreasing",
        domain="sorting",
        semantic_task="sorting.is_sorted_nondecreasing",
        contract=ContractSpec(
            domain_kind="int_list",
            input_contract="values is a finite list of integers.",
            output_contract="Return True iff values[i] <= values[i + 1] for all adjacent pairs.",
            assumptions="Empty and single-element lists are sorted.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("zip_all_predicate", "def is_sorted_zip(values):\n    return all(a <= b for a, b in zip(values, values[1:]))\n"),
            _impl("explicit_for_index", "def is_sorted_for(values):\n    for i in range(len(values) - 1):\n        if values[i] > values[i + 1]:\n            return False\n    return True\n"),
            _impl("while_loop_index", "def is_sorted_while(values):\n    i = 1\n    while i < len(values):\n        if values[i - 1] > values[i]:\n            return False\n        i += 1\n    return True\n"),
            _impl("builtin_sorting_compare", "def is_sorted_compare(values):\n    return values == sorted(values)\n"),
        ),
        hard_negatives=(
            _hard("sorting.is_strictly_increasing", "zip_all_predicate", "boundary_condition", _case([1, 2, 2, 3], expected=True), "Rejects adjacent equal values.", "def is_strictly_increasing(values):\n    return all(a < b for a, b in zip(values, values[1:]))\n"),
            _hard("sorting.is_sorted_nonincreasing", "zip_all_predicate", "ordering_direction", _case([1, 2, 3], expected=True), "Checks descending order instead of ascending.", "def is_sorted_descending(values):\n    return all(a >= b for a, b in zip(values, values[1:]))\n"),
        ),
        cases=(_case([1, 2, 2, 5], expected=True), _case([3, 1, 2], expected=False), _case([], expected=True), _case([4], expected=True)),
    ),
    FamilyV2Spec(
        family_id="sorting.merge_sorted_lists",
        domain="sorting",
        semantic_task="sorting.merge_sorted_lists",
        contract=ContractSpec(
            domain_kind="two_sorted_int_lists",
            input_contract="left and right are non-decreasing finite lists of integers.",
            output_contract="Return a new non-decreasing list containing all elements from left and right with multiplicity preserved.",
            assumptions="Inputs remain unchanged.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("two_pointer", "def merge_sorted_two_pointer(left, right):\n    merged = []\n    i = 0\n    j = 0\n    while i < len(left) and j < len(right):\n        if left[i] <= right[j]:\n            merged.append(left[i])\n            i += 1\n        else:\n            merged.append(right[j])\n            j += 1\n    merged.extend(left[i:])\n    merged.extend(right[j:])\n    return merged\n"),
            _impl("builtin_sorting", "def merge_sorted_builtin(left, right):\n    return sorted(left + right)\n"),
            _impl("recursive", "def merge_sorted_recursive(left, right):\n    if not left:\n        return list(right)\n    if not right:\n        return list(left)\n    if left[0] <= right[0]:\n        return [left[0]] + merge_sorted_recursive(left[1:], right)\n    return [right[0]] + merge_sorted_recursive(left, right[1:])\n"),
        ),
        hard_negatives=(
            _hard("sorting.merge_sorted_dedup", "set_and_sort", "duplicate_handling", _case([1, 2], [2, 3], expected=[1, 2, 2, 3]), "Drops duplicate elements during merge.", "def merge_sorted_unique(left, right):\n    return sorted(set(left + right))\n"),
            _hard("sorting.merge_sorted_mutate_left", "inplace_sort", "side_effect", _case([2, 4], [1, 3], expected=[1, 2, 3, 4]), "Mutates left list in place before returning.", "def merge_sorted_in_place(left, right):\n    left.extend(right)\n    left.sort()\n    return left\n", mutation_contract="Mutates left argument in place."),
        ),
        cases=(_case([1, 3, 5], [2, 3, 6], expected=[1, 2, 3, 3, 5, 6]), _case([], [1, 2], expected=[1, 2]), _case([], [], expected=[])),
    ),
    FamilyV2Spec(
        family_id="sorting.k_smallest_values",
        domain="sorting",
        semantic_task="sorting.k_smallest_values",
        contract=ContractSpec(
            domain_kind="int_list_and_nonneg_int",
            input_contract="values is a finite list of integers and k is a non-negative integer.",
            output_contract="Return the k smallest elements in ascending order (all elements if k >= len(values)).",
            assumptions="Duplicates are preserved; inputs are not mutated.",
            exception_contract="Raise ValueError for negative k.",
        ),
        implementations=(
            _impl("builtin_sorting_slice", "def k_smallest_sorted(values, k):\n    if k < 0:\n        raise ValueError('negative k')\n    return sorted(values)[:k]\n"),
            _impl("selection_passes", "def k_smallest_selection(values, k):\n    if k < 0:\n        raise ValueError('negative k')\n    pool = list(values)\n    result = []\n    limit = min(k, len(pool))\n    for _ in range(limit):\n        best_idx = 0\n        for j in range(1, len(pool)):\n            if pool[j] < pool[best_idx]:\n                best_idx = j\n        result.append(pool.pop(best_idx))\n    return result\n"),
            _impl("bounded_insertion", "def k_smallest_insertion(values, k):\n    if k < 0:\n        raise ValueError('negative k')\n    if k == 0:\n        return []\n    kept = []\n    for v in values:\n        idx = 0\n        while idx < len(kept) and kept[idx] <= v:\n            idx += 1\n        kept.insert(idx, v)\n        if len(kept) > k:\n            kept.pop()\n    return kept\n"),
        ),
        hard_negatives=(
            _hard("sorting.k_largest_values", "builtin_sorting_slice", "ordering_direction", _case([4, 1, 3, 2], 2, expected=[1, 2]), "Returns k largest values instead of k smallest.", "def k_largest_sorted(values, k):\n    if k < 0:\n        raise ValueError('negative k')\n    return sorted(values, reverse=True)[:k]\n"),
            _hard("sorting.k_smallest_unique", "set_and_sort", "duplicate_handling", _case([1, 1, 2, 3], 2, expected=[1, 1]), "Deduplicates before taking k smallest.", "def k_smallest_unique(values, k):\n    if k < 0:\n        raise ValueError('negative k')\n    return sorted(set(values))[:k]\n"),
        ),
        cases=(_case([4, 1, 3, 1, 2], 3, expected=[1, 1, 2]), _case([3, 1], 0, expected=[]), _case([3, 1], 5, expected=[1, 3]), _case([1], -1, exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="sorting.sort_by_abs_then_value",
        domain="sorting",
        semantic_task="sorting.sort_by_abs_then_value",
        contract=ContractSpec(
            domain_kind="int_list",
            input_contract="values is a finite list of integers.",
            output_contract="Return a new list sorted by abs(x) ascending, breaking ties by x ascending (negative before positive).",
            assumptions="Input is not mutated.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("key_tuple_sorted", "def sort_abs_key(values):\n    return sorted(values, key=lambda x: (abs(x), x))\n"),
            _impl("insertion_custom_comparator", "def sort_abs_insertion(values):\n    out = []\n    for x in values:\n        pos = 0\n        while pos < len(out) and (abs(out[pos]), out[pos]) <= (abs(x), x):\n            pos += 1\n        out.insert(pos, x)\n    return out\n"),
            _impl("two_pass_stable_sort", "def sort_abs_two_pass(values):\n    by_val = sorted(values)\n    return sorted(by_val, key=abs)\n"),
        ),
        hard_negatives=(
            _hard("sorting.sort_by_abs_only", "builtin_sorting", "tie_breaking", _case([2, -2, 1], expected=[1, -2, 2]), "Preserves input tie order instead of placing negative before positive.", "def sort_abs_unstable_tie(values):\n    return sorted(values, key=abs)\n"),
            _hard("sorting.sort_by_abs_descending", "key_tuple_sorted", "ordering_direction", _case([-3, 1, -2], expected=[1, -2, -3]), "Sorts largest absolute value first.", "def sort_abs_descending(values):\n    return sorted(values, key=lambda x: (-abs(x), x))\n"),
        ),
        cases=(_case([2, -2, 1, -1, 0], expected=[0, -1, 1, -2, 2]), _case([], expected=[]), _case([-5, 3, -3], expected=[-3, 3, -5])),
    ),

    # =========================================================================
    # 4. STRING PROCESSING (4 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="string.is_anagram_exact",
        domain="string_processing",
        semantic_task="string.is_anagram_exact",
        contract=ContractSpec(
            domain_kind="two_strings",
            input_contract="left and right are Python strings.",
            output_contract="Return True iff left and right have identical exact character multiplicities.",
            assumptions="Case and whitespace are significant.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("sorting_compare", "def is_anagram_sorted(left, right):\n    return sorted(left) == sorted(right)\n"),
            _impl("single_balance_dict", "def is_anagram_balance(left, right):\n    if len(left) != len(right):\n        return False\n    counts = {}\n    for ch in left:\n        counts[ch] = counts.get(ch, 0) + 1\n    for ch in right:\n        if ch not in counts:\n            return False\n        counts[ch] -= 1\n        if counts[ch] < 0:\n            return False\n    return True\n"),
            _impl("two_freq_dicts", "def is_anagram_two_dicts(left, right):\n    if len(left) != len(right):\n        return False\n    d1 = {}\n    d2 = {}\n    for ch in left:\n        d1[ch] = d1.get(ch, 0) + 1\n    for ch in right:\n        d2[ch] = d2.get(ch, 0) + 1\n    return d1 == d2\n"),
        ),
        hard_negatives=(
            _hard("string.same_character_set", "set_equality", "multiplicity_loss", _case("aab", "abb", expected=False), "Compares unique character sets and ignores counts.", "def same_unique_chars(left, right):\n    return set(left) == set(right)\n"),
            _hard("string.is_anagram_case_insensitive", "sorting_compare", "case_sensitivity", _case("Ab", "ab", expected=False), "Lowercases inputs despite exact case contract.", "def is_anagram_lower(left, right):\n    return sorted(left.lower()) == sorted(right.lower())\n"),
        ),
        cases=(_case("listen", "silent", expected=True), _case("aab", "abb", expected=False), _case("Ab", "ab", expected=False), _case("", "", expected=True)),
    ),
    FamilyV2Spec(
        family_id="string.count_vowels_ascii",
        domain="string_processing",
        semantic_task="string.count_vowels_ascii",
        contract=ContractSpec(
            domain_kind="string",
            input_contract="text is a Python string.",
            output_contract="Return integer count of ASCII vowels in 'aeiouAEIOU'.",
            assumptions="Only standard 5 English vowels (both cases) are counted; 'y' is excluded.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("generator_expression", "def count_vowels_sum(text):\n    return sum(1 for ch in text if ch in 'aeiouAEIOU')\n"),
            _impl("explicit_for_loop", "def count_vowels_for(text):\n    vowels = set('aeiouAEIOU')\n    count = 0\n    for ch in text:\n        if ch in vowels:\n            count += 1\n    return count\n"),
            _impl("while_loop_index", "def count_vowels_while(text):\n    count = 0\n    idx = 0\n    while idx < len(text):\n        if text[idx].lower() in ('a', 'e', 'i', 'o', 'u'):\n            count += 1\n        idx += 1\n    return count\n"),
            _impl("functional_filter", "def count_vowels_filter(text):\n    return len(list(filter(lambda ch: ch in 'aeiouAEIOU', text)))\n"),
        ),
        hard_negatives=(
            _hard("string.count_lowercase_vowels", "generator_expression", "case_sensitivity", _case("AEIOU", expected=5), "Counts only lowercase vowels.", "def count_vowels_lowercase_only(text):\n    return sum(1 for ch in text if ch in 'aeiou')\n"),
            _hard("string.count_distinct_vowels", "hash_set_cardinality", "multiplicity_loss", _case("aaa", expected=3), "Counts unique vowel characters instead of total occurrences.", "def count_unique_vowels(text):\n    return len({ch.lower() for ch in text if ch in 'aeiouAEIOU'})\n"),
        ),
        cases=(_case("Hello World", expected=3), _case("AEIOU", expected=5), _case("rhythm", expected=0), _case("", expected=0)),
    ),
    FamilyV2Spec(
        family_id="string.longest_common_prefix",
        domain="string_processing",
        semantic_task="string.longest_common_prefix",
        contract=ContractSpec(
            domain_kind="string_list",
            input_contract="words is a finite list of Python strings.",
            output_contract="Return the longest prefix shared by all strings; empty list returns ''.",
            assumptions="Exact character comparison.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("zip_column_scan", "def lcp_zip_scan(words):\n    if not words:\n        return ''\n    chars = []\n    for group in zip(*words):\n        if len(set(group)) == 1:\n            chars.append(group[0])\n        else:\n            break\n    return ''.join(chars)\n"),
            _impl("horizontal_prefix_shrink", "def lcp_horizontal(words):\n    if not words:\n        return ''\n    prefix = words[0]\n    for word in words[1:]:\n        while not word.startswith(prefix):\n            prefix = prefix[:-1]\n            if not prefix:\n                return ''\n    return prefix\n"),
            _impl("min_max_lexicographic", "def lcp_min_max(words):\n    if not words:\n        return ''\n    first = min(words)\n    last = max(words)\n    idx = 0\n    limit = min(len(first), len(last))\n    while idx < limit and first[idx] == last[idx]:\n        idx += 1\n    return first[:idx]\n"),
        ),
        hard_negatives=(
            _hard("string.longest_common_prefix_length", "zip_column_scan", "return_type", _case(["flower", "flow"], expected="flow"), "Returns prefix length instead of prefix string.", "def lcp_length_only(words):\n    if not words:\n        return 0\n    count = 0\n    for group in zip(*words):\n        if len(set(group)) == 1:\n            count += 1\n        else:\n            break\n    return count\n"),
            _hard("string.longest_common_suffix", "zip_column_scan", "direction_reversal", _case(["flower", "flow"], expected="flow"), "Computes longest common suffix instead of prefix.", "def lcsuffix_zip(words):\n    if not words:\n        return ''\n    rev = [w[::-1] for w in words]\n    chars = []\n    for group in zip(*rev):\n        if len(set(group)) == 1:\n            chars.append(group[0])\n        else:\n            break\n    return ''.join(reversed(chars))\n"),
        ),
        cases=(_case(["flower", "flow", "flight"], expected="fl"), _case(["dog", "racecar"], expected=""), _case([], expected=""), _case(["solo"], expected="solo")),
    ),
    FamilyV2Spec(
        family_id="string.compress_adjacent_duplicates",
        domain="string_processing",
        semantic_task="string.compress_adjacent_duplicates",
        contract=ContractSpec(
            domain_kind="string",
            input_contract="text is a Python string.",
            output_contract="Collapse every consecutive run of identical characters into a single occurrence.",
            assumptions="Non-adjacent duplicates are preserved.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("explicit_for_prev", "def dedup_adjacent_for(text):\n    if not text:\n        return ''\n    out = [text[0]]\n    for ch in text[1:]:\n        if ch != out[-1]:\n            out.append(ch)\n    return ''.join(out)\n"),
            _impl("while_loop_index", "def dedup_adjacent_while(text):\n    out = []\n    i = 0\n    while i < len(text):\n        out.append(text[i])\n        j = i + 1\n        while j < len(text) and text[j] == text[i]:\n            j += 1\n        i = j\n    return ''.join(out)\n"),
            _impl("index_comprehension", "def dedup_adjacent_comp(text):\n    return ''.join(ch for i, ch in enumerate(text) if i == 0 or ch != text[i - 1])\n"),
        ),
        hard_negatives=(
            _hard("string.remove_all_duplicate_chars", "dict_fromkeys_dedup", "scope_difference", _case("ababa", expected="ababa"), "Removes non-adjacent duplicates globally.", "def dedup_global_chars(text):\n    return ''.join(dict.fromkeys(text))\n"),
            _hard("string.remove_adjacent_pairs_stack", "stack_iterative", "algorithm_semantics", _case("aa", expected="a"), "Cancels adjacent duplicate pairs completely instead of keeping one.", "def cancel_adjacent_pairs(text):\n    stack = []\n    for ch in text:\n        if stack and stack[-1] == ch:\n            stack.pop()\n        else:\n            stack.append(ch)\n    return ''.join(stack)\n"),
        ),
        cases=(_case("aaabbbcca", expected="abca"), _case("ababa", expected="ababa"), _case("", expected=""), _case("xxxx", expected="x")),
    ),

    # =========================================================================
    # 5. LIST MANIPULATION (4 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="list.rotate_right",
        domain="list_manipulation",
        semantic_task="list.rotate_right",
        contract=ContractSpec(
            domain_kind="int_list_and_nonneg_int",
            input_contract="values is a finite list of integers and k is a non-negative integer.",
            output_contract="Return a new list rotated right by k positions (modulo len(values)); empty list returns [].",
            assumptions="Input list is not mutated.",
            exception_contract="Raise ValueError for negative k.",
        ),
        implementations=(
            _impl("slice_concatenation", "def rotate_right_slice(values, k):\n    if k < 0:\n        raise ValueError('negative k')\n    if not values:\n        return []\n    shift = k % len(values)\n    if shift == 0:\n        return list(values)\n    return values[-shift:] + values[:-shift]\n"),
            _impl("modulo_index_mapping", "def rotate_right_modulo(values, k):\n    if k < 0:\n        raise ValueError('negative k')\n    n = len(values)\n    if n == 0:\n        return []\n    shift = k % n\n    return [values[(i - shift) % n] for i in range(n)]\n"),
            _impl("three_reversals", "def rotate_right_reversals(values, k):\n    if k < 0:\n        raise ValueError('negative k')\n    out = list(values)\n    n = len(out)\n    if n == 0:\n        return out\n    shift = k % n\n    out.reverse()\n    out[:shift] = reversed(out[:shift])\n    out[shift:] = reversed(out[shift:])\n    return out\n"),
        ),
        hard_negatives=(
            _hard("list.rotate_left", "slice_concatenation", "direction_reversal", _case([1, 2, 3, 4], 1, expected=[4, 1, 2, 3]), "Rotates left instead of right.", "def rotate_left_slice(values, k):\n    if k < 0:\n        raise ValueError('negative k')\n    if not values:\n        return []\n    shift = k % len(values)\n    return values[shift:] + values[:shift]\n"),
            _hard("list.rotate_right_in_place", "slice_concatenation", "side_effect", _case([1, 2, 3], 1, expected=[3, 1, 2]), "Mutates caller list in place.", "def rotate_right_inplace(values, k):\n    if k < 0:\n        raise ValueError('negative k')\n    if not values:\n        return values\n    shift = k % len(values)\n    for _ in range(shift):\n        values.insert(0, values.pop())\n    return values\n", mutation_contract="Mutates values list in place."),
        ),
        cases=(_case([1, 2, 3, 4], 1, expected=[4, 1, 2, 3]), _case([1, 2, 3], 5, expected=[2, 3, 1]), _case([], 3, expected=[]), _case([1, 2], -1, exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="list.interleave_equal_lists",
        domain="list_manipulation",
        semantic_task="list.interleave_equal_lists",
        contract=ContractSpec(
            domain_kind="two_equal_int_lists",
            input_contract="left and right are finite lists of integers with equal length.",
            output_contract="Return [left[0], right[0], left[1], right[1], ...].",
            assumptions="Inputs are not mutated.",
            exception_contract="Raise ValueError if lengths differ.",
        ),
        implementations=(
            _impl("zip_for_append", "def interleave_zip(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    out = []\n    for a, b in zip(left, right):\n        out.append(a)\n        out.append(b)\n    return out\n"),
            _impl("explicit_for_index", "def interleave_index(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    out = []\n    for i in range(len(left)):\n        out.extend([left[i], right[i]])\n    return out\n"),
            _impl("nested_comprehension", "def interleave_comp(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    return [item for pair in zip(left, right) for item in pair]\n"),
            _impl("while_loop_index", "def interleave_while(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    out = []\n    i = 0\n    while i < len(left):\n        out.append(left[i])\n        out.append(right[i])\n        i += 1\n    return out\n"),
        ),
        hard_negatives=(
            _hard("list.interleave_right_first", "zip_for_append", "ordering", _case([1, 2], [3, 4], expected=[1, 3, 2, 4]), "Places right element before left element.", "def interleave_right_first(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    out = []\n    for a, b in zip(left, right):\n        out.append(b)\n        out.append(a)\n    return out\n"),
            _hard("list.zip_tuples_list", "builtin_zip", "return_structure", _case([1, 2], [3, 4], expected=[1, 3, 2, 4]), "Returns list of pairs instead of flat interleaved list.", "def pair_lists_as_lists(left, right):\n    if len(left) != len(right):\n        raise ValueError('length mismatch')\n    return [[a, b] for a, b in zip(left, right)]\n"),
        ),
        cases=(_case([1, 2], [10, 20], expected=[1, 10, 2, 20]), _case([], [], expected=[]), _case([1], [1, 2], exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="list.remove_all_occurrences",
        domain="list_manipulation",
        semantic_task="list.remove_all_occurrences",
        contract=ContractSpec(
            domain_kind="int_list_and_int",
            input_contract="values is a finite list of integers and target is an integer.",
            output_contract="Return a new list with all elements equal to target removed, preserving relative order.",
            assumptions="Input list is not mutated.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("list_comprehension", "def remove_all_comp(values, target):\n    return [v for v in values if v != target]\n"),
            _impl("explicit_for_loop", "def remove_all_for(values, target):\n    out = []\n    for v in values:\n        if v != target:\n            out.append(v)\n    return out\n"),
            _impl("functional_filter", "def remove_all_filter(values, target):\n    return list(filter(lambda v: v != target, values))\n"),
            _impl("while_loop_index", "def remove_all_while(values, target):\n    out = []\n    i = 0\n    while i < len(values):\n        if values[i] != target:\n            out.append(values[i])\n        i += 1\n    return out\n"),
        ),
        hard_negatives=(
            _hard("list.remove_first_occurrence", "explicit_for_loop", "multiplicity_handling", _case([1, 2, 1], 1, expected=[2]), "Removes only the first occurrence of target.", "def remove_first_only(values, target):\n    out = list(values)\n    if target in out:\n        out.remove(target)\n    return out\n"),
            _hard("list.remove_all_in_place", "while_loop_mutate", "side_effect", _case([1, 2, 1], 1, expected=[2]), "Mutates caller list in place.", "def remove_all_inplace(values, target):\n    while target in values:\n        values.remove(target)\n    return values\n", mutation_contract="Mutates values list in place."),
        ),
        cases=(_case([1, 2, 1, 3], 1, expected=[2, 3]), _case([2, 3], 9, expected=[2, 3]), _case([], 1, expected=[])),
    ),
    FamilyV2Spec(
        family_id="list.split_at_value",
        domain="list_manipulation",
        semantic_task="list.split_at_value",
        contract=ContractSpec(
            domain_kind="int_list_and_int",
            input_contract="values is a finite list of integers and sep is an integer delimiter.",
            output_contract="Split values at every occurrence of sep into a list of sublists (preserving empty segments like str.split).",
            assumptions="Empty values returns [[]].",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("explicit_for_buckets", "def split_at_value_for(values, sep):\n    groups = [[]]\n    for item in values:\n        if item == sep:\n            groups.append([])\n        else:\n            groups[-1].append(item)\n    return groups\n"),
            _impl("while_index_slicing", "def split_at_value_slice(values, sep):\n    groups = []\n    start = 0\n    for idx, item in enumerate(values):\n        if item == sep:\n            groups.append(values[start:idx])\n            start = idx + 1\n    groups.append(values[start:])\n    return groups\n"),
            _impl("while_scan_segments", "def split_at_value_while(values, sep):\n    groups = []\n    cur = []\n    i = 0\n    while i < len(values):\n        if values[i] == sep:\n            groups.append(cur)\n            cur = []\n        else:\n            cur.append(values[i])\n        i += 1\n    groups.append(cur)\n    return groups\n"),
        ),
        hard_negatives=(
            _hard("list.split_at_value_drop_empty", "explicit_for_buckets", "boundary_condition", _case([0, 1, 0, 0, 2], 0, expected=[[], [1], [], [2]]), "Drops empty segments between adjacent delimiters.", "def split_at_value_nonempty(values, sep):\n    groups = []\n    cur = []\n    for item in values:\n        if item == sep:\n            if cur:\n                groups.append(cur)\n                cur = []\n        else:\n            cur.append(item)\n    if cur:\n        groups.append(cur)\n    return groups\n"),
            _hard("list.split_at_first_value", "index_slicing", "scope_difference", _case([1, 0, 2, 0, 3], 0, expected=[[1], [2], [3]]), "Splits only on the first occurrence of sep.", "def split_at_first_sep(values, sep):\n    for idx, item in enumerate(values):\n        if item == sep:\n            return [values[:idx], values[idx + 1:]]\n    return [list(values)]\n"),
        ),
        cases=(_case([1, 0, 2, 0, 3], 0, expected=[[1], [2], [3]]), _case([0, 1, 0, 0, 2], 0, expected=[[], [1], [], [2]]), _case([], 0, expected=[[]])),
    ),

    # =========================================================================
    # 6. DICTIONARY OPERATIONS (4 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="dict.invert_unique_mapping",
        domain="dictionary_operations",
        semantic_task="dict.invert_unique_mapping",
        contract=ContractSpec(
            domain_kind="str_str_dict_bijective",
            input_contract="mapping is a finite dict of string keys to unique string values.",
            output_contract="Return a new dict mapping each string value to its corresponding key.",
            assumptions="Duplicate values are rejected.",
            exception_contract="Raise ValueError if duplicate values exist.",
        ),
        implementations=(
            _impl("explicit_for_check", "def invert_unique_for(mapping):\n    out = {}\n    for k, v in mapping.items():\n        if v in out:\n            raise ValueError('duplicate value')\n        out[v] = k\n    return out\n"),
            _impl("set_cardinality_then_comp", "def invert_unique_comp(mapping):\n    if len(set(mapping.values())) != len(mapping):\n        raise ValueError('duplicate value')\n    return {v: k for k, v in mapping.items()}\n"),
            _impl("zip_values_keys", "def invert_unique_zip(mapping):\n    vals = list(mapping.values())\n    if len(set(vals)) != len(vals):\n        raise ValueError('duplicate value')\n    return dict(zip(vals, mapping.keys()))\n"),
        ),
        hard_negatives=(
            _hard("dict.invert_lossy_overwrite", "dict_comprehension", "exception_behavior", _case({"a": "x", "b": "x"}, exception="ValueError"), "Silently overwrites duplicate values instead of raising.", "def invert_overwrite(mapping):\n    return {v: k for k, v in mapping.items()}\n"),
            _hard("dict.invert_group_to_lists", "setdefault_loop", "return_type", _case({"a": "x", "b": "y"}, expected={"x": "a", "y": "b"}), "Maps values to lists of keys instead of scalar keys.", "def invert_to_lists(mapping):\n    out = {}\n    for k, v in mapping.items():\n        out.setdefault(v, []).append(k)\n    return out\n"),
        ),
        cases=(_case({"a": "x", "b": "y"}, expected={"x": "a", "y": "b"}), _case({}, expected={}), _case({"a": "x", "b": "x"}, exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="dict.sum_dict_values_by_key",
        domain="dictionary_operations",
        semantic_task="dict.sum_dict_values_by_key",
        contract=ContractSpec(
            domain_kind="two_str_int_dicts",
            input_contract="left and right are finite dicts mapping string keys to integer values.",
            output_contract="Return a new dict over the union of keys whose values are summed when present in both.",
            assumptions="Input dicts are not mutated.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("key_union_comprehension", "def sum_dicts_union_comp(left, right):\n    return {k: left.get(k, 0) + right.get(k, 0) for k in set(left) | set(right)}\n"),
            _impl("copy_and_accumulate", "def sum_dicts_copy_add(left, right):\n    out = dict(left)\n    for k, v in right.items():\n        out[k] = out.get(k, 0) + v\n    return out\n"),
            _impl("two_pass_accumulate", "def sum_dicts_two_pass(left, right):\n    out = {}\n    for source in (left, right):\n        for k, v in source.items():\n            if k in out:\n                out[k] += v\n            else:\n                out[k] = v\n    return out\n"),
        ),
        hard_negatives=(
            _hard("dict.sum_common_keys_only", "dict_comprehension", "scope_difference", _case({"a": 1, "b": 2}, {"b": 3, "c": 4}, expected={"a": 1, "b": 5, "c": 4}), "Sums only keys present in both dicts.", "def sum_dicts_intersection(left, right):\n    return {k: left[k] + right[k] for k in left if k in right}\n"),
            _hard("dict.subtract_dict_values", "key_union_comprehension", "operator_difference", _case({"a": 5}, {"a": 2}, expected={"a": 7}), "Subtracts right values from left values.", "def subtract_dicts_union(left, right):\n    return {k: left.get(k, 0) - right.get(k, 0) for k in set(left) | set(right)}\n"),
        ),
        cases=(_case({"a": 1, "b": 2}, {"b": 3, "c": 4}, expected={"a": 1, "b": 5, "c": 4}), _case({}, {}, expected={}), _case({"x": -1}, {"x": 1}, expected={"x": 0})),
    ),
    FamilyV2Spec(
        family_id="dict.filter_dict_min_value",
        domain="dictionary_operations",
        semantic_task="dict.filter_dict_min_value",
        contract=ContractSpec(
            domain_kind="str_int_dict_and_int",
            input_contract="mapping is a finite dict of string keys to integer values and threshold is an integer.",
            output_contract="Return a new dict keeping entries with value >= threshold.",
            assumptions="Boundary values equal to threshold are kept.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("dict_comprehension", "def filter_dict_min_comp(mapping, threshold):\n    return {k: v for k, v in mapping.items() if v >= threshold}\n"),
            _impl("explicit_for_loop", "def filter_dict_min_for(mapping, threshold):\n    out = {}\n    for k, v in mapping.items():\n        if v >= threshold:\n            out[k] = v\n    return out\n"),
            _impl("functional_filter", "def filter_dict_min_filter(mapping, threshold):\n    return dict(filter(lambda item: item[1] >= threshold, mapping.items()))\n"),
        ),
        hard_negatives=(
            _hard("dict.filter_dict_strictly_above", "dict_comprehension", "boundary_condition", _case({"a": 5, "b": 6}, 5, expected={"a": 5, "b": 6}), "Uses strict > instead of >= at threshold boundary.", "def filter_dict_gt(mapping, threshold):\n    return {k: v for k, v in mapping.items() if v > threshold}\n"),
            _hard("dict.filter_dict_keys_list", "list_comprehension", "return_type", _case({"a": 5, "b": 2}, 5, expected={"a": 5}), "Returns list of matching keys instead of filtered dict.", "def filter_dict_keys_only(mapping, threshold):\n    return [k for k, v in mapping.items() if v >= threshold]\n"),
        ),
        cases=(_case({"a": 5, "b": 2, "c": 7}, 5, expected={"a": 5, "c": 7}), _case({}, 0, expected={}), _case({"x": -1}, -1, expected={"x": -1})),
    ),
    FamilyV2Spec(
        family_id="dict.group_strings_by_first_char",
        domain="dictionary_operations",
        semantic_task="dict.group_strings_by_first_char",
        contract=ContractSpec(
            domain_kind="nonempty_string_list",
            input_contract="words is a finite list of non-empty strings.",
            output_contract="Return a dict mapping each first character to a list of strings starting with that character in original order.",
            assumptions="Duplicates are preserved in order; empty strings raise ValueError.",
            exception_contract="Raise ValueError if any string is empty.",
        ),
        implementations=(
            _impl("setdefault_loop", "def group_by_first_setdefault(words):\n    groups = {}\n    for word in words:\n        if not word:\n            raise ValueError('empty string')\n        groups.setdefault(word[0], []).append(word)\n    return groups\n"),
            _impl("explicit_branch_init", "def group_by_first_branch(words):\n    groups = {}\n    for word in words:\n        if not word:\n            raise ValueError('empty string')\n        head = word[0]\n        if head not in groups:\n            groups[head] = []\n        groups[head].append(word)\n    return groups\n"),
            _impl("unique_key_comprehension", "def group_by_first_comp(words):\n    if any(not w for w in words):\n        raise ValueError('empty string')\n    heads = dict.fromkeys(w[0] for w in words)\n    return {h: [w for w in words if w[0] == h] for h in heads}\n"),
        ),
        hard_negatives=(
            _hard("dict.count_strings_by_first_char", "dict_get_counter", "return_type", _case(["ant", "bat", "ape"], expected={"a": ["ant", "ape"], "b": ["bat"]}), "Counts strings per first character instead of grouping into lists.", "def count_by_first_char(words):\n    counts = {}\n    for word in words:\n        if not word:\n            raise ValueError('empty string')\n        head = word[0]\n        counts[head] = counts.get(head, 0) + 1\n    return counts\n"),
            _hard("dict.group_unique_strings_by_first_char", "setdefault_loop", "duplicate_handling", _case(["ant", "ant"], expected={"a": ["ant", "ant"]}), "Deduplicates strings inside each group.", "def group_unique_by_first_char(words):\n    groups = {}\n    for word in words:\n        if not word:\n            raise ValueError('empty string')\n        bucket = groups.setdefault(word[0], [])\n        if word not in bucket:\n            bucket.append(word)\n    return groups\n"),
        ),
        cases=(_case(["ant", "bat", "ape", "ant"], expected={"a": ["ant", "ape", "ant"], "b": ["bat"]}), _case([], expected={}), _case([""], exception="ValueError")),
    ),

    # =========================================================================
    # 7. SET OPERATIONS (4 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="set.symmetric_difference_sorted",
        domain="set_operations",
        semantic_task="set.symmetric_difference_sorted",
        contract=ContractSpec(
            domain_kind="two_int_lists",
            input_contract="left and right are finite lists of integers.",
            output_contract="Return sorted unique integers present in exactly one of left or right.",
            assumptions="Standard integer ordering.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("set_xor_operator", "def sym_diff_xor(left, right):\n    return sorted(set(left) ^ set(right))\n"),
            _impl("union_minus_intersection", "def sym_diff_union_minus(left, right):\n    a = set(left)\n    b = set(right)\n    return sorted((a | b) - (a & b))\n"),
            _impl("two_pass_exclusion", "def sym_diff_two_pass(left, right):\n    s_left = set(left)\n    s_right = set(right)\n    result = set()\n    for x in s_left:\n        if x not in s_right:\n            result.add(x)\n    for x in s_right:\n        if x not in s_left:\n            result.add(x)\n    return sorted(result)\n"),
        ),
        hard_negatives=(
            _hard("set.left_difference_sorted", "set_difference", "symmetry_loss", _case([1, 2], [2, 3], expected=[1, 3]), "Computes asymmetric left-minus-right difference.", "def left_diff_sorted(left, right):\n    return sorted(set(left) - set(right))\n"),
            _hard("set.intersection_sorted", "set_intersection", "set_operation", _case([1, 2], [2, 3], expected=[1, 3]), "Computes intersection instead of symmetric difference.", "def intersection_sorted_ints(left, right):\n    return sorted(set(left) & set(right))\n"),
        ),
        cases=(_case([1, 2, 2], [2, 3], expected=[1, 3]), _case([], [1, 1], expected=[1]), _case([1], [1], expected=[])),
    ),
    FamilyV2Spec(
        family_id="set.is_subset_list",
        domain="set_operations",
        semantic_task="set.is_subset_list",
        contract=ContractSpec(
            domain_kind="two_int_lists",
            input_contract="subset and superset are finite lists of integers.",
            output_contract="Return True iff every distinct element of subset appears in superset.",
            assumptions="Duplicates do not affect subset membership.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("set_issubset", "def is_subset_method(subset, superset):\n    return set(subset).issubset(set(superset))\n"),
            _impl("all_in_hash_set", "def is_subset_all(subset, superset):\n    allowed = set(superset)\n    return all(x in allowed for x in subset)\n"),
            _impl("for_early_exit", "def is_subset_for(subset, superset):\n    allowed = set(superset)\n    for x in subset:\n        if x not in allowed:\n            return False\n    return True\n"),
            _impl("difference_empty", "def is_subset_diff(subset, superset):\n    return len(set(subset) - set(superset)) == 0\n"),
        ),
        hard_negatives=(
            _hard("set.is_proper_subset", "set_comparison", "boundary_condition", _case([1, 2], [2, 1], expected=True), "Checks strict subset (<) and returns False for equal sets.", "def is_proper_subset_list(subset, superset):\n    return set(subset) < set(superset)\n"),
            _hard("set.has_any_overlap", "any_in_set", "quantifier_error", _case([1, 9], [1, 2], expected=False), "Uses existential any() instead of universal all().", "def has_any_overlap_list(subset, superset):\n    allowed = set(superset)\n    return any(x in allowed for x in subset)\n"),
        ),
        cases=(_case([1, 1, 2], [3, 2, 1], expected=True), _case([1, 4], [1, 2, 3], expected=False), _case([], [1], expected=True), _case([1], [], expected=False)),
    ),
    FamilyV2Spec(
        family_id="set.difference_preserve_order",
        domain="set_operations",
        semantic_task="set.difference_preserve_order",
        contract=ContractSpec(
            domain_kind="two_int_lists",
            input_contract="left and right are finite lists of integers.",
            output_contract="Return unique elements of left not in right, preserving first occurrence order in left.",
            assumptions="Duplicates in left are removed.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("hash_set_seen_for", "def diff_preserve_seen(left, right):\n    blocked = set(right)\n    seen = set()\n    out = []\n    for x in left:\n        if x not in blocked and x not in seen:\n            seen.add(x)\n            out.append(x)\n    return out\n"),
            _impl("dict_fromkeys_filter", "def diff_preserve_dict(left, right):\n    blocked = set(right)\n    return list(dict.fromkeys(x for x in left if x not in blocked))\n"),
            _impl("linear_membership_check", "def diff_preserve_linear(left, right):\n    out = []\n    for x in left:\n        if x not in right and x not in out:\n            out.append(x)\n    return out\n"),
        ),
        hard_negatives=(
            _hard("set.difference_keep_duplicates", "list_comprehension", "duplicate_handling", _case([3, 1, 3, 2], [2], expected=[3, 1]), "Keeps duplicate occurrences from left.", "def diff_keep_duplicates(left, right):\n    blocked = set(right)\n    return [x for x in left if x not in blocked]\n"),
            _hard("set.difference_reversed_order", "dict_fromkeys_filter", "ordering", _case([3, 1, 2], [2], expected=[3, 1]), "Reverses output order instead of preserving left order.", "def diff_reversed_order(left, right):\n    blocked = set(right)\n    return list(reversed(list(dict.fromkeys(x for x in left if x not in blocked))))\n"),
        ),
        cases=(_case([3, 1, 3, 2], [2], expected=[3, 1]), _case([], [1], expected=[]), _case([2, 1], [], expected=[2, 1])),
    ),
    FamilyV2Spec(
        family_id="set.jaccard_similarity_lists",
        domain="set_operations",
        semantic_task="set.jaccard_similarity_lists",
        contract=ContractSpec(
            domain_kind="two_int_lists",
            input_contract="left and right are finite lists of integers.",
            output_contract="Return float |set(left) & set(right)| / |set(left) | set(right)|; return 1.0 when both are empty.",
            assumptions="Python float division semantics.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("set_operator_ratio", "def jaccard_set_ops(left, right):\n    a = set(left)\n    b = set(right)\n    union = a | b\n    if not union:\n        return 1.0\n    return len(a & b) / len(union)\n"),
            _impl("explicit_membership_count", "def jaccard_loop_count(left, right):\n    a = set(left)\n    b = set(right)\n    if not a and not b:\n        return 1.0\n    inter = 0\n    for x in a:\n        if x in b:\n            inter += 1\n    union_size = len(a) + len(b) - inter\n    return inter / union_size\n"),
            _impl("dict_keys_union", "def jaccard_dict_keys(left, right):\n    a = dict.fromkeys(left)\n    b = dict.fromkeys(right)\n    if not a and not b:\n        return 1.0\n    inter = sum(1 for k in a if k in b)\n    union = len({**a, **b})\n    return inter / union\n"),
        ),
        hard_negatives=(
            _hard("set.dice_similarity_lists", "set_operator_ratio", "formula_difference", _case([1, 2], [2, 3], expected=1.0 / 3.0), "Computes Dice coefficient instead of Jaccard index.", "def dice_set_ops(left, right):\n    a = set(left)\n    b = set(right)\n    if not a and not b:\n        return 1.0\n    return (2 * len(a & b)) / (len(a) + len(b))\n"),
            _hard("set.jaccard_empty_zero", "set_operator_ratio", "boundary_condition", _case([], [], expected=1.0), "Returns 0.0 instead of 1.0 when both inputs are empty.", "def jaccard_empty_zero(left, right):\n    a = set(left)\n    b = set(right)\n    union = a | b\n    if not union:\n        return 0.0\n    return len(a & b) / len(union)\n"),
        ),
        cases=(_case([1, 2, 2], [2, 3], expected=1.0 / 3.0), _case([], [], expected=1.0), _case([1, 2], [3, 4], expected=0.0)),
    ),

    # =========================================================================
    # 8. FILTERING AND AGGREGATION (4 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="agg.running_prefix_sums",
        domain="filtering_and_aggregation",
        semantic_task="agg.running_prefix_sums",
        contract=ContractSpec(
            domain_kind="int_list",
            input_contract="values is a finite list of integers.",
            output_contract="Return list of cumulative sums where out[i] == sum(values[:i + 1]); [] returns [].",
            assumptions="Input is not mutated.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("for_accumulator", "def prefix_sums_for(values):\n    out = []\n    total = 0\n    for v in values:\n        total += v\n        out.append(total)\n    return out\n"),
            _impl("while_loop_index", "def prefix_sums_while(values):\n    out = []\n    total = 0\n    i = 0\n    while i < len(values):\n        total = total + values[i]\n        out.append(total)\n        i += 1\n    return out\n"),
            _impl("slice_comprehension", "def prefix_sums_slices(values):\n    return [sum(values[:i + 1]) for i in range(len(values))]\n"),
        ),
        hard_negatives=(
            _hard("agg.exclusive_prefix_sums", "for_accumulator", "off_by_one", _case([1, 2, 3], expected=[1, 3, 6]), "Computes exclusive prefix sums starting with 0.", "def exclusive_prefix_sums(values):\n    out = []\n    total = 0\n    for v in values:\n        out.append(total)\n        total += v\n    return out\n"),
            _hard("agg.suffix_sums", "for_accumulator", "direction_reversal", _case([1, 2, 3], expected=[1, 3, 6]), "Computes suffix sums from right to left.", "def suffix_sums_for(values):\n    out = [0] * len(values)\n    total = 0\n    for i in range(len(values) - 1, -1, -1):\n        total += values[i]\n        out[i] = total\n    return out\n"),
        ),
        cases=(_case([1, 2, 3], expected=[1, 3, 6]), _case([-2, 5, -1], expected=[-2, 3, 2]), _case([], expected=[])),
    ),
    FamilyV2Spec(
        family_id="agg.partition_even_odd",
        domain="filtering_and_aggregation",
        semantic_task="agg.partition_even_odd",
        contract=ContractSpec(
            domain_kind="int_list",
            input_contract="values is a finite list of integers.",
            output_contract="Return [evens, odds] preserving original relative order in each sublist.",
            assumptions="Python modulo semantics apply to negative numbers.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("single_pass_for", "def partition_even_odd_for(values):\n    evens = []\n    odds = []\n    for v in values:\n        if v % 2 == 0:\n            evens.append(v)\n        else:\n            odds.append(v)\n    return [evens, odds]\n"),
            _impl("two_comprehensions", "def partition_even_odd_comp(values):\n    return [[v for v in values if v % 2 == 0], [v for v in values if v % 2 != 0]]\n"),
            _impl("while_loop_index", "def partition_even_odd_while(values):\n    buckets = [[], []]\n    i = 0\n    while i < len(values):\n        buckets[values[i] % 2].append(values[i])\n        i += 1\n    return buckets\n"),
        ),
        hard_negatives=(
            _hard("agg.partition_odd_even", "two_comprehensions", "ordering", _case([1, 2, 3, 4], expected=[[2, 4], [1, 3]]), "Returns [odds, evens] in swapped order.", "def partition_odd_even_comp(values):\n    return [[v for v in values if v % 2 != 0], [v for v in values if v % 2 == 0]]\n"),
            _hard("agg.partition_even_odd_sorted", "single_pass_for", "ordering", _case([4, 2, 3, 1], expected=[[4, 2], [3, 1]]), "Sorts each partition instead of preserving order.", "def partition_even_odd_sorted(values):\n    evens = sorted(v for v in values if v % 2 == 0)\n    odds = sorted(v for v in values if v % 2 != 0)\n    return [evens, odds]\n"),
        ),
        cases=(_case([4, 1, 2, 3], expected=[[4, 2], [1, 3]]), _case([], expected=[[], []]), _case([-2, -3], expected=[[-2], [-3]])),
    ),
    FamilyV2Spec(
        family_id="agg.max_subarray_sum",
        domain="filtering_and_aggregation",
        semantic_task="agg.max_subarray_sum",
        contract=ContractSpec(
            domain_kind="int_list_nonempty",
            input_contract="values is a non-empty finite list of integers.",
            output_contract="Return the maximum sum of any contiguous non-empty subarray.",
            assumptions="All-negative arrays return the largest single element.",
            exception_contract="Raise ValueError for an empty list.",
        ),
        implementations=(
            _impl("dynamic_programming_kadane", "def max_subarray_kadane(values):\n    if not values:\n        raise ValueError('empty values')\n    cur = values[0]\n    best = values[0]\n    for v in values[1:]:\n        cur = max(v, cur + v)\n        if cur > best:\n            best = cur\n    return best\n"),
            _impl("prefix_min_difference", "def max_subarray_prefix(values):\n    if not values:\n        raise ValueError('empty values')\n    prefix = 0\n    min_prefix = 0\n    best = values[0]\n    for v in values:\n        prefix += v\n        cand = prefix - min_prefix\n        if cand > best:\n            best = cand\n        if prefix < min_prefix:\n            min_prefix = prefix\n    return best\n"),
            _impl("nested_bruteforce", "def max_subarray_bruteforce(values):\n    if not values:\n        raise ValueError('empty values')\n    best = values[0]\n    n = len(values)\n    for i in range(n):\n        total = 0\n        for j in range(i, n):\n            total += values[j]\n            if total > best:\n                best = total\n    return best\n"),
        ),
        hard_negatives=(
            _hard("agg.max_subarray_allow_empty", "dynamic_programming_kadane", "boundary_condition", _case([-3, -2, -5], expected=-2), "Clamps subarray sum at 0, failing on all-negative arrays.", "def max_subarray_nonneg(values):\n    if not values:\n        raise ValueError('empty values')\n    cur = 0\n    best = 0\n    for v in values:\n        cur = max(0, cur + v)\n        best = max(best, cur)\n    return best\n"),
            _hard("agg.max_subsequence_sum", "explicit_for_loop", "contiguity_violation", _case([2, -1, 3, -5, 4], expected=4), "Sums all positive elements without requiring contiguity.", "def max_subsequence_sum(values):\n    if not values:\n        raise ValueError('empty values')\n    positives = [v for v in values if v > 0]\n    return sum(positives) if positives else max(values)\n"),
        ),
        cases=(_case([-2, 1, -3, 4, -1, 2, 1, -5, 4], expected=6), _case([-3, -2, -5], expected=-2), _case([7], expected=7), _case([], exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="agg.count_in_closed_interval",
        domain="filtering_and_aggregation",
        semantic_task="agg.count_in_closed_interval",
        contract=ContractSpec(
            domain_kind="int_list_and_bounds",
            input_contract="values is a finite list of integers; low and high are integers with low <= high.",
            output_contract="Return integer count of elements satisfying low <= v <= high.",
            assumptions="Both endpoints are inclusive.",
            exception_contract="Raise ValueError if low > high.",
        ),
        implementations=(
            _impl("generator_expression", "def count_in_interval_sum(values, low, high):\n    if low > high:\n        raise ValueError('invalid bounds')\n    return sum(1 for v in values if low <= v <= high)\n"),
            _impl("explicit_for_loop", "def count_in_interval_for(values, low, high):\n    if low > high:\n        raise ValueError('invalid bounds')\n    count = 0\n    for v in values:\n        if v >= low and v <= high:\n            count += 1\n    return count\n"),
            _impl("list_comprehension", "def count_in_interval_comp(values, low, high):\n    if low > high:\n        raise ValueError('invalid bounds')\n    return len([v for v in values if low <= v <= high])\n"),
        ),
        hard_negatives=(
            _hard("agg.count_in_open_interval", "generator_expression", "boundary_condition", _case([1, 2, 3], 1, 3, expected=3), "Uses strict inequality low < v < high.", "def count_in_open_interval(values, low, high):\n    if low > high:\n        raise ValueError('invalid bounds')\n    return sum(1 for v in values if low < v < high)\n"),
            _hard("agg.sum_in_closed_interval", "generator_expression", "aggregation_semantics", _case([2, 3, 10], 1, 5, expected=2), "Sums values in interval instead of counting them.", "def sum_in_closed_interval(values, low, high):\n    if low > high:\n        raise ValueError('invalid bounds')\n    return sum(v for v in values if low <= v <= high)\n"),
        ),
        cases=(_case([1, 2, 3, 4], 2, 3, expected=2), _case([], 0, 5, expected=0), _case([1, 2], 5, 1, exception="ValueError")),
    ),

    # =========================================================================
    # 9. SEQUENCE TRANSFORMATIONS (4 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="seq.pairwise_differences",
        domain="sequence_transformations",
        semantic_task="seq.pairwise_differences",
        contract=ContractSpec(
            domain_kind="int_list",
            input_contract="values is a finite list of integers.",
            output_contract="Return [values[i + 1] - values[i] for i in range(len(values) - 1)]; len < 2 returns [].",
            assumptions="Forward finite differences.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("zip_comprehension", "def pairwise_diff_zip(values):\n    return [b - a for a, b in zip(values, values[1:])]\n"),
            _impl("explicit_for_index", "def pairwise_diff_for(values):\n    out = []\n    for i in range(1, len(values)):\n        out.append(values[i] - values[i - 1])\n    return out\n"),
            _impl("while_loop_index", "def pairwise_diff_while(values):\n    out = []\n    i = 0\n    while i + 1 < len(values):\n        out.append(values[i + 1] - values[i])\n        i += 1\n    return out\n"),
        ),
        hard_negatives=(
            _hard("seq.pairwise_abs_differences", "zip_comprehension", "output_transformation", _case([5, 2, 6], expected=[-3, 4]), "Takes absolute value and loses direction sign.", "def pairwise_abs_diff(values):\n    return [abs(b - a) for a, b in zip(values, values[1:])]\n"),
            _hard("seq.pairwise_reverse_differences", "zip_comprehension", "operator_direction", _case([1, 4, 2], expected=[3, -2]), "Computes values[i] - values[i + 1] (negated).", "def pairwise_diff_negated(values):\n    return [a - b for a, b in zip(values, values[1:])]\n"),
        ),
        cases=(_case([5, 2, 6], expected=[-3, 4]), _case([7], expected=[]), _case([], expected=[])),
    ),
    FamilyV2Spec(
        family_id="seq.moving_window_sums",
        domain="sequence_transformations",
        semantic_task="seq.moving_window_sums",
        contract=ContractSpec(
            domain_kind="int_list_and_pos_int",
            input_contract="values is a finite list of integers and window is a positive integer.",
            output_contract="Return list of sums of each contiguous window of length window; [] if window > len(values).",
            assumptions="Window slides by stride 1.",
            exception_contract="Raise ValueError if window <= 0.",
        ),
        implementations=(
            _impl("sliding_window", "def window_sums_sliding(values, window):\n    if window <= 0:\n        raise ValueError('window must be positive')\n    if window > len(values):\n        return []\n    cur = sum(values[:window])\n    out = [cur]\n    for i in range(window, len(values)):\n        cur += values[i] - values[i - window]\n        out.append(cur)\n    return out\n"),
            _impl("slice_comprehension", "def window_sums_slice(values, window):\n    if window <= 0:\n        raise ValueError('window must be positive')\n    return [sum(values[i:i + window]) for i in range(len(values) - window + 1)]\n"),
            _impl("prefix_sum_diff", "def window_sums_prefix(values, window):\n    if window <= 0:\n        raise ValueError('window must be positive')\n    if window > len(values):\n        return []\n    prefix = [0]\n    for v in values:\n        prefix.append(prefix[-1] + v)\n    return [prefix[i + window] - prefix[i] for i in range(len(values) - window + 1)]\n"),
        ),
        hard_negatives=(
            _hard("seq.nonoverlapping_chunk_sums", "slice_comprehension", "stride_difference", _case([1, 2, 3, 4], 2, expected=[3, 5, 7]), "Uses non-overlapping stride equal to window.", "def chunk_sums_stride(values, window):\n    if window <= 0:\n        raise ValueError('window must be positive')\n    return [sum(values[i:i + window]) for i in range(0, len(values) - window + 1, window)]\n"),
            _hard("seq.moving_window_averages", "slice_comprehension", "return_type", _case([1, 2, 3], 2, expected=[3, 5]), "Computes window averages instead of sums.", "def window_averages_slice(values, window):\n    if window <= 0:\n        raise ValueError('window must be positive')\n    return [sum(values[i:i + window]) / window for i in range(len(values) - window + 1)]\n"),
        ),
        cases=(_case([1, 2, 3, 4], 2, expected=[3, 5, 7]), _case([1, 2], 5, expected=[]), _case([1, 2], 0, exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="seq.enumerate_ranks_dense",
        domain="sequence_transformations",
        semantic_task="seq.enumerate_ranks_dense",
        contract=ContractSpec(
            domain_kind="int_list",
            input_contract="values is a finite list of integers.",
            output_contract="Return 1-based dense ranks (smallest distinct value gets rank 1; equal values share rank with no gaps).",
            assumptions="Empty list returns [].",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("sorted_set_hash_map", "def dense_ranks_map(values):\n    order = {val: idx + 1 for idx, val in enumerate(sorted(set(values)))}\n    return [order[v] for v in values]\n"),
            _impl("explicit_unique_for", "def dense_ranks_for(values):\n    uniq = sorted(set(values))\n    rank_of = {}\n    r = 1\n    for val in uniq:\n        rank_of[val] = r\n        r += 1\n    out = []\n    for v in values:\n        out.append(rank_of[v])\n    return out\n"),
            _impl("count_smaller_distinct", "def dense_ranks_count(values):\n    uniq = set(values)\n    return [1 + sum(1 for u in uniq if u < v) for v in values]\n"),
        ),
        hard_negatives=(
            _hard("seq.zero_based_dense_ranks", "sorted_set_hash_map", "indexing_convention", _case([10, 20, 10], expected=[1, 2, 1]), "Uses 0-based ranks instead of 1-based.", "def dense_ranks_zero_based(values):\n    order = {val: idx for idx, val in enumerate(sorted(set(values)))}\n    return [order[v] for v in values]\n"),
            _hard("seq.competition_ranks", "sorting_based", "tie_ranking_rule", _case([10, 10, 20], expected=[1, 1, 2]), "Leaves rank gaps after ties (1, 1, 3 instead of 1, 1, 2).", "def competition_ranks_for(values):\n    ordered = sorted(values)\n    return [ordered.index(v) + 1 for v in values]\n"),
        ),
        cases=(_case([40, 10, 20, 10], expected=[3, 1, 2, 1]), _case([], expected=[]), _case([5, 5], expected=[1, 1])),
    ),
    FamilyV2Spec(
        family_id="seq.zip_sum_padded_zero",
        domain="sequence_transformations",
        semantic_task="seq.zip_sum_padded_zero",
        contract=ContractSpec(
            domain_kind="two_int_lists",
            input_contract="left and right are finite lists of integers of possibly different lengths.",
            output_contract="Return elementwise sums treating missing positions in the shorter list as 0.",
            assumptions="Inputs are not mutated.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("range_max_length", "def zip_sum_pad_range(left, right):\n    limit = max(len(left), len(right))\n    out = []\n    for i in range(limit):\n        a = left[i] if i < len(left) else 0\n        b = right[i] if i < len(right) else 0\n        out.append(a + b)\n    return out\n"),
            _impl("pad_then_zip", "def zip_sum_pad_extend(left, right):\n    n = max(len(left), len(right))\n    p_left = left + [0] * (n - len(left))\n    p_right = right + [0] * (n - len(right))\n    return [a + b for a, b in zip(p_left, p_right)]\n"),
            _impl("while_two_pointers", "def zip_sum_pad_while(left, right):\n    out = []\n    i = 0\n    while i < len(left) or i < len(right):\n        val = 0\n        if i < len(left):\n            val += left[i]\n        if i < len(right):\n            val += right[i]\n        out.append(val)\n        i += 1\n    return out\n"),
        ),
        hard_negatives=(
            _hard("seq.zip_sum_truncated", "zip_comprehension", "length_handling", _case([1, 2, 3], [4], expected=[5, 2, 3]), "Truncates to shorter list length instead of zero-padding.", "def zip_sum_shortest(left, right):\n    return [a + b for a, b in zip(left, right)]\n"),
            _hard("seq.zip_diff_padded_zero", "range_max_length", "operator_difference", _case([1, 2], [3, 1], expected=[4, 3]), "Subtracts right from left instead of adding.", "def zip_diff_pad(left, right):\n    limit = max(len(left), len(right))\n    return [(left[i] if i < len(left) else 0) - (right[i] if i < len(right) else 0) for i in range(limit)]\n"),
        ),
        cases=(_case([1, 2, 3], [4], expected=[5, 2, 3]), _case([], [2, 3], expected=[2, 3]), _case([], [], expected=[])),
    ),
    FamilyV2Spec(
        family_id="seq.cumulative_max",
        domain="sequence_transformations",
        semantic_task="seq.cumulative_max",
        contract=ContractSpec(
            domain_kind="int_list",
            input_contract="values is a finite list of integers.",
            output_contract="Return list where out[i] == max(values[:i + 1]); [] returns [].",
            assumptions="Input list is not mutated.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("for_running_max", "def cumulative_max_for(values):\n    if not values:\n        return []\n    best = values[0]\n    out = []\n    for v in values:\n        if v > best:\n            best = v\n        out.append(best)\n    return out\n"),
            _impl("slice_comprehension", "def cumulative_max_slice(values):\n    return [max(values[:i + 1]) for i in range(len(values))]\n"),
            _impl("while_loop_index", "def cumulative_max_while(values):\n    out = []\n    if not values:\n        return out\n    cur = values[0]\n    i = 0\n    while i < len(values):\n        cur = cur if cur >= values[i] else values[i]\n        out.append(cur)\n        i += 1\n    return out\n"),
        ),
        hard_negatives=(
            _hard("seq.cumulative_min", "for_running_min", "extremum_direction", _case([3, 1, 4, 2], expected=[3, 3, 4, 4]), "Computes running minimum instead of running maximum.", "def cumulative_min_for(values):\n    if not values:\n        return []\n    best = values[0]\n    out = []\n    for v in values:\n        if v < best:\n            best = v\n        out.append(best)\n    return out\n"),
            _hard("seq.suffix_max", "for_running_max", "direction_reversal", _case([1, 4, 2], expected=[1, 4, 4]), "Computes suffix maximum from right to left.", "def suffix_max_for(values):\n    if not values:\n        return []\n    out = [0] * len(values)\n    best = values[-1]\n    for i in range(len(values) - 1, -1, -1):\n        if values[i] > best:\n            best = values[i]\n        out[i] = best\n    return out\n"),
        ),
        cases=(_case([3, 1, 4, 2], expected=[3, 3, 4, 4]), _case([-5, -2, -9], expected=[-5, -2, -2]), _case([], expected=[])),
    ),
    FamilyV2Spec(
        family_id="seq.alternating_sign_sum",
        domain="sequence_transformations",
        semantic_task="seq.alternating_sign_sum",
        contract=ContractSpec(
            domain_kind="int_list",
            input_contract="values is a finite list of integers.",
            output_contract="Return values[0] - values[1] + values[2] - ...; [] returns 0.",
            assumptions="Even indices are added, odd indices are subtracted.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("enumerate_sign_flip", "def alt_sum_enum(values):\n    total = 0\n    for idx, v in enumerate(values):\n        total += v if idx % 2 == 0 else -v\n    return total\n"),
            _impl("slice_stride_difference", "def alt_sum_slices(values):\n    return sum(values[0::2]) - sum(values[1::2])\n"),
            _impl("sign_multiplier_loop", "def alt_sum_sign_var(values):\n    total = 0\n    sign = 1\n    for v in values:\n        total += sign * v\n        sign = -sign\n    return total\n"),
        ),
        hard_negatives=(
            _hard("seq.alternating_sign_sum_negated", "slice_stride_difference", "sign_inversion", _case([5, 2, 1], expected=4), "Starts with negative sign (-values[0] + values[1] - ...).", "def alt_sum_neg_start(values):\n    return sum(values[1::2]) - sum(values[0::2])\n"),
            _hard("seq.even_index_sum_only", "slice_stride_sum", "incomplete_terms", _case([5, 2, 1], expected=4), "Sums only even-indexed elements and ignores odd indices.", "def sum_even_indices_only(values):\n    return sum(values[0::2])\n"),
        ),
        cases=(_case([5, 2, 1], expected=4), _case([10], expected=10), _case([], expected=0)),
    ),

    # =========================================================================
    # 10. MATRIX AND ARRAY OPERATIONS (4 new families)
    # =========================================================================
    FamilyV2Spec(
        family_id="matrix.transpose_rect",
        domain="matrix_and_array_operations",
        semantic_task="matrix.transpose_rect",
        contract=ContractSpec(
            domain_kind="rect_int_matrix",
            input_contract="matrix is a finite rectangular list of lists of integers.",
            output_contract="Return transposed matrix as list of lists; [] or [[]] returns [].",
            assumptions="All rows have equal length; input is not mutated.",
            exception_contract="Raise ValueError if rows have inconsistent lengths.",
        ),
        implementations=(
            _impl("zip_unpack", "def transpose_zip(matrix):\n    if not matrix:\n        return []\n    width = len(matrix[0])\n    if any(len(row) != width for row in matrix):\n        raise ValueError('ragged matrix')\n    if width == 0:\n        return []\n    return [list(col) for col in zip(*matrix)]\n"),
            _impl("nested_comprehension", "def transpose_comp(matrix):\n    if not matrix:\n        return []\n    cols = len(matrix[0])\n    if any(len(row) != cols for row in matrix):\n        raise ValueError('ragged matrix')\n    return [[matrix[r][c] for r in range(len(matrix))] for c in range(cols)]\n"),
            _impl("nested_for_loops", "def transpose_for(matrix):\n    if not matrix:\n        return []\n    cols = len(matrix[0])\n    for row in matrix:\n        if len(row) != cols:\n            raise ValueError('ragged matrix')\n    out = []\n    for c in range(cols):\n        col = []\n        for r in range(len(matrix)):\n            col.append(matrix[r][c])\n        out.append(col)\n    return out\n"),
        ),
        hard_negatives=(
            _hard("matrix.reverse_rows_copy", "list_reversal", "algorithm_semantics", _case([[1, 2], [3, 4]], expected=[[1, 3], [2, 4]]), "Reverses row order instead of transposing.", "def reverse_matrix_rows(matrix):\n    if not matrix:\n        return []\n    cols = len(matrix[0])\n    if any(len(row) != cols for row in matrix):\n        raise ValueError('ragged matrix')\n    return [list(row) for row in reversed(matrix)]\n"),
            _hard("matrix.rotate_90_cw", "zip_unpack", "geometry_transformation", _case([[1, 2], [3, 4]], expected=[[1, 3], [2, 4]]), "Rotates 90 degrees clockwise instead of transposing.", "def rotate_90_clockwise(matrix):\n    if not matrix:\n        return []\n    cols = len(matrix[0])\n    if any(len(row) != cols for row in matrix):\n        raise ValueError('ragged matrix')\n    if cols == 0:\n        return []\n    return [list(col) for col in zip(*reversed(matrix))]\n"),
        ),
        cases=(_case([[1, 2, 3], [4, 5, 6]], expected=[[1, 4], [2, 5], [3, 6]]), _case([], expected=[]), _case([[1], [2, 3]], exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="matrix.main_diagonal_sum",
        domain="matrix_and_array_operations",
        semantic_task="matrix.main_diagonal_sum",
        contract=ContractSpec(
            domain_kind="square_int_matrix",
            input_contract="matrix is a finite n x n square list of lists of integers.",
            output_contract="Return the trace (sum of matrix[i][i]); [] returns 0.",
            assumptions="Every row must have length equal to len(matrix).",
            exception_contract="Raise ValueError if matrix is not square.",
        ),
        implementations=(
            _impl("generator_expression", "def diag_sum_gen(matrix):\n    n = len(matrix)\n    if any(len(row) != n for row in matrix):\n        raise ValueError('not square')\n    return sum(matrix[i][i] for i in range(n))\n"),
            _impl("explicit_for_loop", "def diag_sum_for(matrix):\n    n = len(matrix)\n    total = 0\n    for i, row in enumerate(matrix):\n        if len(row) != n:\n            raise ValueError('not square')\n        total += row[i]\n    return total\n"),
            _impl("while_loop_index", "def diag_sum_while(matrix):\n    n = len(matrix)\n    for row in matrix:\n        if len(row) != n:\n            raise ValueError('not square')\n    total = 0\n    i = 0\n    while i < n:\n        total += matrix[i][i]\n        i += 1\n    return total\n"),
        ),
        hard_negatives=(
            _hard("matrix.anti_diagonal_sum", "generator_expression", "diagonal_selection", _case([[1, 2], [9, 4]], expected=5), "Sums anti-diagonal matrix[i][n - 1 - i] instead of main diagonal.", "def anti_diag_sum(matrix):\n    n = len(matrix)\n    if any(len(row) != n for row in matrix):\n        raise ValueError('not square')\n    return sum(matrix[i][n - 1 - i] for i in range(n))\n"),
            _hard("matrix.total_element_sum", "nested_generator_sum", "aggregation_scope", _case([[1, 2], [3, 4]], expected=5), "Sums all matrix entries instead of only diagonal entries.", "def matrix_total_sum(matrix):\n    n = len(matrix)\n    if any(len(row) != n for row in matrix):\n        raise ValueError('not square')\n    return sum(val for row in matrix for val in row)\n"),
        ),
        cases=(_case([[1, 2], [3, 4]], expected=5), _case([], expected=0), _case([[1, 2]], exception="ValueError")),
    ),
    FamilyV2Spec(
        family_id="matrix.row_sums",
        domain="matrix_and_array_operations",
        semantic_task="matrix.row_sums",
        contract=ContractSpec(
            domain_kind="rect_int_matrix",
            input_contract="matrix is a finite list of lists of integers.",
            output_contract="Return list containing the sum of each row.",
            assumptions="Empty matrix returns []; empty row sums to 0.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("list_comprehension", "def row_sums_comp(matrix):\n    return [sum(row) for row in matrix]\n"),
            _impl("nested_for_loops", "def row_sums_for(matrix):\n    out = []\n    for row in matrix:\n        total = 0\n        for v in row:\n            total += v\n        out.append(total)\n    return out\n"),
            _impl("functional_map", "def row_sums_map(matrix):\n    return list(map(sum, matrix))\n"),
        ),
        hard_negatives=(
            _hard("matrix.column_sums", "zip_comprehension", "axis_mismatch", _case([[1, 2, 3], [4, 5, 6]], expected=[6, 15]), "Sums along columns instead of rows.", "def col_sums_zip(matrix):\n    if not matrix:\n        return []\n    return [sum(col) for col in zip(*matrix)]\n"),
            _hard("matrix.row_maxes", "list_comprehension", "aggregation_semantics", _case([[1, 2], [3, 4]], expected=[3, 7]), "Computes max of each row instead of sum.", "def row_maxes_comp(matrix):\n    return [max(row) if row else 0 for row in matrix]\n"),
        ),
        cases=(_case([[1, 2, 3], [4, 5, 6]], expected=[6, 15]), _case([], expected=[]), _case([[], [5]], expected=[0, 5])),
    ),
    FamilyV2Spec(
        family_id="matrix.is_symmetric_square",
        domain="matrix_and_array_operations",
        semantic_task="matrix.is_symmetric_square",
        contract=ContractSpec(
            domain_kind="square_int_matrix",
            input_contract="matrix is a finite list of lists of integers.",
            output_contract="Return True iff matrix is square and matrix[i][j] == matrix[j][i] for all i, j.",
            assumptions="Empty matrix [] is vacuously square and symmetric.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("upper_triangle_for", "def is_symmetric_triangle(matrix):\n    n = len(matrix)\n    if any(len(row) != n for row in matrix):\n        return False\n    for i in range(n):\n        for j in range(i + 1, n):\n            if matrix[i][j] != matrix[j][i]:\n                return False\n    return True\n"),
            _impl("transpose_equality", "def is_symmetric_transpose(matrix):\n    n = len(matrix)\n    if any(len(row) != n for row in matrix):\n        return False\n    if n == 0:\n        return True\n    return [list(col) for col in zip(*matrix)] == matrix\n"),
            _impl("nested_all_generator", "def is_symmetric_all(matrix):\n    n = len(matrix)\n    if not all(len(row) == n for row in matrix):\n        return False\n    return all(matrix[i][j] == matrix[j][i] for i in range(n) for j in range(n))\n"),
        ),
        hard_negatives=(
            _hard("matrix.is_row_palindromic", "all_generator", "symmetry_axis", _case([[1, 2], [2, 1]], expected=True), "Checks whether each row is a palindrome instead of transpose symmetry.", "def is_row_palindrome_matrix(matrix):\n    n = len(matrix)\n    if any(len(row) != n for row in matrix):\n        return False\n    return all(row == row[::-1] for row in matrix)\n"),
            _hard("matrix.is_diagonal_equal", "all_generator", "incomplete_check", _case([[1, 2], [3, 1]], expected=False), "Checks only whether all diagonal entries are equal.", "def is_constant_diagonal(matrix):\n    n = len(matrix)\n    if any(len(row) != n for row in matrix):\n        return False\n    if n == 0:\n        return True\n    first = matrix[0][0]\n    return all(matrix[i][i] == first for i in range(n))\n"),
        ),
        cases=(_case([[1, 2], [2, 3]], expected=True), _case([[1, 2], [3, 1]], expected=False), _case([[1, 2]], expected=False), _case([], expected=True)),
    ),
    FamilyV2Spec(
        family_id="matrix.scalar_multiply",
        domain="matrix_and_array_operations",
        semantic_task="matrix.scalar_multiply",
        contract=ContractSpec(
            domain_kind="rect_int_matrix_and_int",
            input_contract="matrix is a finite list of lists of integers and factor is an integer.",
            output_contract="Return a new matrix with every entry multiplied by factor.",
            assumptions="Input matrix is not mutated.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("nested_comprehension", "def scalar_mul_comp(matrix, factor):\n    return [[val * factor for val in row] for row in matrix]\n"),
            _impl("nested_for_loops", "def scalar_mul_for(matrix, factor):\n    out = []\n    for row in matrix:\n        new_row = []\n        for val in row:\n            new_row.append(val * factor)\n        out.append(new_row)\n    return out\n"),
            _impl("functional_map", "def scalar_mul_map(matrix, factor):\n    return [list(map(lambda v: v * factor, row)) for row in matrix]\n"),
        ),
        hard_negatives=(
            _hard("matrix.scalar_add", "nested_comprehension", "operator_difference", _case([[1, 2], [3, 4]], 2, expected=[[2, 4], [6, 8]]), "Adds factor to every entry instead of multiplying.", "def scalar_add_comp(matrix, factor):\n    return [[val + factor for val in row] for row in matrix]\n"),
            _hard("matrix.scalar_multiply_inplace", "nested_for_loops", "side_effect", _case([[1, 2]], 3, expected=[[3, 6]]), "Mutates caller matrix rows in place.", "def scalar_mul_inplace(matrix, factor):\n    for r in range(len(matrix)):\n        for c in range(len(matrix[r])):\n            matrix[r][c] *= factor\n    return matrix\n", mutation_contract="Mutates matrix rows in place."),
        ),
        cases=(_case([[1, -2], [3, 0]], 3, expected=[[3, -6], [9, 0]]), _case([], 5, expected=[])),
    ),
    FamilyV2Spec(
        family_id="matrix.is_identity_matrix",
        domain="matrix_and_array_operations",
        semantic_task="matrix.is_identity_matrix",
        contract=ContractSpec(
            domain_kind="square_int_matrix",
            input_contract="matrix is a finite list of lists of integers.",
            output_contract="Return True iff matrix is square and matrix[i][j] == (1 if i == j else 0) for all i, j.",
            assumptions="Empty matrix [] is vacuously an identity matrix.",
            exception_contract="No exception for valid inputs.",
        ),
        implementations=(
            _impl("nested_for_loops", "def is_identity_for(matrix):\n    n = len(matrix)\n    for i, row in enumerate(matrix):\n        if len(row) != n:\n            return False\n        for j, val in enumerate(row):\n            expected = 1 if i == j else 0\n            if val != expected:\n                return False\n    return True\n"),
            _impl("nested_all_generator", "def is_identity_all(matrix):\n    n = len(matrix)\n    return all(len(row) == n for row in matrix) and all(\n        matrix[i][j] == (1 if i == j else 0) for i in range(n) for j in range(n)\n    )\n"),
            _impl("construct_and_compare", "def is_identity_build(matrix):\n    n = len(matrix)\n    expected = [[1 if i == j else 0 for j in range(n)] for i in range(n)]\n    return matrix == expected\n"),
        ),
        hard_negatives=(
            _hard("matrix.is_diagonal_ones_only", "all_generator", "incomplete_check", _case([[1, 2], [0, 1]], expected=False), "Checks only that diagonal entries equal 1 without checking off-diagonals.", "def has_unit_diagonal_only(matrix):\n    n = len(matrix)\n    return all(len(row) == n for row in matrix) and all(matrix[i][i] == 1 for i in range(n))\n"),
            _hard("matrix.is_anti_identity", "nested_all_generator", "diagonal_selection", _case([[1, 0], [0, 1]], expected=True), "Checks anti-diagonal ones instead of main diagonal ones.", "def is_anti_identity(matrix):\n    n = len(matrix)\n    return all(len(row) == n for row in matrix) and all(\n        matrix[i][j] == (1 if i + j == n - 1 else 0) for i in range(n) for j in range(n)\n    )\n"),
        ),
        cases=(_case([[1, 0], [0, 1]], expected=True), _case([[1, 2], [0, 1]], expected=False), _case([[1, 0]], expected=False), _case([], expected=True)),
    ),
)
