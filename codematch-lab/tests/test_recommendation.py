from __future__ import annotations

import numpy as np
import pytest

from codematch.dataset import FunctionRecord, ParameterRecord, SourceReference, source_sha256
from codematch.embedding import DeterministicFakeAdapter
from codematch.recommendation import RecommendationEngine, RecommendationError


def _record(function_id: str, source: str, family: str) -> FunctionRecord:
    name = source.split("def ", 1)[1].split("(", 1)[0]
    return FunctionRecord(
        function_id=function_id,
        language="python",
        name=name,
        qualified_name=name,
        source_code=source,
        parameters=(ParameterRecord(name="values", position=0),),
        source=SourceReference(
            kind="experiment",
            dataset="test",
            path="fixture.py",
            start_line=1,
            end_line=2,
        ),
        split="sanity",
        family_id=family,
        content_sha256=source_sha256(source),
        metadata={},
    )


@pytest.fixture
def engine() -> RecommendationEngine:
    adapter = DeterministicFakeAdapter(dimension=16)
    functions = (
        _record("sum", "def sum_values(values):\n    return sum(values)", "sum"),
        _record("max", "def max_value(values):\n    return max(values)", "max"),
        _record("length", "def length(values):\n    return len(values)", "length"),
    )
    vectors = adapter.encode_batch([item.source_code for item in functions])
    return RecommendationEngine(
        adapter=adapter,
        functions=functions,
        corpus_vectors=vectors,
        hybrid_weights={
            "embedding": 0.9,
            "ast": 1 / 30,
            "operator_api": 1 / 30,
            "io_side_effect": 1 / 30,
        },
    )


def test_embedding_recommendation_returns_identical_function_first(engine):
    source = "def sum_values(values):\n    return sum(values)"
    result = engine.recommend(source, top_k=2, method="embedding")
    assert result.query_name == "sum_values"
    assert result.corpus_size == 3
    assert [item.function_id for item in result.items][0] == "sum"
    assert result.items[0].embedding_cosine == pytest.approx(1.0)


def test_hybrid_recommendation_exposes_real_component_scores(engine):
    result = engine.recommend(
        "def total(values):\n    result = 0\n    for value in values:\n        result += value\n    return result",
        top_k=3,
        method="hybrid",
    )
    assert len(result.items) == 3
    assert [item.rank for item in result.items] == [1, 2, 3]
    for item in result.items:
        assert -1.0 <= item.embedding_cosine <= 1.0
        assert 0.0 <= item.hybrid_score <= 1.0
        assert item.source_code.startswith("def ")


@pytest.mark.parametrize(
    "source,match",
    [
        ("", "boş"),
        ("x = 1", "Tam olarak bir"),
        ("def a():\n    pass\n\ndef b():\n    pass", "Tam olarak bir"),
        ("def broken(:\n    pass", "sözdizimi"),
    ],
)
def test_invalid_user_input_is_rejected(engine, source, match):
    with pytest.raises(RecommendationError, match=match):
        engine.recommend(source)


def test_user_function_is_parsed_but_never_executed(engine, tmp_path):
    target = tmp_path / "must_not_exist.txt"
    source = (
        "def dangerous(values):\n"
        f"    open({str(target)!r}, 'w').write('bad')\n"
        "    return values\n"
    )
    result = engine.recommend(source, top_k=1)
    assert len(result.items) == 1
    assert not target.exists()


def test_top_k_and_method_are_validated(engine):
    source = "def f(values):\n    return values"
    with pytest.raises(RecommendationError, match="top_k"):
        engine.recommend(source, top_k=21)
    with pytest.raises(RecommendationError, match="Yöntem"):
        engine.recommend(source, method="magic")


def test_registered_query_can_be_excluded_from_recommendations(engine):
    source = "def sum_values(values):\n    return sum(values)"
    result = engine.recommend(
        source,
        top_k=2,
        method="embedding",
        exclude_function_ids=("sum",),
    )
    assert all(item.function_id != "sum" for item in result.items)
