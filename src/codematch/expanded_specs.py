"""Declarative, human-reviewed specifications for Experiment 02 expanded data.

The source snippets in this module are benchmark fixtures, not model output at
runtime.  The dataset builder writes them to one auditable Python module and
all similarity scores are subsequently computed by CodeMatch's AST engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class HardVariant:
    source: str
    mismatch_type: str
    counterexample: Mapping[str, Any]
    explanation: str


@dataclass(frozen=True)
class FamilySpec:
    family_id: str
    category: str
    split: str
    input_contract: str
    output_contract: str
    assumptions: str
    exception_behavior: str
    equivalent_sources: tuple[str, str, str]
    equivalent_cases: tuple[Mapping[str, Any], ...]
    hard_variants: tuple[HardVariant, HardVariant]


def _case(*args: Any, expected: Any = None, exception: str | None = None) -> Mapping[str, Any]:
    row: dict[str, Any] = {"args": list(args)}
    if exception is None:
        row["expected"] = expected
    else:
        row["exception"] = exception
    return row


def _hard(
    source: str,
    mismatch_type: str,
    counterexample: Mapping[str, Any],
    explanation: str,
) -> HardVariant:
    return HardVariant(source, mismatch_type, counterexample, explanation)


FAMILIES: tuple[FamilySpec, ...] = (
    FamilySpec(
        "numeric.sum_values", "numeric_operations", "train",
        "values is a finite list of Python integers.",
        "Return the arithmetic sum; the empty-list result is 0.",
        "Integer addition has no user-defined side effects.", "No exception for valid inputs.",
        (
            "def sum_values_builtin(values):\n    return sum(values)\n",
            "def sum_values_for(values):\n    total = 0\n    for value in values:\n        total += value\n    return total\n",
            "def sum_values_while(values):\n    total = 0\n    index = 0\n    while index < len(values):\n        total = total + values[index]\n        index += 1\n    return total\n",
        ),
        (_case([1, 2, 3], expected=6), _case([], expected=0), _case([-4, 1], expected=-3)),
        (
            _hard("def sum_values_fast(values):\n    result = 1\n    for value in values:\n        result *= value\n    return result\n", "misleading_name_and_operator", _case([2, 3], expected=5), "The name suggests sum, but the implementation multiplies values."),
            _hard("def sum_absolute_values(values):\n    return sum(abs(value) for value in values)\n", "input_transformation", _case([-2, 1], expected=-1), "Negative signs are discarded before aggregation."),
        ),
    ),
    FamilySpec(
        "numeric.average_values", "numeric_operations", "dev",
        "values is a non-empty finite list of Python integers.",
        "Return sum(values) / len(values) as a number.",
        "Floating-point division follows Python semantics.", "Raise ValueError for an empty list.",
        (
            "def average_values_builtin(values):\n    if not values:\n        raise ValueError('empty values')\n    return sum(values) / len(values)\n",
            "def average_values_for(values):\n    if not values:\n        raise ValueError('empty values')\n    total = 0\n    count = 0\n    for value in values:\n        total += value\n        count += 1\n    return total / count\n",
            "def average_values_while(values):\n    if len(values) == 0:\n        raise ValueError('empty values')\n    total = 0\n    index = 0\n    while index < len(values):\n        total += values[index]\n        index += 1\n    return total / index\n",
        ),
        (_case([2, 4, 6], expected=4.0), _case([-2, 2], expected=0.0), _case([], exception="ValueError")),
        (
            _hard("def average_values_or_zero(values):\n    if not values:\n        return 0.0\n    return sum(values) / len(values)\n", "exception_behavior", _case([], exception="ValueError"), "The empty-input result replaces the declared exception."),
            _hard("def midpoint_of_extremes(values):\n    if not values:\n        raise ValueError('empty values')\n    return (min(values) + max(values)) / 2\n", "algorithm_semantics", _case([1, 2, 9], expected=4.0), "Midrange is not the arithmetic mean."),
        ),
    ),
    FamilySpec(
        "minmax.max_values", "min_max", "train",
        "values is a non-empty finite list of comparable integers.",
        "Return the largest value.", "Ordering is the standard integer ordering.", "Raise ValueError for an empty list.",
        (
            "def max_values_builtin(values):\n    if not values:\n        raise ValueError('empty values')\n    return max(values)\n",
            "def max_values_for(values):\n    if not values:\n        raise ValueError('empty values')\n    best = values[0]\n    for value in values[1:]:\n        if value > best:\n            best = value\n    return best\n",
            "def max_values_sorted(values):\n    if len(values) == 0:\n        raise ValueError('empty values')\n    ordered = sorted(values)\n    return ordered[-1]\n",
        ),
        (_case([3, 1, 7, 7], expected=7), _case([-5, -2], expected=-2), _case([], exception="ValueError")),
        (
            _hard("def min_instead_of_max(values):\n    if not values:\n        raise ValueError('empty values')\n    return min(values)\n", "ordering_direction", _case([1, 9], expected=9), "Selects the opposite extreme."),
            _hard("def max_values_or_none(values):\n    if not values:\n        return None\n    return max(values)\n", "return_type_and_exception", _case([], exception="ValueError"), "Empty input returns None rather than raising."),
        ),
    ),
    FamilySpec(
        "minmax.min_values", "min_max", "test",
        "values is a non-empty finite list of comparable integers.",
        "Return the smallest value.", "Ordering is the standard integer ordering.", "Raise ValueError for an empty list.",
        (
            "def min_values_builtin(values):\n    if not values:\n        raise ValueError('empty values')\n    return min(values)\n",
            "def min_values_for(values):\n    if not values:\n        raise ValueError('empty values')\n    best = values[0]\n    for value in values[1:]:\n        if value < best:\n            best = value\n    return best\n",
            "def min_values_sorted(values):\n    if len(values) == 0:\n        raise ValueError('empty values')\n    ordered = sorted(values)\n    return ordered[0]\n",
        ),
        (_case([3, 1, 7], expected=1), _case([-5, -2], expected=-5), _case([], exception="ValueError")),
        (
            _hard("def max_instead_of_min(values):\n    if not values:\n        raise ValueError('empty values')\n    return max(values)\n", "ordering_direction", _case([1, 9], expected=1), "Selects the opposite extreme."),
            _hard("def min_values_or_zero(values):\n    if not values:\n        return 0\n    return min(values)\n", "exception_behavior", _case([], exception="ValueError"), "Empty input returns a sentinel outside the contract."),
        ),
    ),
    FamilySpec(
        "search.first_index", "search", "dev",
        "values is a finite list and target supports equality.",
        "Return the first matching index, or -1 when absent.", "Equality is deterministic and side-effect free.", "No exception for valid inputs.",
        (
            "def find_first_index_for(values, target):\n    for index, value in enumerate(values):\n        if value == target:\n            return index\n    return -1\n",
            "def find_first_index_while(values, target):\n    index = 0\n    while index < len(values):\n        if values[index] == target:\n            return index\n        index += 1\n    return -1\n",
            "def find_first_index_next(values, target):\n    return next((index for index, value in enumerate(values) if value == target), -1)\n",
        ),
        (_case([4, 2, 4], 4, expected=0), _case([1, 2], 9, expected=-1), _case([], 1, expected=-1)),
        (
            _hard("def contains_target(values, target):\n    return target in values\n", "return_type", _case([5, 8], 8, expected=1), "Returns bool instead of an index; bool and int can look deceptively alike."),
            _hard("def find_last_index(values, target):\n    for index in range(len(values) - 1, -1, -1):\n        if values[index] == target:\n            return index\n    return -1\n", "duplicate_handling", _case([4, 2, 4], 4, expected=0), "Selects the last duplicate rather than the first."),
        ),
    ),
    FamilySpec(
        "search.count_occurrences", "search", "train",
        "values is a finite list and target supports equality.",
        "Return the integer number of matching elements.", "Equality is deterministic and side-effect free.", "No exception for valid inputs.",
        (
            "def count_occurrences_builtin(values, target):\n    return values.count(target)\n",
            "def count_occurrences_for(values, target):\n    count = 0\n    for value in values:\n        if value == target:\n            count += 1\n    return count\n",
            "def count_occurrences_sum(values, target):\n    return sum(1 for value in values if value == target)\n",
        ),
        (_case([1, 2, 1], 1, expected=2), _case([], 3, expected=0), _case([2, 2], 9, expected=0)),
        (
            _hard("def any_occurrence(values, target):\n    return target in values\n", "return_type_and_multiplicity", _case([1, 1], 1, expected=2), "Presence loses multiplicity and returns bool."),
            _hard("def first_occurrence_index(values, target):\n    try:\n        return values.index(target)\n    except ValueError:\n        return -1\n", "return_meaning", _case([9, 1, 1], 1, expected=2), "Returns a location rather than a count."),
        ),
    ),
    FamilySpec(
        "filter.even_values", "filtering", "test",
        "values is a finite list of integers.", "Return a new list containing even values in original order, preserving duplicates.",
        "Modulo follows Python integer semantics.", "No exception for valid inputs.",
        (
            "def filter_even_comprehension(values):\n    return [value for value in values if value % 2 == 0]\n",
            "def filter_even_for(values):\n    result = []\n    for value in values:\n        if value % 2 == 0:\n            result.append(value)\n    return result\n",
            "def filter_even_builtin(values):\n    return list(filter(lambda value: value % 2 == 0, values))\n",
        ),
        (_case([3, 2, 4, 2], expected=[2, 4, 2]), _case([], expected=[]), _case([-2, -1], expected=[-2])),
        (
            _hard("def filter_odd_values(values):\n    return [value for value in values if value % 2 != 0]\n", "predicate_operator", _case([1, 2], expected=[2]), "Uses the complementary predicate."),
            _hard("def count_even_values(values):\n    return sum(1 for value in values if value % 2 == 0)\n", "return_type", _case([2, 4], expected=[2, 4]), "Returns a count rather than the selected values."),
        ),
    ),
    FamilySpec(
        "filter.positive_values", "filtering", "train",
        "values is a finite list of numbers.", "Return a new list of values strictly greater than zero in original order.",
        "Zero is not positive.", "No exception for valid inputs.",
        (
            "def filter_positive_comprehension(values):\n    return [value for value in values if value > 0]\n",
            "def filter_positive_for(values):\n    result = []\n    for value in values:\n        if value > 0:\n            result.append(value)\n    return result\n",
            "def filter_positive_builtin(values):\n    return list(filter(lambda value: value > 0, values))\n",
        ),
        (_case([-1, 0, 2, 3], expected=[2, 3]), _case([], expected=[]), _case([0], expected=[])),
        (
            _hard("def filter_nonnegative(values):\n    return [value for value in values if value >= 0]\n", "boundary_condition", _case([-1, 0, 1], expected=[1]), "Includes zero at the boundary."),
            _hard("def count_positive_values(values):\n    return len([value for value in values if value > 0])\n", "return_type", _case([1, 2], expected=[1, 2]), "Returns the number of positives."),
        ),
    ),
    FamilySpec(
        "sorting.ascending_copy", "sorting", "train",
        "values is a finite mutable list of comparable integers.", "Return a new ascending list and leave input unchanged.",
        "Standard integer ordering is used.", "No exception for valid inputs.",
        (
            "def ascending_copy_sorted(values):\n    return sorted(values)\n",
            "def ascending_copy_sort(values):\n    result = list(values)\n    result.sort()\n    return result\n",
            "def ascending_copy_insertion(values):\n    result = []\n    for value in values:\n        index = 0\n        while index < len(result) and result[index] <= value:\n            index += 1\n        result.insert(index, value)\n    return result\n",
        ),
        (_case([3, 1, 2], expected=[1, 2, 3]), _case([], expected=[]), _case([2, 2], expected=[2, 2])),
        (
            _hard("def descending_copy(values):\n    return sorted(values, reverse=True)\n", "ordering_direction", _case([1, 3, 2], expected=[1, 2, 3]), "Sorts in descending order."),
            _hard("def ascending_in_place(values):\n    values.sort()\n    return values\n", "side_effect", _case([3, 1], expected=[1, 3]), "Return value matches but the caller-owned list is mutated."),
        ),
    ),
    FamilySpec(
        "sorting.unique_preserve_order", "sorting", "dev",
        "values is a finite list of hashable integers.", "Return first occurrences in original order.",
        "Equality and hashing are consistent.", "No exception for valid inputs.",
        (
            "def unique_order_dict(values):\n    return list(dict.fromkeys(values))\n",
            "def unique_order_seen(values):\n    result = []\n    seen = set()\n    for value in values:\n        if value not in seen:\n            seen.add(value)\n            result.append(value)\n    return result\n",
            "def unique_order_membership(values):\n    result = []\n    for value in values:\n        if value not in result:\n            result.append(value)\n    return result\n",
        ),
        (_case([3, 1, 3, 2], expected=[3, 1, 2]), _case([], expected=[]), _case([2, 2], expected=[2])),
        (
            _hard("def unique_sorted(values):\n    return sorted(set(values))\n", "ordering", _case([3, 1, 3, 2], expected=[3, 1, 2]), "Removes duplicates but sorts the result."),
            _hard("def unique_count(values):\n    return len(set(values))\n", "return_type", _case([1, 1, 2], expected=[1, 2]), "Returns cardinality instead of elements."),
        ),
    ),
    FamilySpec(
        "string.normalize_whitespace", "string_processing", "train",
        "text is a Python string.", "Trim and collapse every whitespace run to one ASCII space.",
        "Python str.isspace/split whitespace semantics apply.", "No exception for valid inputs.",
        (
            "def normalize_whitespace_split(text):\n    return ' '.join(text.split())\n",
            "def normalize_whitespace_tokens(text):\n    tokens = []\n    current = ''\n    for char in text:\n        if char.isspace():\n            if current:\n                tokens.append(current)\n                current = ''\n        else:\n            current += char\n    if current:\n        tokens.append(current)\n    return ' '.join(tokens)\n",
            "def normalize_whitespace_scan(text):\n    result = []\n    pending_space = False\n    for char in text.strip():\n        if char.isspace():\n            pending_space = True\n        else:\n            if pending_space and result:\n                result.append(' ')\n            result.append(char)\n            pending_space = False\n    return ''.join(result)\n",
        ),
        (_case("  a\t b  ", expected="a b"), _case("", expected=""), _case("x", expected="x")),
        (
            _hard("def trim_whitespace_only(text):\n    return text.strip()\n", "normalization_scope", _case(" a   b ", expected="a b"), "Trims edges but preserves internal runs."),
            _hard("def reverse_text(text):\n    return text[::-1]\n", "algorithm_semantics", _case("ab cd", expected="ab cd"), "Reverses characters rather than normalizing whitespace."),
        ),
    ),
    FamilySpec(
        "string.palindrome_exact", "string_processing", "test",
        "text is a Python string.", "Return whether text is exactly equal to its reversal.",
        "Case, punctuation, and whitespace are significant.", "No exception for valid inputs.",
        (
            "def palindrome_reverse(text):\n    return text == text[::-1]\n",
            "def palindrome_two_pointer(text):\n    left = 0\n    right = len(text) - 1\n    while left < right:\n        if text[left] != text[right]:\n            return False\n        left += 1\n        right -= 1\n    return True\n",
            "def palindrome_all_pairs(text):\n    return all(text[index] == text[-index - 1] for index in range(len(text) // 2))\n",
        ),
        (_case("level", expected=True), _case("Level", expected=False), _case("", expected=True)),
        (
            _hard("def palindrome_casefold(text):\n    normalized = text.casefold()\n    return normalized == normalized[::-1]\n", "case_sensitivity", _case("Level", expected=False), "Ignores case although the contract is exact."),
            _hard("def reversed_text_value(text):\n    return text[::-1]\n", "return_type", _case("aba", expected=True), "Returns a string rather than a boolean."),
        ),
    ),
    FamilySpec(
        "conversion.strings_to_ints", "conversion", "test",
        "values is a finite list of base-10 integer strings accepted by int().", "Return converted integers in order.",
        "No filtering or coercion beyond int() is allowed.", "Raise ValueError when any element is invalid.",
        (
            "def strings_to_ints_comprehension(values):\n    return [int(value) for value in values]\n",
            "def strings_to_ints_map(values):\n    return list(map(int, values))\n",
            "def strings_to_ints_for(values):\n    result = []\n    for value in values:\n        result.append(int(value))\n    return result\n",
        ),
        (_case(["1", "-2"], expected=[1, -2]), _case([], expected=[]), _case(["x"], exception="ValueError")),
        (
            _hard("def strings_to_ints_skip_invalid(values):\n    result = []\n    for value in values:\n        try:\n            result.append(int(value))\n        except ValueError:\n            pass\n    return result\n", "exception_behavior", _case(["1", "x"], exception="ValueError"), "Silently drops invalid values."),
            _hard("def ints_to_strings(values):\n    return [str(value) for value in values]\n", "conversion_direction", _case(["1"], expected=[1]), "Converts in the opposite direction."),
        ),
    ),
    FamilySpec(
        "conversion.flatten_one_level", "conversion", "train",
        "groups is a finite list of finite lists.", "Return one list containing all elements in group order.",
        "Flatten exactly one nesting level.", "No exception for valid inputs.",
        (
            "def flatten_comprehension(groups):\n    return [item for group in groups for item in group]\n",
            "def flatten_extend(groups):\n    result = []\n    for group in groups:\n        result.extend(group)\n    return result\n",
            "def flatten_sum(groups):\n    return sum(groups, [])\n",
        ),
        (_case([[1, 2], [], [3]], expected=[1, 2, 3]), _case([], expected=[]), _case([[]], expected=[])),
        (
            _hard("def flatten_reverse_groups(groups):\n    result = []\n    for group in groups:\n        result.extend(reversed(group))\n    return result\n", "ordering", _case([[1, 2], [3]], expected=[1, 2, 3]), "Reverses each group."),
            _hard("def flattened_item_count(groups):\n    return sum(len(group) for group in groups)\n", "return_type", _case([[1], [2, 3]], expected=[1, 2, 3]), "Returns only the number of elements."),
        ),
    ),
    FamilySpec(
        "frequency.character_counts", "frequency", "train",
        "text is a Python string.", "Return a dict mapping each character to its occurrence count.",
        "Insertion order is irrelevant to equality.", "No exception for valid inputs.",
        (
            "def character_counts_get(text):\n    counts = {}\n    for char in text:\n        counts[char] = counts.get(char, 0) + 1\n    return counts\n",
            "def character_counts_set(text):\n    return {char: text.count(char) for char in set(text)}\n",
            "def character_counts_keys(text):\n    counts = {}\n    for char in text:\n        if char in counts:\n            counts[char] += 1\n        else:\n            counts[char] = 1\n    return counts\n",
        ),
        (_case("aba", expected={"a": 2, "b": 1}), _case("", expected={}), _case("  ", expected={" ": 2})),
        (
            _hard("def unique_characters(text):\n    return list(dict.fromkeys(text))\n", "return_type_and_multiplicity", _case("aba", expected={"a": 2, "b": 1}), "Returns unique characters without counts."),
            _hard("def most_frequent_character(text):\n    if not text:\n        return None\n    return max(set(text), key=text.count)\n", "aggregation_scope", _case("aab", expected={"a": 2, "b": 1}), "Returns only one key."),
        ),
    ),
    FamilySpec(
        "frequency.count_truthy", "frequency", "dev",
        "values is a finite list of built-in JSON-like scalar values.", "Return the count of elements for which bool(value) is true.",
        "Python truth-value rules apply.", "No exception for valid inputs.",
        (
            "def count_truthy_sum(values):\n    return sum(bool(value) for value in values)\n",
            "def count_truthy_for(values):\n    count = 0\n    for value in values:\n        if value:\n            count += 1\n    return count\n",
            "def count_truthy_filter(values):\n    return len([value for value in values if value])\n",
        ),
        (_case([0, 1, "", "x", None], expected=2), _case([], expected=0), _case([False, True], expected=1)),
        (
            _hard("def count_non_none(values):\n    return sum(value is not None for value in values)\n", "predicate_semantics", _case([0, None], expected=0), "Zero is non-None but falsey."),
            _hard("def any_truthy(values):\n    return any(values)\n", "return_type_and_multiplicity", _case([1, 2], expected=2), "Returns presence as bool rather than count."),
        ),
    ),
    FamilySpec(
        "conditionals.leap_year", "conditionals", "dev",
        "year is an integer in the proleptic Gregorian calendar.", "Return whether year is a Gregorian leap year.",
        "Divisibility by 400 overrides the century exclusion.", "No exception for valid inputs.",
        (
            "def leap_year_boolean(year):\n    return year % 400 == 0 or (year % 4 == 0 and year % 100 != 0)\n",
            "def leap_year_branches(year):\n    if year % 400 == 0:\n        return True\n    if year % 100 == 0:\n        return False\n    return year % 4 == 0\n",
            "def leap_year_nested(year):\n    if year % 4 != 0:\n        return False\n    if year % 100 != 0:\n        return True\n    return year % 400 == 0\n",
        ),
        (_case(2000, expected=True), _case(1900, expected=False), _case(2024, expected=True), _case(2023, expected=False)),
        (
            _hard("def leap_year_divisible_by_four(year):\n    return year % 4 == 0\n", "boundary_rule", _case(1900, expected=False), "Misses the century exception."),
            _hard("def days_in_year(year):\n    if year % 400 == 0 or (year % 4 == 0 and year % 100 != 0):\n        return 366\n    return 365\n", "return_type", _case(2024, expected=True), "Returns a day count rather than bool."),
        ),
    ),
    FamilySpec(
        "conditionals.closed_range", "conditionals", "train",
        "value, low, high are integers and low <= high.", "Return whether low <= value <= high.",
        "Both boundaries are inclusive.", "No exception for valid inputs.",
        (
            "def in_closed_range_chain(value, low, high):\n    return low <= value <= high\n",
            "def in_closed_range_branch(value, low, high):\n    if value < low:\n        return False\n    if value > high:\n        return False\n    return True\n",
            "def in_closed_range_not_outside(value, low, high):\n    return not (value < low or value > high)\n",
        ),
        (_case(2, 2, 5, expected=True), _case(5, 2, 5, expected=True), _case(6, 2, 5, expected=False)),
        (
            _hard("def in_open_range(value, low, high):\n    return low < value < high\n", "boundary_condition", _case(2, 2, 5, expected=True), "Excludes both declared boundaries."),
            _hard("def clamp_to_range(value, low, high):\n    return max(low, min(value, high))\n", "return_type", _case(3, 2, 5, expected=True), "Returns a clamped integer rather than membership bool."),
        ),
    ),
    FamilySpec(
        "collections.union_preserve_order", "collections", "train",
        "left and right are finite lists of hashable integers.", "Return unique values from left then right, preserving first occurrence.",
        "Duplicates are removed globally.", "No exception for valid inputs.",
        (
            "def union_order_dict(left, right):\n    return list(dict.fromkeys(left + right))\n",
            "def union_order_seen(left, right):\n    result = []\n    seen = set()\n    for value in left + right:\n        if value not in seen:\n            seen.add(value)\n            result.append(value)\n    return result\n",
            "def union_order_two_phase(left, right):\n    result = []\n    for value in left:\n        if value not in result:\n            result.append(value)\n    for value in right:\n        if value not in result:\n            result.append(value)\n    return result\n",
        ),
        (_case([2, 1, 2], [1, 3], expected=[2, 1, 3]), _case([], [], expected=[]), _case([1], [], expected=[1])),
        (
            _hard("def intersection_order(left, right):\n    return list(dict.fromkeys(value for value in left if value in right))\n", "set_operation", _case([1, 2], [2, 3], expected=[1, 2, 3]), "Computes intersection rather than union."),
            _hard("def concatenate_lists(left, right):\n    return left + right\n", "duplicate_handling", _case([1, 1], [2], expected=[1, 2]), "Keeps duplicate occurrences."),
        ),
    ),
    FamilySpec(
        "collections.merge_dict_right", "collections", "test",
        "left and right are finite dictionaries with hashable keys.", "Return a new merge where right values win conflicts.",
        "Inputs remain unchanged.", "No exception for valid inputs.",
        (
            "def merge_dict_unpack(left, right):\n    return {**left, **right}\n",
            "def merge_dict_update(left, right):\n    result = left.copy()\n    result.update(right)\n    return result\n",
            "def merge_dict_operator(left, right):\n    return left | right\n",
        ),
        (_case({"a": 1}, {"a": 2, "b": 3}, expected={"a": 2, "b": 3}), _case({}, {}, expected={}), _case({"x": 1}, {}, expected={"x": 1})),
        (
            _hard("def merge_dict_left_wins(left, right):\n    return {**right, **left}\n", "conflict_precedence", _case({"a": 1}, {"a": 2}, expected={"a": 2}), "Left wins conflicting keys."),
            _hard("def common_dictionary_keys(left, right):\n    return [key for key in left if key in right]\n", "return_type_and_scope", _case({"a": 1}, {"a": 2}, expected={"a": 2}), "Returns shared keys instead of merged mapping."),
        ),
    ),
    FamilySpec(
        "algorithms.factorial", "simple_algorithms", "test",
        "n is a non-negative integer.", "Return n factorial, including 0! == 1.",
        "Exact integer arithmetic is used.", "Raise ValueError for negative n.",
        (
            "def factorial_for(n):\n    if n < 0:\n        raise ValueError('negative n')\n    result = 1\n    for value in range(2, n + 1):\n        result *= value\n    return result\n",
            "def factorial_while(n):\n    if n < 0:\n        raise ValueError('negative n')\n    result = 1\n    value = n\n    while value > 1:\n        result *= value\n        value -= 1\n    return result\n",
            "def factorial_recursive(n):\n    if n < 0:\n        raise ValueError('negative n')\n    if n < 2:\n        return 1\n    return n * factorial_recursive(n - 1)\n",
        ),
        (_case(0, expected=1), _case(5, expected=120), _case(-1, exception="ValueError")),
        (
            _hard("def triangular_number(n):\n    if n < 0:\n        raise ValueError('negative n')\n    return n * (n + 1) // 2\n", "algorithm_semantics", _case(4, expected=24), "Can coincide with factorial at 3 but computes a triangular number."),
            _hard("def factorial_positive_only(n):\n    if n <= 0:\n        raise ValueError('non-positive n')\n    result = 1\n    for value in range(1, n + 1):\n        result *= value\n    return result\n", "boundary_condition", _case(0, expected=1), "Rejects zero although 0! is defined."),
        ),
    ),
    FamilySpec(
        "algorithms.fibonacci", "simple_algorithms", "train",
        "n is a non-negative integer.", "Return F(n) with F(0)=0 and F(1)=1.",
        "Exact integer arithmetic is used.", "Raise ValueError for negative n.",
        (
            "def fibonacci_for(n):\n    if n < 0:\n        raise ValueError('negative n')\n    current = 0\n    following = 1\n    for _ in range(n):\n        current, following = following, current + following\n    return current\n",
            "def fibonacci_while(n):\n    if n < 0:\n        raise ValueError('negative n')\n    a = 0\n    b = 1\n    index = 0\n    while index < n:\n        a, b = b, a + b\n        index += 1\n    return a\n",
            "def fibonacci_recursive(n):\n    if n < 0:\n        raise ValueError('negative n')\n    if n < 2:\n        return n\n    return fibonacci_recursive(n - 1) + fibonacci_recursive(n - 2)\n",
        ),
        (_case(0, expected=0), _case(1, expected=1), _case(7, expected=13), _case(-1, exception="ValueError")),
        (
            _hard("def fibonacci_one_indexed(n):\n    if n < 1:\n        raise ValueError('n below one')\n    a = 1\n    b = 1\n    for _ in range(n - 1):\n        a, b = b, a + b\n    return a\n", "indexing_convention", _case(0, expected=0), "Uses a one-indexed domain and sequence."),
            _hard("def fibonacci_sequence(n):\n    if n < 0:\n        raise ValueError('negative n')\n    result = []\n    a, b = 0, 1\n    for _ in range(n + 1):\n        result.append(a)\n        a, b = b, a + b\n    return result\n", "return_type", _case(3, expected=2), "Returns the prefix list rather than F(n)."),
        ),
    ),
    FamilySpec(
        "validation.simple_email", "validation", "train",
        "text is a string.", "Return true exactly when there is one @, non-empty local/domain, and a dot inside domain not at either edge.",
        "This is intentionally a small benchmark rule, not RFC email validation.", "No exception for valid inputs.",
        (
            "def valid_email_split(text):\n    if text.count('@') != 1:\n        return False\n    local, domain = text.split('@')\n    return bool(local) and '.' in domain and not domain.startswith('.') and not domain.endswith('.')\n",
            "def valid_email_partition(text):\n    local, marker, domain = text.partition('@')\n    if not marker or '@' in domain or not local:\n        return False\n    dot = domain.find('.')\n    return dot > 0 and dot < len(domain) - 1\n",
            "def valid_email_indices(text):\n    at = text.find('@')\n    if at <= 0 or at != text.rfind('@'):\n        return False\n    domain = text[at + 1:]\n    return len(domain) >= 3 and '.' in domain[1:-1]\n",
        ),
        (_case("a@b.co", expected=True), _case("a@b", expected=False), _case("@b.co", expected=False), _case("a@@b.co", expected=False)),
        (
            _hard("def email_has_at(text):\n    return '@' in text\n", "validation_scope", _case("@", expected=False), "Checks only for the separator."),
            _hard("def normalize_email(text):\n    return text.strip().lower()\n", "return_type", _case("A@B.CO", expected=True), "Returns normalized text rather than validity."),
        ),
    ),
    FamilySpec(
        "validation.balanced_parentheses", "validation", "dev",
        "text contains only '(' and ')' characters.", "Return whether parentheses are properly balanced and nested.",
        "The empty string is balanced.", "No exception for valid inputs.",
        (
            "def balanced_parentheses_stack(text):\n    stack = []\n    for char in text:\n        if char == '(':\n            stack.append(char)\n        elif not stack:\n            return False\n        else:\n            stack.pop()\n    return not stack\n",
            "def balanced_parentheses_counter(text):\n    balance = 0\n    for char in text:\n        if char == '(':\n            balance += 1\n        else:\n            balance -= 1\n        if balance < 0:\n            return False\n    return balance == 0\n",
            "def balanced_parentheses_reduce(text):\n    previous = None\n    current = text\n    while previous != current:\n        previous = current\n        current = current.replace('()', '')\n    return current == ''\n",
        ),
        (_case("(())()", expected=True), _case(")(", expected=False), _case("(()", expected=False), _case("", expected=True)),
        (
            _hard("def parentheses_counts_equal(text):\n    return text.count('(') == text.count(')')\n", "ordering_and_nesting", _case(")(", expected=False), "Equal counts do not ensure valid prefix balance."),
            _hard("def parenthesis_max_depth(text):\n    depth = 0\n    maximum = 0\n    for char in text:\n        depth += 1 if char == '(' else -1\n        maximum = max(maximum, depth)\n    return maximum\n", "return_type", _case("()", expected=True), "Returns depth instead of validity."),
        ),
    ),
)


def all_sources() -> tuple[str, ...]:
    """Return all 120 snippets in stable family/role order."""
    snippets: list[str] = []
    for family in FAMILIES:
        snippets.extend(family.equivalent_sources)
        snippets.extend(variant.source for variant in family.hard_variants)
    return tuple(snippets)
