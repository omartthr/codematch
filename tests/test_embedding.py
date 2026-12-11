import json

import numpy as np
import pytest

from codematch.embedding import (
    DeterministicFakeAdapter,
    EmbeddingAdapter,
    EmbeddingError,
    EmbeddingModelInfo,
    exact_cosine_scores,
)
from codematch.embedding_cache import (
    EmbeddingCacheKey,
    load_embedding_cache,
    save_embedding_cache,
)


class BrokenAdapter(EmbeddingAdapter):
    def __init__(self, output):
        self.output = output
        self._info = EmbeddingModelInfo(
            adapter_id="broken",
            model_id="fixture/broken",
            revision="v1",
            dimension=2,
            dtype="float32",
            max_length=None,
            pooling="fixture",
            normalization="fixture",
            preprocessing="fixture",
            device="cpu",
            trust_remote_code=False,
            library_versions={},
        )

    @property
    def info(self):
        return self._info

    def _encode_batch(self, source_codes):
        return self.output


def make_key(adapter, corpus_hash="a" * 64):
    return EmbeddingCacheKey.create(
        dataset_id="fixture-v1",
        corpus_sha256=corpus_hash,
        function_ids=["a", "b"],
        model_info=adapter.info,
    )


def test_fake_adapter_dimension_finite_norm_and_single_batch_consistency():
    adapter = DeterministicFakeAdapter(dimension=16)
    sources = ["def a():\n    return 1\n", "def b(x):\n    return x + 1\n"]
    batch = adapter.encode_batch(sources)

    assert batch.shape == (2, 16)
    assert batch.dtype == np.float32
    assert np.isfinite(batch).all()
    assert np.allclose(np.linalg.norm(batch, axis=1), 1.0)
    assert np.allclose(batch[0], adapter.encode(sources[0]))
    assert np.allclose(batch[1], adapter.encode(sources[1]))


@pytest.mark.parametrize(
    "output,match",
    [
        (np.array([[1.0, np.nan]], dtype=np.float32), "NaN"),
        (np.array([[0.0, 0.0]], dtype=np.float32), "zero-norm"),
        (np.array([[1.0, 2.0, 3.0]], dtype=np.float32), "shape"),
    ],
)
def test_adapter_rejects_non_finite_zero_and_wrong_dimension(output, match):
    with pytest.raises(EmbeddingError, match=match):
        BrokenAdapter(output).encode("def f(): pass")


def test_exact_cosine_scores_are_numeric_and_deterministic():
    query = np.array([1.0, 0.0], dtype=np.float32)
    matrix = np.array([[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0]], dtype=np.float32)
    first = exact_cosine_scores(query, ["same", "orthogonal", "opposite"], matrix)
    second = exact_cosine_scores(query, ["same", "orthogonal", "opposite"], matrix)
    assert first == second == {"same": 1.0, "orthogonal": 0.0, "opposite": -1.0}


def test_cache_round_trip_and_hash_validation(tmp_path):
    adapter = DeterministicFakeAdapter(dimension=8)
    ids = ["a", "b"]
    vectors = adapter.encode_batch(["def a(): pass", "def b(): pass"])
    key = make_key(adapter)
    manifest = save_embedding_cache(
        tmp_path, key=key, function_ids=ids, vectors=vectors, model_info=adapter.info
    )
    loaded = load_embedding_cache(
        tmp_path,
        expected_key=key,
        expected_function_ids=ids,
        expected_dimension=8,
    )
    assert loaded is not None
    restored, restored_manifest = loaded
    assert np.allclose(restored, vectors)
    assert restored_manifest == manifest

    vector_path = tmp_path / "embeddings.npz"
    vector_path.write_bytes(vector_path.read_bytes() + b"tampered")
    with pytest.raises(EmbeddingError, match="hash"):
        load_embedding_cache(
            tmp_path,
            expected_key=key,
            expected_function_ids=ids,
            expected_dimension=8,
        )


def test_cache_invalidation_for_dataset_model_and_id_changes(tmp_path):
    adapter = DeterministicFakeAdapter(dimension=8)
    ids = ["a", "b"]
    vectors = adapter.encode_batch(["def a(): pass", "def b(): pass"])
    key = make_key(adapter)
    save_embedding_cache(
        tmp_path, key=key, function_ids=ids, vectors=vectors, model_info=adapter.info
    )

    changed_dataset = make_key(adapter, corpus_hash="b" * 64)
    assert load_embedding_cache(
        tmp_path,
        expected_key=changed_dataset,
        expected_function_ids=ids,
        expected_dimension=8,
    ) is None

    changed_model = DeterministicFakeAdapter(dimension=8, revision="fake-v2")
    assert load_embedding_cache(
        tmp_path,
        expected_key=make_key(changed_model),
        expected_function_ids=ids,
        expected_dimension=8,
    ) is None

    assert load_embedding_cache(
        tmp_path,
        expected_key=key,
        expected_function_ids=["b", "a"],
        expected_dimension=8,
    ) is None


def test_model_info_fingerprint_is_stable_and_revision_sensitive():
    first = DeterministicFakeAdapter(revision="one").info
    second = DeterministicFakeAdapter(revision="one").info
    third = DeterministicFakeAdapter(revision="two").info
    assert first.fingerprint() == second.fingerprint()
    assert first.fingerprint() != third.fingerprint()
