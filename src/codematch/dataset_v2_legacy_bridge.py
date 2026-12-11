"""Read-only bridge importing Experiment 02 expanded_v1 families into Dataset v2.

This module NEVER modifies expanded_v1 files. It enriches the 24 carried-over
families (120 functions) with explicit semantic tasks, algorithm strategies,
structured domain kinds, provenance bindings, and collision annotations.
"""

from __future__ import annotations

from typing import Any, Mapping

from .dataset_v2_schema import (
    ContractSpec,
    FamilyV2Spec,
    HardNegativeSpec,
    ImplementationSpec,
)
from .expanded_specs import FAMILIES as LEGACY_FAMILIES
from .parser import parse_python


_CATEGORY_TO_DOMAIN: Mapping[str, str] = {
    "numeric_operations": "numerical_operations",
    "min_max": "numerical_operations",
    "search": "searching",
    "filtering": "filtering_and_aggregation",
    "sorting": "sorting",
    "string_processing": "string_processing",
    "conversion": "parsing_and_validation",
    "frequency": "dictionary_operations",
    "conditionals": "utility_algorithms",
    "collections": "set_operations",
    "simple_algorithms": "combinatorial_algorithms",
    "validation": "parsing_and_validation",
}

_FAMILY_DOMAIN_OVERRIDE: Mapping[str, str] = {
    "conversion.flatten_one_level": "list_manipulation",
    "frequency.count_truthy": "filtering_and_aggregation",
    "conditionals.leap_year": "date_and_time_transformations",
    "collections.merge_dict_right": "dictionary_operations",
}

_FAMILY_DOMAIN_KIND: Mapping[str, str] = {
    "numeric.sum_values": "int_list",
    "numeric.average_values": "int_list_nonempty",
    "minmax.max_values": "int_list_nonempty",
    "minmax.min_values": "int_list_nonempty",
    "search.first_index": "int_list_and_int",
    "search.count_occurrences": "int_list_and_int",
    "filter.even_values": "int_list",
    "filter.positive_values": "int_list",
    "sorting.ascending_copy": "int_list",
    "sorting.unique_preserve_order": "int_list",
    "string.normalize_whitespace": "string",
    "string.palindrome_exact": "string",
    "conversion.strings_to_ints": "int_string_list",
    "conversion.flatten_one_level": "nested_int_list",
    "frequency.character_counts": "string",
    "frequency.count_truthy": "mixed_scalar_list",
    "conditionals.leap_year": "year_int",
    "conditionals.closed_range": "int_triple_range",
    "collections.union_preserve_order": "two_int_lists",
    "collections.merge_dict_right": "two_str_int_dicts",
    "algorithms.factorial": "small_nonneg_int",
    "algorithms.fibonacci": "small_nonneg_int",
    "validation.simple_email": "string",
    "validation.balanced_parentheses": "paren_string",
}

_IMPL_STRATEGY: Mapping[str, str] = {
    "sum_values_builtin": "builtin_aggregation",
    "sum_values_for": "explicit_for_loop",
    "sum_values_while": "while_loop_index",
    "average_values_builtin": "builtin_aggregation",
    "average_values_for": "explicit_for_loop",
    "average_values_while": "while_loop_index",
    "max_values_builtin": "builtin_aggregation",
    "max_values_for": "linear_scan_accumulator",
    "max_values_sorted": "sorting_based",
    "min_values_builtin": "builtin_aggregation",
    "min_values_for": "linear_scan_accumulator",
    "min_values_sorted": "sorting_based",
    "find_first_index_for": "enumerate_linear_scan",
    "find_first_index_while": "while_loop_index",
    "find_first_index_next": "generator_expression",
    "count_occurrences_builtin": "builtin_method",
    "count_occurrences_for": "explicit_for_loop",
    "count_occurrences_sum": "generator_expression",
    "filter_even_comprehension": "list_comprehension",
    "filter_even_for": "explicit_for_loop",
    "filter_even_builtin": "functional_filter",
    "filter_positive_comprehension": "list_comprehension",
    "filter_positive_for": "explicit_for_loop",
    "filter_positive_builtin": "functional_filter",
    "ascending_copy_sorted": "builtin_sorting",
    "ascending_copy_sort": "copy_and_inplace_sort",
    "ascending_copy_insertion": "insertion_sort",
    "unique_order_dict": "dict_fromkeys_dedup",
    "unique_order_seen": "hash_set_tracking",
    "unique_order_membership": "linear_membership_check",
    "normalize_whitespace_split": "split_join_builtin",
    "normalize_whitespace_tokens": "character_tokenizer_loop",
    "normalize_whitespace_scan": "state_machine_scan",
    "palindrome_reverse": "slice_reversal",
    "palindrome_two_pointer": "two_pointer",
    "palindrome_all_pairs": "generator_expression",
    "strings_to_ints_comprehension": "list_comprehension",
    "strings_to_ints_map": "functional_map",
    "strings_to_ints_for": "explicit_for_loop",
    "flatten_comprehension": "nested_comprehension",
    "flatten_extend": "explicit_for_extend",
    "flatten_sum": "builtin_aggregation",
    "character_counts_get": "dict_get_counter",
    "character_counts_set": "set_count_comprehension",
    "character_counts_keys": "explicit_branch_counter",
    "count_truthy_sum": "generator_expression",
    "count_truthy_for": "explicit_for_loop",
    "count_truthy_filter": "list_comprehension",
    "leap_year_boolean": "boolean_expression",
    "leap_year_branches": "early_return_branches",
    "leap_year_nested": "nested_guard_branches",
    "in_closed_range_chain": "chained_comparison",
    "in_closed_range_branch": "early_return_branches",
    "in_closed_range_not_outside": "negated_disjunction",
    "union_order_dict": "dict_fromkeys_dedup",
    "union_order_seen": "hash_set_tracking",
    "union_order_two_phase": "two_phase_linear_membership",
    "merge_dict_unpack": "dict_unpacking",
    "merge_dict_update": "copy_and_update",
    "merge_dict_operator": "dict_union_operator",
    "factorial_for": "explicit_for_loop",
    "factorial_while": "while_loop_countdown",
    "factorial_recursive": "recursive",
    "fibonacci_for": "iterative_tuple_swap",
    "fibonacci_while": "while_loop_index",
    "fibonacci_recursive": "recursive",
    "valid_email_split": "split_predicates",
    "valid_email_partition": "partition_and_find",
    "valid_email_indices": "index_boundary_scan",
    "balanced_parentheses_stack": "stack_iterative",
    "balanced_parentheses_counter": "balance_counter_scan",
    "balanced_parentheses_reduce": "iterative_string_reduction",
}

_HARD_SEMANTIC_TASKS: Mapping[str, tuple[str, str]] = {
    "sum_values_fast": ("numeric.product_values", "explicit_for_loop"),
    "sum_absolute_values": ("numeric.sum_absolute_values", "generator_expression"),
    "average_values_or_zero": ("numeric.average_or_zero", "builtin_aggregation"),
    "midpoint_of_extremes": ("numeric.midrange", "builtin_aggregation"),
    "min_instead_of_max": ("minmax.min_values", "builtin_aggregation"),
    "max_values_or_none": ("minmax.max_or_none", "builtin_aggregation"),
    "max_instead_of_min": ("minmax.max_values", "builtin_aggregation"),
    "min_values_or_zero": ("minmax.min_or_zero", "builtin_aggregation"),
    "contains_target": ("search.contains_target", "membership_operator"),
    "find_last_index": ("search.last_index", "reverse_index_scan"),
    "any_occurrence": ("search.contains_target", "membership_operator"),
    "first_occurrence_index": ("search.first_index", "builtin_index_try_except"),
    "filter_odd_values": ("filter.odd_values", "list_comprehension"),
    "count_even_values": ("aggregation.count_even", "generator_expression"),
    "filter_nonnegative": ("filter.nonnegative_values", "list_comprehension"),
    "count_positive_values": ("aggregation.count_positive", "list_comprehension"),
    "descending_copy": ("sorting.descending_copy", "builtin_sorting"),
    "ascending_in_place": ("sorting.ascending_in_place", "inplace_sort"),
    "unique_sorted": ("sorting.unique_sorted", "set_and_sort"),
    "unique_count": ("aggregation.unique_count", "hash_set_cardinality"),
    "trim_whitespace_only": ("string.trim_whitespace", "builtin_method"),
    "reverse_text": ("string.reverse_text", "slice_reversal"),
    "palindrome_casefold": ("string.palindrome_case_insensitive", "slice_reversal"),
    "reversed_text_value": ("string.reverse_text", "slice_reversal"),
    "strings_to_ints_skip_invalid": ("conversion.strings_to_ints_lossy", "try_except_loop"),
    "ints_to_strings": ("conversion.ints_to_strings", "list_comprehension"),
    "flatten_reverse_groups": ("list.flatten_reverse_groups", "explicit_for_extend"),
    "flattened_item_count": ("aggregation.flattened_count", "generator_expression"),
    "unique_characters": ("string.unique_characters_preserve_order", "dict_fromkeys_dedup"),
    "most_frequent_character": ("frequency.most_frequent_character", "max_by_count"),
    "count_non_none": ("aggregation.count_non_none", "generator_expression"),
    "any_truthy": ("aggregation.any_truthy", "builtin_aggregation"),
    "leap_year_divisible_by_four": ("date.divisible_by_four", "modulo_predicate"),
    "days_in_year": ("date.days_in_year", "boolean_expression"),
    "in_open_range": ("conditionals.open_range", "chained_comparison"),
    "clamp_to_range": ("numeric.clamp_to_range", "nested_min_max"),
    "intersection_order": ("collections.intersection_preserve_order", "dict_fromkeys_filter"),
    "concatenate_lists": ("list.concatenate_lists", "list_concatenation"),
    "merge_dict_left_wins": ("collections.merge_dict_left", "dict_unpacking"),
    "common_dictionary_keys": ("collections.common_dict_keys", "list_comprehension"),
    "triangular_number": ("numeric.triangular_number", "closed_form_formula"),
    "factorial_positive_only": ("algorithms.factorial_positive_only", "explicit_for_loop"),
    "fibonacci_one_indexed": ("algorithms.fibonacci_one_indexed", "iterative_tuple_swap"),
    "fibonacci_sequence": ("algorithms.fibonacci_prefix_sequence", "iterative_sequence_build"),
    "email_has_at": ("validation.contains_at_symbol", "membership_operator"),
    "normalize_email": ("text.normalize_email", "builtin_method"),
    "parentheses_counts_equal": ("validation.parentheses_equal_counts", "builtin_count_compare"),
    "parenthesis_max_depth": ("string.parenthesis_max_depth", "running_depth_scan"),
}

_COLLISION_ANNOTATIONS: Mapping[str, tuple[str, str | None]] = {
    "any_occurrence": (
        "exp06a_collision_1: function-name-only duplicate of contains_target (return target in values); "
        "linked via connected-component split and quarantined as duplicate alias in v2.",
        "legacy_v1_duplicate_alias_of:contains_target",
    ),
    "contains_target": (
        "exp06a_collision_1: canonical representative for shared 'return target in values' implementation; "
        "linked with any_occurrence in same connected component to prevent split leakage.",
        None,
    ),
    "reverse_text": (
        "exp06a_collision_2: canonical representative for shared 'return text[::-1]' implementation; "
        "linked with reversed_text_value in same connected component to prevent split leakage.",
        None,
    ),
    "reversed_text_value": (
        "exp06a_collision_2: function-name-only duplicate of reverse_text (return text[::-1]); "
        "linked via connected-component split and quarantined as duplicate alias in v2.",
        "legacy_v1_duplicate_alias_of:reverse_text",
    ),
    "min_instead_of_max": (
        "exp06a_collision_3: function-name-only duplicate of min_values_builtin (semantic_task=minmax.min_values); "
        "linked via connected-component split across minmax.max_values and minmax.min_values and quarantined as duplicate alias.",
        "legacy_v1_duplicate_alias_of:min_values_builtin",
    ),
    "min_values_builtin": (
        "exp06a_collision_3: canonical representative for shared builtin min(values) implementation; "
        "linked with min_instead_of_max in same connected component.",
        None,
    ),
    "max_instead_of_min": (
        "exp06a_collision_4: function-name-only duplicate of max_values_builtin (semantic_task=minmax.max_values); "
        "linked via connected-component split across minmax.min_values and minmax.max_values and quarantined as duplicate alias.",
        "legacy_v1_duplicate_alias_of:max_values_builtin",
    ),
    "max_values_builtin": (
        "exp06a_collision_4: canonical representative for shared builtin max(values) implementation; "
        "linked with max_instead_of_min in same connected component.",
        None,
    ),
    "unique_characters": (
        "exp06b_alpha_collision_5: alpha-renamed duplicate of unique_order_dict (return list(dict.fromkeys(VAR_0))); "
        "caught by Tree-sitter alpha-normalized AST audit and linked via connected-component split.",
        "legacy_v1_alpha_duplicate_of:unique_order_dict",
    ),
    "unique_order_dict": (
        "exp06b_alpha_collision_5: canonical representative for shared list(dict.fromkeys(VAR_0)) implementation; "
        "linked with unique_characters in same connected component.",
        None,
    ),
}


def build_legacy_v2_families() -> tuple[FamilyV2Spec, ...]:
    """Convert all 24 expanded_v1 families into enriched Dataset v2 specs."""
    specs: list[FamilyV2Spec] = []
    for legacy in LEGACY_FAMILIES:
        domain = _FAMILY_DOMAIN_OVERRIDE.get(
            legacy.family_id,
            _CATEGORY_TO_DOMAIN[legacy.category],
        )
        domain_kind = _FAMILY_DOMAIN_KIND[legacy.family_id]
        contract = ContractSpec(
            domain_kind=domain_kind,
            input_contract=legacy.input_contract,
            output_contract=legacy.output_contract,
            assumptions=legacy.assumptions,
            exception_contract=legacy.exception_behavior,
            mutation_contract="Input arguments must not be mutated.",
            is_finite_domain=False,
        )
        impls: list[ImplementationSpec] = []
        for source in legacy.equivalent_sources:
            fn = parse_python(source).functions[0]
            collision_note, _ = _COLLISION_ANNOTATIONS.get(fn.name, (None, None))
            impls.append(
                ImplementationSpec(
                    name=fn.name,
                    source=source,
                    algorithm_strategy=_IMPL_STRATEGY[fn.name],
                    source_type="carried_from_expanded_v1",
                    license_spdx="LicenseRef-CodeMatch-Research-Fixture",
                    repository_provenance={
                        "origin_artifact": "datasets/experiment_02/expanded_v1/functions.py",
                        "origin_module": "codematch.expanded_specs",
                        "origin_dataset": "codematch_experiment_02_expanded_v1",
                        "origin_revision": "expanded_v1",
                        "legacy_split": legacy.split,
                    },
                    legacy_v1_function_id=f"exp02x:python:{fn.name}",
                    legacy_v1_family_id=legacy.family_id,
                    collision_note=collision_note,
                )
            )
        hards: list[HardNegativeSpec] = []
        for variant in legacy.hard_variants:
            fn = parse_python(variant.source).functions[0]
            sem_task, strategy = _HARD_SEMANTIC_TASKS[fn.name]
            collision_note, quarantine_reason = _COLLISION_ANNOTATIONS.get(fn.name, (None, None))
            mutation_contract = (
                "Mutates the first list argument in place."
                if variant.mismatch_type == "side_effect"
                else "Input arguments must not be mutated."
            )
            hards.append(
                HardNegativeSpec(
                    name=fn.name,
                    source=variant.source,
                    semantic_task=sem_task,
                    algorithm_strategy=strategy,
                    mismatch_type=variant.mismatch_type,
                    counterexample=dict(variant.counterexample),
                    explanation=variant.explanation,
                    output_contract=variant.explanation,
                    exception_contract="Intentionally differs from the family contract on its counterexample.",
                    mutation_contract=mutation_contract,
                    source_type="carried_from_expanded_v1",
                    license_spdx="LicenseRef-CodeMatch-Research-Fixture",
                    repository_provenance={
                        "origin_artifact": "datasets/experiment_02/expanded_v1/functions.py",
                        "origin_module": "codematch.expanded_specs",
                        "origin_dataset": "codematch_experiment_02_expanded_v1",
                        "origin_revision": "expanded_v1",
                        "legacy_split": legacy.split,
                    },
                    legacy_v1_function_id=f"exp02x:python:{fn.name}",
                    legacy_v1_family_id=legacy.family_id,
                    collision_note=collision_note,
                    quarantine_reason=quarantine_reason,
                )
            )
        specs.append(
            FamilyV2Spec(
                family_id=legacy.family_id,
                domain=domain,
                semantic_task=legacy.family_id,
                contract=contract,
                implementations=tuple(impls),
                hard_negatives=tuple(hards),
                cases=tuple(dict(row) for row in legacy.equivalent_cases),
                origin="carried_from_expanded_v1",
            )
        )
    return tuple(specs)
