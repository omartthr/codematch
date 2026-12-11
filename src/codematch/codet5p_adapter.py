"""Pinned CPU adapter for Salesforce CodeT5+ 110M embedding."""

from __future__ import annotations

import os
import platform
import time
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from .embedding import EmbeddingAdapter, EmbeddingError, EmbeddingModelInfo
from .model_assets import CODET5P_MODEL_ID, CODET5P_REVISION


class CodeT5P110MEmbeddingAdapter(EmbeddingAdapter):
    """Real CodeT5+ adapter using the model's CLS projection and normalization."""

    def __init__(
        self,
        model_dir: Path,
        *,
        batch_size: int = 8,
        max_length: int = 360,
        device: str = "cpu",
    ) -> None:
        if batch_size <= 0 or max_length <= 0:
            raise ValueError("batch_size and max_length must be positive")
        if device != "cpu":
            raise ValueError("Experiment 03 adapter is intentionally pinned to CPU")
        runtime_cache = Path(__file__).resolve().parents[2] / ".runtime_cache" / "huggingface"
        runtime_cache.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("HF_HOME", str(runtime_cache))
        os.environ.setdefault("HF_MODULES_CACHE", str(runtime_cache / "modules"))
        try:
            import torch
            import transformers
            from transformers import AutoModel, AutoTokenizer
        except ImportError as exc:
            raise EmbeddingError(
                "CodeT5+ requires torch and transformers; install requirements-embedding.txt"
            ) from exc

        self.model_dir = model_dir.resolve()
        self.batch_size = batch_size
        self.max_length = max_length
        self.device = device
        self._torch = torch
        load_started = time.perf_counter()
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(
                str(self.model_dir),
                local_files_only=True,
                trust_remote_code=False,
            )
            self.model = AutoModel.from_pretrained(
                str(self.model_dir),
                local_files_only=True,
                trust_remote_code=True,
                dtype=torch.float32,
            ).to(device)
        except Exception as exc:
            raise EmbeddingError(f"failed to load pinned CodeT5+ snapshot: {exc}") from exc
        self.model.eval()
        dimension = int(getattr(self.model.config, "embed_dim", 0))
        if dimension <= 0:
            raise EmbeddingError("CodeT5+ config does not provide a valid embed_dim")
        self.load_seconds = time.perf_counter() - load_started
        self._info = EmbeddingModelInfo(
            adapter_id="codet5p-110m-embedding-v1",
            model_id=CODET5P_MODEL_ID,
            revision=CODET5P_REVISION,
            dimension=dimension,
            dtype="float32",
            max_length=max_length,
            pooling="model CLS token -> learned linear projection",
            normalization="model internal L2 + CodeMatch validation/re-normalization",
            preprocessing="original FunctionRecord.source_code; tokenizer truncation/padding",
            device=device,
            trust_remote_code=True,
            library_versions={
                "python": platform.python_version(),
                "numpy": np.__version__,
                "torch": torch.__version__,
                "transformers": transformers.__version__,
            },
        )
        self.last_run_stats: dict[str, Any] = {}

    @property
    def info(self) -> EmbeddingModelInfo:
        return self._info

    def _encode_batch(self, source_codes: Sequence[str]) -> np.ndarray:
        all_rows: list[np.ndarray] = []
        token_counts: list[int] = []
        batch_durations: list[float] = []
        inference_started = time.perf_counter()
        for start in range(0, len(source_codes), self.batch_size):
            batch = list(source_codes[start : start + self.batch_size])
            token_counts.extend(
                len(self.tokenizer(code, add_special_tokens=True, truncation=False)["input_ids"])
                for code in batch
            )
            encoded = self.tokenizer(
                batch,
                padding=True,
                truncation=True,
                max_length=self.max_length,
                return_tensors="pt",
            )
            encoded = {name: tensor.to(self.device) for name, tensor in encoded.items()}
            batch_started = time.perf_counter()
            with self._torch.inference_mode():
                output = self.model(**encoded)
            batch_durations.append(time.perf_counter() - batch_started)
            if not self._torch.is_tensor(output):
                raise EmbeddingError(f"unexpected CodeT5+ output type: {type(output)!r}")
            all_rows.append(output.detach().cpu().to(self._torch.float32).numpy())
        vectors = np.concatenate(all_rows, axis=0)
        self.last_run_stats = {
            "input_count": len(source_codes),
            "batch_size": self.batch_size,
            "batch_count": len(batch_durations),
            "max_length": self.max_length,
            "token_count_min": min(token_counts),
            "token_count_max": max(token_counts),
            "token_count_mean": sum(token_counts) / len(token_counts),
            "truncated_count": sum(count > self.max_length for count in token_counts),
            "inference_seconds": time.perf_counter() - inference_started,
            "batch_inference_seconds": batch_durations,
        }
        return vectors


def run_real_smoke_test(adapter: CodeT5P110MEmbeddingAdapter) -> dict[str, Any]:
    """Verify the real model before any benchmark-scale inference is allowed."""
    sources = (
        "def add(a, b):\n    return a + b\n",
        "def subtract(a, b):\n    return a - b\n",
    )
    batch = adapter.encode_batch(sources)
    batch_stats = dict(adapter.last_run_stats)
    singles = np.stack([adapter.encode(source) for source in sources])
    dimensions_ok = batch.shape == (2, 256) == singles.shape
    batch_norms = np.linalg.norm(batch, axis=1)
    single_norms = np.linalg.norm(singles, axis=1)
    norms_ok = bool(
        np.allclose(batch_norms, 1.0, atol=1e-5)
        and np.allclose(single_norms, 1.0, atol=1e-5)
    )
    max_batch_single_delta = float(np.max(np.abs(batch - singles)))
    batch_single_ok = max_batch_single_delta <= 1e-5
    finite_ok = bool(np.isfinite(batch).all() and np.isfinite(singles).all())
    passed = dimensions_ok and norms_ok and batch_single_ok and finite_ok
    result = {
        "passed": passed,
        "real_model": True,
        "fake_adapter_used": False,
        "dimension": int(batch.shape[1]),
        "batch_shape": list(batch.shape),
        "single_shape": list(singles.shape),
        "batch_norms": batch_norms.tolist(),
        "single_norms": single_norms.tolist(),
        "max_batch_single_absolute_delta": max_batch_single_delta,
        "batch_single_tolerance": 1e-5,
        "finite": finite_ok,
        "add_subtract_cosine": float(batch[0] @ batch[1]),
        "model_load_seconds": adapter.load_seconds,
        "batch_run_stats": batch_stats,
    }
    if not passed:
        raise EmbeddingError(f"real CodeT5+ smoke test failed: {result!r}")
    return result
