"""Deterministic, contract-scoped v1.5 cases for the pinned local fixture."""

from __future__ import annotations

import hashlib
import random
from dataclasses import replace
from typing import Any

from .behavioral_cases import BehavioralCaseFactory
from .behavioral_contracts import BehavioralTestCase, deterministic_json, encode_value
from .dataset import FunctionRecord


CONTRACT_REVISION = "expanded_v1+generator_v1_5"
NUMERIC_LISTS = (
    ("normal_input", [2, 9, 4]),
    ("negative_values", [-5, -1, -9]),
    ("single_element_input", [7]),
    ("duplicate_values", [3, 3, 8, 3]),
    ("boundary_input", [0, 1, -1]),
    ("mutation_sensitive_input", [9, 4, 1]),
    ("normal_input", [5, 5, 5]),
    ("empty_input", []),
)


def domain_kind(record: FunctionRecord) -> str | None:
    contract = (record.input_contract or "").lower()
    if "list of" in contract and ("integers" in contract or "hashable integers" in contract):
        return "integer_list_nonempty" if "non-empty" in contract else "integer_list"
    if " is a string" in contract:
        return "string"
    return None


def input_domain_status(query: FunctionRecord, candidate: FunctionRecord, args: tuple[Any, ...]) -> str:
    kinds = domain_kind(query), domain_kind(candidate)
    if None in kinds or len(args) != 1:
        return "domain_unknown"
    value = args[0]
    valid_list = type(value) is list and all(type(item) is int for item in value)
    valid = [
        type(value) is str if kind == "string"
        else valid_list and (bool(value) or kind == "integer_list")
        for kind in kinds
    ]
    if all(valid):
        return "valid_shared_domain"
    if valid[0]:
        return "query_only_valid"
    if valid[1]:
        return "candidate_only_valid"
    return "out_of_domain"


def domain_relation(query: FunctionRecord, candidate: FunctionRecord) -> str:
    kinds = domain_kind(query), domain_kind(candidate)
    if None in kinds:
        return "domain_unknown"
    if kinds[0] == kinds[1]:
        return "same_declared_domain"
    if "string" in kinds:
        return "disjoint_declared_domains"
    return "different_declared_domains"


def generate_cases(
    factory: BehavioralCaseFactory,
    query: FunctionRecord,
    candidate: FunctionRecord,
    *,
    seed: int = 1506,
) -> tuple[BehavioralTestCase, ...]:
    """Add explicit probes; execute only cases validated in both declared domains."""
    if len(query.parameters) != len(candidate.parameters):
        return ()
    base = list(factory.make_cases(query.function_id, candidate.function_id))
    if not base:
        return ()
    if (domain_kind(query) or "").startswith("integer_list") and (domain_kind(candidate) or "").startswith("integer_list"):
        rng = random.Random(seed)
        extra = list(NUMERIC_LISTS)
        extra.append(("normal_input", rng.sample(range(-20, 21), 4)))
        for category, values in extra:
            prototype = base[0]
            base.append(replace(prototype, args=(values,), category=category, expected=None))
    output: list[BehavioralTestCase] = []
    seen: set[str] = set()
    for case in base:
        key = deterministic_json({"args": encode_value(list(case.args)), "kwargs": encode_value(dict(case.kwargs))})
        if key in seen:
            continue
        seen.add(key)
        status = input_domain_status(query, candidate, case.args)
        # Existing reviewed family cases remain usable when both records have the
        # same declared contract, even when this parser cannot interpret it.
        if status == "domain_unknown" and query.input_contract == candidate.input_contract:
            status = "valid_shared_domain"
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
        output.append(replace(
            case,
            case_id=f"exp06a:{query.name}:{candidate.name}:{digest}",
            in_domain=status == "valid_shared_domain",
            metadata={
                **case.metadata,
                "input_domain_status": status,
                "generation_strategy": "contract_fixture_and_deterministic_probes",
                "generation_seed": seed,
                "contract_revision": CONTRACT_REVISION,
                "expected_observation_scope": "return_type_value_exception_mutation",
            },
        ))
    return tuple(output)
