import json
from pathlib import Path

import numpy as np
import pytest

from codematch.codet5p_adapter import CodeT5P110MEmbeddingAdapter, run_real_smoke_test
from codematch.dataset import load_validated_dataset, read_jsonl
from codematch.embedding import exact_cosine_scores
from codematch.embedding_cache import EmbeddingCacheKey, load_embedding_cache
from codematch.embedding_experiment import (
    DEFAULT_DATASET,
    DEFAULT_RESULTS,
    assert_frozen_dataset,
)
from codematch.evaluation import rank_scores
from codematch.model_assets import (
    CODET5P_MODEL_ID,
    CODET5P_REVISION,
    REQUIRED_MODEL_FILES,
    build_model_manifest,
)


ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models" / "codet5p-110m-embedding" / CODET5P_REVISION


def require_model():
    if not all((MODEL_DIR / name).is_file() for name in REQUIRED_MODEL_FILES):
        pytest.skip("pinned real CodeT5+ snapshot is not installed")


@pytest.fixture(scope="module")
def real_adapter():
    require_model()
    return CodeT5P110MEmbeddingAdapter(MODEL_DIR, batch_size=2)


@pytest.mark.model
def test_real_codet5p_smoke_dimension_norm_finite_and_batch_single(real_adapter):
    result = run_real_smoke_test(real_adapter)
    assert result["passed"] is True
    assert result["real_model"] is True
    assert result["fake_adapter_used"] is False
    assert result["dimension"] == 256
    assert result["finite"] is True
    assert result["max_batch_single_absolute_delta"] <= 1e-5
    assert np.allclose(result["batch_norms"], 1.0, atol=1e-5)


@pytest.mark.model
def test_pinned_revision_artifact_hashes_and_custom_code_review():
    require_model()
    manifest = build_model_manifest(MODEL_DIR)
    assert manifest["model_id"] == CODET5P_MODEL_ID
    assert manifest["revision"] == CODET5P_REVISION
    assert manifest["config_summary"]["embed_dim"] == 256
    assert manifest["security"]["trust_remote_code_required"] is True
    review = manifest["security"]["custom_code_review"]
    assert review["approved_for_pinned_local_experiment"] is True
    assert all(
        not item["dangerous_or_dynamic_calls"] for item in review["files"].values()
    )


def test_frozen_dataset_and_real_result_flags():
    manifest = assert_frozen_dataset(DEFAULT_DATASET)
    assert manifest["counts"] == {"functions": 120, "queries": 24, "qrels": 2856}
    result = json.loads(
        (DEFAULT_RESULTS / "embedding_experiment_results.json").read_text(encoding="utf-8")
    )
    assert result["real_model_executed"] is True
    assert result["fake_adapter_used_for_results"] is False
    assert result["model_info"]["revision"] == CODET5P_REVISION
    assert result["encoding"]["vector_shape"] == [120, 256]
    assert result["encoding"]["all_finite"] is True
    assert result["encoding"]["stats"]["truncated_count"] == 0


def test_cached_real_vectors_reproduce_first_query_ranking_and_exclude_self():
    functions, queries, _ = load_validated_dataset(DEFAULT_DATASET)
    dataset_manifest = assert_frozen_dataset(DEFAULT_DATASET)
    model_manifest = json.loads(
        (DEFAULT_RESULTS / "model_manifest.json").read_text(encoding="utf-8")
    )
    # Reconstruct only the immutable info contract without loading model weights.
    from codematch.embedding import EmbeddingModelInfo

    model_info = EmbeddingModelInfo(**model_manifest["adapter"])
    ids = [item.function_id for item in functions]
    key = EmbeddingCacheKey.create(
        dataset_id=dataset_manifest["dataset_id"],
        corpus_sha256=dataset_manifest["artifacts"]["corpus.jsonl"],
        function_ids=ids,
        model_info=model_info,
    )
    cached = load_embedding_cache(
        DEFAULT_RESULTS / "cache",
        expected_key=key,
        expected_function_ids=ids,
        expected_dimension=256,
    )
    assert cached is not None
    vectors, _ = cached
    by_id = dict(zip(ids, vectors))
    query = queries[0]
    candidate_ids = [item for item in ids if item != query.function_id]
    scores = exact_cosine_scores(
        by_id[query.function_id],
        candidate_ids,
        np.stack([by_id[item] for item in candidate_ids]),
    )
    expected = rank_scores(scores)
    ranking_rows = [
        row for _, row in read_jsonl(DEFAULT_RESULTS / "embedding_rankings.jsonl")
    ]
    stored = next(row for row in ranking_rows if row["query_id"] == query.query_id)
    stored_ids = [item["candidate_id"] for item in stored["candidates"]]
    assert stored_ids == expected
    assert query.function_id not in stored_ids
    assert len(stored_ids) == 119
