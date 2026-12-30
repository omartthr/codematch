"""LoRA inference adapter and Experiment 07 Before-vs-After evaluation pipeline.

Loads the pinned base ``Salesforce/codet5p-110m-embedding`` snapshot together
with a trained LoRA adapter directory (produced by ``train_lora_contrastive.py``
on Google Colab T4 GPU or locally), merges the LoRA deltas into the base
``nn.Linear`` layers for zero-overhead CPU inference, and evaluates the model
apples-to-apples against Experiment 06C's frozen baseline on the locked
``expanded_v3`` ``test`` split (both original and function-name-masked).

Run directly after placing the downloaded LoRA folder into ``models/codet5p-110m-lora-exp07``:
    PYTHONPATH=src python -m codematch.experiment07_evaluate
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import torch

from .dataset import load_validated_dataset
from .dataset_v2_schema import sha256_file
from .dataset_v3_builder import DATASET_V3_ID, DEFAULT_V3_OUTPUT
from .embedding import EmbeddingAdapter, EmbeddingError, EmbeddingModelInfo
from .experiment06c_pipeline import (
    DEFAULT_RESULTS_DIR as EXP06C_RESULTS_DIR,
    evaluate_frozen_baseline_on_test_split,
)
from .hard_negative_mining import DEFAULT_MODEL_DIR
from .lora_layers import load_lora_adapter_into_model
from .model_assets import CODET5P_MODEL_ID, CODET5P_REVISION


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LORA_ADAPTER_DIR = ROOT / "models" / "codet5p-110m-lora-exp07"
DEFAULT_EXP07_RESULTS_DIR = ROOT / "results" / "experiment_07_codet5p_lora_multilang"
DEFAULT_EXP07_CACHE_DIR = ROOT / ".runtime_cache" / "exp07_embeddings"


class CodeT5P110MLoRAEmbeddingAdapter(EmbeddingAdapter):
    """CPU/CUDA embedding adapter combining pinned CodeT5+ 110M with merged LoRA weights."""

    def __init__(
        self,
        base_model_dir: Path,
        lora_adapter_dir: Path,
        *,
        batch_size: int = 8,
        max_length: int = 360,
        device: str = "cpu",
        merge_weights: bool = True,
    ) -> None:
        if batch_size <= 0 or max_length <= 0:
            raise ValueError("batch_size and max_length must be positive")
        runtime_cache = ROOT / ".runtime_cache" / "huggingface"
        runtime_cache.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("HF_HOME", str(runtime_cache))
        os.environ.setdefault("HF_MODULES_CACHE", str(runtime_cache / "modules"))

        import transformers
        from transformers import AutoModel, AutoTokenizer

        self.base_model_dir = Path(base_model_dir).resolve()
        self.lora_adapter_dir = Path(lora_adapter_dir).resolve()
        self.batch_size = batch_size
        self.max_length = max_length
        self.device = device
        load_started = time.perf_counter()

        self.tokenizer = AutoTokenizer.from_pretrained(
            str(self.base_model_dir),
            local_files_only=True,
            trust_remote_code=False,
        )
        self.model = AutoModel.from_pretrained(
            str(self.base_model_dir),
            local_files_only=True,
            trust_remote_code=True,
        ).to(dtype=torch.float32)
        self.lora_load_info = load_lora_adapter_into_model(
            self.model,
            self.lora_adapter_dir,
            merge_weights=merge_weights,
            verify_sha256=True,
        )
        self.model.to(device)
        self.model.eval()
        self.load_seconds = time.perf_counter() - load_started

        dimension = int(getattr(self.model.config, "embed_dim", 0))
        if dimension <= 0:
            raise EmbeddingError("CodeT5+ config does not provide a valid embed_dim")

        weights_sha = self.lora_load_info["weights_sha256"]
        self._info = EmbeddingModelInfo(
            adapter_id="codet5p-110m-lora-exp07-v1",
            model_id=f"{CODET5P_MODEL_ID}+lora",
            revision=f"{CODET5P_REVISION}:lora-{weights_sha[:12]}",
            dimension=dimension,
            dtype="float32",
            max_length=max_length,
            pooling="model CLS token -> fine-tuned linear projection",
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

    @property
    def info(self) -> EmbeddingModelInfo:
        return self._info

    def _encode_batch(self, source_codes: Sequence[str]) -> np.ndarray:
        all_rows: list[np.ndarray] = []
        for start in range(0, len(source_codes), self.batch_size):
            batch = list(source_codes[start : start + self.batch_size])
            encoded = self.tokenizer(
                batch,
                padding=True,
                truncation=True,
                max_length=self.max_length,
                return_tensors="pt",
            )
            encoded = {name: tensor.to(self.device) for name, tensor in encoded.items()}
            with torch.inference_mode():
                output = self.model(**encoded)
            if not torch.is_tensor(output):
                raise EmbeddingError(f"unexpected CodeT5+ LoRA output type: {type(output)!r}")
            all_rows.append(output.detach().cpu().to(torch.float32).numpy())
        return np.concatenate(all_rows, axis=0)


def _metric_delta(before: Mapping[str, Any], after: Mapping[str, Any]) -> dict[str, float]:
    keys = ("mrr_at_10", "ndcg_at_10", "recall_at_1", "recall_at_5", "recall_at_10")
    return {
        k: round(float(after.get(k, 0.0)) - float(before.get(k, 0.0)), 4)
        for k in keys
    }


def compute_before_vs_after_comparison(
    baseline_eval: Mapping[str, Any],
    lora_eval: Mapping[str, Any],
) -> dict[str, Any]:
    """Compute structured Before (frozen) vs After (LoRA) deltas across all test slices."""

    def _compare_mode(b_mode: Mapping[str, Any], a_mode: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "overall": {
                "before": b_mode["overall"],
                "after": a_mode["overall"],
                "delta": _metric_delta(b_mode["overall"], a_mode["overall"]),
            },
            "within_language": {
                "before": b_mode["within_language"],
                "after": a_mode["within_language"],
                "delta": _metric_delta(b_mode["within_language"], a_mode["within_language"]),
            },
            "cross_language": {
                "before": b_mode["cross_language"],
                "after": a_mode["cross_language"],
                "delta": _metric_delta(b_mode["cross_language"], a_mode["cross_language"]),
            },
            "by_query_language": {
                lang: {
                    "before": b_mode["by_query_language"][lang],
                    "after": a_mode["by_query_language"][lang],
                    "delta": _metric_delta(
                        b_mode["by_query_language"][lang], a_mode["by_query_language"][lang]
                    ),
                }
                for lang in ("python", "java", "cpp")
            },
            "by_source_dataset": {
                src: {
                    "before": b_mode["by_source_dataset"][src],
                    "after": a_mode["by_source_dataset"][src],
                    "delta": _metric_delta(
                        b_mode["by_source_dataset"][src], a_mode["by_source_dataset"][src]
                    ),
                }
                for src in ("expanded_v2", "humaneval_x", "xlcost_program_level")
            },
        }

    return {
        "original_source": _compare_mode(baseline_eval, lora_eval),
        "function_name_masked": _compare_mode(
            baseline_eval["function_name_masked"],
            lora_eval["function_name_masked"],
        ),
    }


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def run_experiment_07_evaluation(
    *,
    lora_adapter_dir: Path = DEFAULT_LORA_ADAPTER_DIR,
    base_model_dir: Path = DEFAULT_MODEL_DIR,
    dataset_dir: Path = DEFAULT_V3_OUTPUT,
    exp06c_results_dir: Path = EXP06C_RESULTS_DIR,
    results_dir: Path = DEFAULT_EXP07_RESULTS_DIR,
    cache_dir: Path = DEFAULT_EXP07_CACHE_DIR,
    device: str = "cpu",
    adapter_override: EmbeddingAdapter | None = None,
) -> dict[str, Any]:
    """Evaluate trained LoRA adapter on locked expanded_v3 test split vs frozen 06C baseline."""
    started = time.perf_counter()
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)

    baseline_path = Path(exp06c_results_dir) / "baseline_test_evaluation.json"
    if not baseline_path.exists():
        raise FileNotFoundError(
            f"Experiment 06C baseline not found at {baseline_path}. Run Experiment 06C first."
        )
    baseline_eval = json.loads(baseline_path.read_text(encoding="utf-8"))

    functions, queries, qrels = load_validated_dataset(dataset_dir)

    if adapter_override is not None:
        adapter = adapter_override
        lora_meta: dict[str, Any] = {"override": True, "model_id": adapter.info.model_id}
    else:
        adapter = CodeT5P110MLoRAEmbeddingAdapter(
            base_model_dir=base_model_dir,
            lora_adapter_dir=lora_adapter_dir,
            device=device,
            merge_weights=True,
        )
        lora_meta = {
            "override": False,
            "load_seconds": round(adapter.load_seconds, 2),
            "lora_load_info": adapter.lora_load_info,
        }

    lora_test_eval = evaluate_frozen_baseline_on_test_split(
        functions,
        queries,
        qrels,
        adapter=adapter,
        cache_dir=cache_dir,
        dataset_id=f"{DATASET_V3_ID}:exp07_lora",
    )
    comparison = compute_before_vs_after_comparison(baseline_eval, lora_test_eval)

    # Copy training_history.json if present inside the downloaded Colab adapter dir
    training_history_summary: dict[str, Any] | None = None
    hist_path = Path(lora_adapter_dir) / "training_history.json"
    if hist_path.exists():
        hist_data = json.loads(hist_path.read_text(encoding="utf-8"))
        training_history_summary = {
            "best_epoch": hist_data.get("best_epoch"),
            "best_dev_selection_score": hist_data.get("best_dev_selection_score"),
            "total_duration_seconds": hist_data.get("total_duration_seconds"),
            "cuda_device_name": hist_data.get("cuda_device_name"),
            "train_triplets_sha256": hist_data.get("train_triplets_sha256"),
            "dev_triplets_sha256": hist_data.get("dev_triplets_sha256"),
        }
        _write_json(results_dir / "colab_training_history.json", hist_data)

    _write_json(results_dir / "lora_test_evaluation.json", lora_test_eval)
    _write_json(results_dir / "before_vs_after_comparison.json", comparison)

    eval_seconds = round(time.perf_counter() - started, 2)
    metrics = {
        "experiment_id": "experiment_07_codet5p_lora_multilang",
        "dataset_id": DATASET_V3_ID,
        "status": "completed",
        "eval_duration_seconds": eval_seconds,
        "baseline_sha256": sha256_file(baseline_path),
        "adapter_info": adapter.info.to_dict(),
        "lora_meta": lora_meta,
        "training_summary": training_history_summary,
        "headline_original_overall": comparison["original_source"]["overall"],
        "headline_masked_overall": comparison["function_name_masked"]["overall"],
        "headline_masked_humanevalx": comparison["function_name_masked"]["by_source_dataset"]["humaneval_x"],
        "headline_masked_within_language": comparison["function_name_masked"]["within_language"],
        "headline_masked_cross_language": comparison["function_name_masked"]["cross_language"],
    }
    _write_json(results_dir / "metrics.json", metrics)

    artifact_names = [
        "lora_test_evaluation.json",
        "before_vs_after_comparison.json",
        "metrics.json",
    ]
    if (results_dir / "colab_training_history.json").exists():
        artifact_names.append("colab_training_history.json")
    manifest = {
        "experiment_id": "experiment_07_codet5p_lora_multilang",
        "artifact_sha256": {name: sha256_file(results_dir / name) for name in artifact_names},
    }
    _write_json(results_dir / "experiment_manifest.json", manifest)
    return {
        "results_dir": str(results_dir.as_posix()),
        "metrics": metrics,
        "comparison": comparison,
        "manifest": manifest,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate Experiment 07 LoRA adapter vs Experiment 06C frozen baseline."
    )
    parser.add_argument("--lora-dir", type=Path, default=DEFAULT_LORA_ADAPTER_DIR)
    parser.add_argument("--base-model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_V3_OUTPUT)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_EXP07_RESULTS_DIR)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args(argv)

    out = run_experiment_07_evaluation(
        lora_adapter_dir=args.lora_dir,
        base_model_dir=args.base_model_dir,
        dataset_dir=args.dataset_dir,
        results_dir=args.results_dir,
        device=args.device,
    )
    print(json.dumps(out["metrics"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
