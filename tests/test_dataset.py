import json
from dataclasses import replace
from pathlib import Path

import pytest

from codematch.dataset import (
    FunctionRecord,
    ParameterRecord,
    QrelRecord,
    QueryRecord,
    SourceReference,
    detect_split_leakage,
    read_jsonl,
    source_sha256,
    validate_dataset,
    write_jsonl,
)


def make_function(
    function_id="f1",
    *,
    source_code="def f(x):\n    return x\n",
    split="sanity",
    family_id="identity",
    duplicate_group_id=None,
):
    return FunctionRecord(
        function_id=function_id,
        language="python",
        name=function_id,
        qualified_name=function_id,
        source_code=source_code,
        parameters=(ParameterRecord("x", 0),),
        source=SourceReference(
            kind="experiment",
            dataset="test",
            path="fixture.py",
            start_line=1,
            end_line=2,
        ),
        split=split,
        family_id=family_id,
        duplicate_group_id=duplicate_group_id,
        content_sha256=source_sha256(source_code),
        metadata={"fixture": True},
    )


def write_valid_dataset(directory: Path):
    left = make_function("f1")
    right = make_function(
        "f2", source_code="def g(x):\n    return x + 1\n", family_id="increment"
    )
    query = QueryRecord("q1", left.function_id, "sanity", left.family_id)
    qrel = QrelRecord(
        "r1", "q1", right.function_id, "non_equivalent", "integer inputs", 0
    )
    write_jsonl(directory / "corpus.jsonl", [left.to_dict(), right.to_dict()])
    write_jsonl(directory / "queries.jsonl", [query.to_dict()])
    write_jsonl(directory / "qrels.jsonl", [qrel.to_dict()])
    return left, right, query, qrel


def error_codes(report):
    return {issue.code for issue in report.errors}


def test_function_record_round_trip_preserves_source_and_parameters():
    record = make_function()
    restored = FunctionRecord.from_dict(record.to_dict())
    assert restored == record
    assert restored.parameters[0].name == "x"
    assert restored.source.path == "fixture.py"


def test_jsonl_reader_rejects_malformed_json(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text('{"function_id": "f1"}\n{broken}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="invalid JSON"):
        read_jsonl(path)


def test_validator_accepts_consistent_dataset(tmp_path):
    write_valid_dataset(tmp_path)
    report = validate_dataset(tmp_path)
    assert report.valid
    assert report.counts == {"functions": 2, "queries": 1, "qrels": 1, "unknown_qrels": 0}


def test_validator_catches_missing_id(tmp_path):
    _, _, _, qrel = write_valid_dataset(tmp_path)
    invalid = qrel.to_dict()
    invalid.pop("qrel_id")
    write_jsonl(tmp_path / "qrels.jsonl", [invalid])
    report = validate_dataset(tmp_path)
    assert "invalid_record" in error_codes(report)


def test_validator_catches_invalid_label(tmp_path):
    _, _, _, qrel = write_valid_dataset(tmp_path)
    invalid = qrel.to_dict()
    invalid["label"] = "maybe"
    write_jsonl(tmp_path / "qrels.jsonl", [invalid])
    report = validate_dataset(tmp_path)
    assert "invalid_record" in error_codes(report)


def test_validator_catches_duplicate_records(tmp_path):
    left, _, _, _ = write_valid_dataset(tmp_path)
    write_jsonl(tmp_path / "corpus.jsonl", [left.to_dict(), left.to_dict()])
    report = validate_dataset(tmp_path)
    assert "duplicate_id" in error_codes(report)


def test_validator_catches_dangling_query_and_corpus_references(tmp_path):
    left, right, _, _ = write_valid_dataset(tmp_path)
    query = QueryRecord("q1", "missing-function", "sanity", left.family_id)
    qrel = QrelRecord(
        "r1", "missing-query", "missing-corpus", "unknown", "insufficient evidence", None
    )
    write_jsonl(tmp_path / "queries.jsonl", [query.to_dict()])
    write_jsonl(tmp_path / "qrels.jsonl", [qrel.to_dict()])
    report = validate_dataset(tmp_path)
    assert {
        "missing_function_reference",
        "missing_query_reference",
        "missing_corpus_reference",
    } <= error_codes(report)


def test_validator_reports_broken_jsonl_without_crashing(tmp_path):
    write_valid_dataset(tmp_path)
    (tmp_path / "queries.jsonl").write_text("not json\n", encoding="utf-8")
    report = validate_dataset(tmp_path)
    assert not report.valid
    assert "invalid_jsonl" in error_codes(report)


def test_split_leakage_detects_family_and_declared_duplicates():
    train = make_function(
        "train-f", split="train", family_id="same-family", duplicate_group_id="dup-1"
    )
    test = make_function(
        "test-f",
        source_code="def h(x):\n    return x\n",
        split="test",
        family_id="same-family",
        duplicate_group_id="dup-1",
    )
    codes = {issue.code for issue in detect_split_leakage([train, test])}
    assert "family_split_leakage" in codes
    assert "duplicate_group_split_leakage" in codes


def test_split_leakage_detects_identical_source_across_splits():
    train = make_function("train-f", split="train", family_id="family-a")
    test = replace(train, function_id="test-f", split="test", family_id="family-b")
    codes = {issue.code for issue in detect_split_leakage([train, test])}
    assert "exact_duplicate_split_leakage" in codes
