"""One-command real CodeT5+ Experiment 03 pipeline."""

from __future__ import annotations

import argparse
import json
import os
import platform
import time
from pathlib import Path
from typing import Any, Sequence

# These must be set before transformers/huggingface_hub are imported.
ROOT = Path(__file__).resolve().parents[2]
RUNTIME_HF_CACHE = ROOT / ".runtime_cache" / "huggingface"
RUNTIME_HF_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("HF_HOME", str(RUNTIME_HF_CACHE))
os.environ.setdefault("HF_MODULES_CACHE", str(RUNTIME_HF_CACHE / "modules"))

from .codet5p_adapter import CodeT5P110MEmbeddingAdapter, run_real_smoke_test
from .embedding_experiment import DEFAULT_DATASET, DEFAULT_RESULTS, run_embedding_experiment
from .model_assets import CODET5P_REVISION, build_model_manifest, ensure_pinned_snapshot


DEFAULT_MODEL_DIR = ROOT / "models" / "codet5p-110m-embedding" / CODET5P_REVISION


def _environment() -> dict[str, Any]:
    import numpy
    import psutil
    import torch
    import transformers

    memory = psutil.virtual_memory()
    process = psutil.Process()
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "processor": platform.processor() or "not reported by platform",
        "logical_cpu_count": psutil.cpu_count(logical=True),
        "physical_cpu_count": psutil.cpu_count(logical=False),
        "total_physical_memory_bytes": memory.total,
        "process_rss_bytes_at_manifest": process.memory_info().rss,
        "cuda_available": torch.cuda.is_available(),
        "cuda_device_count": torch.cuda.device_count(),
        "device_used": "cpu",
        "versions": {
            "numpy": numpy.__version__,
            "torch": torch.__version__,
            "transformers": transformers.__version__,
        },
        "cache_environment": {
            "HF_HOME": os.environ["HF_HOME"],
            "HF_MODULES_CACHE": os.environ["HF_MODULES_CACHE"],
        },
    }


def run_pipeline(
    *,
    dataset_dir: Path = DEFAULT_DATASET,
    results_dir: Path = DEFAULT_RESULTS,
    model_dir: Path = DEFAULT_MODEL_DIR,
    allow_download: bool = False,
    batch_size: int = 8,
) -> dict[str, Any]:
    overall_started = time.perf_counter()
    results_dir.mkdir(parents=True, exist_ok=True)
    stages: list[dict[str, Any]] = []

    started = time.perf_counter()
    ensure_pinned_snapshot(model_dir, allow_download=allow_download)
    model_manifest = build_model_manifest(model_dir)
    review = model_manifest["security"]["custom_code_review"]
    if not review["approved_for_pinned_local_experiment"]:
        raise RuntimeError("pinned model custom-code security review failed")
    stages.append(
        {
            "stage": "pinned_model_artifact_validation",
            "status": "passed",
            "duration_seconds": time.perf_counter() - started,
            "revision": model_manifest["revision"],
            "artifact_count": model_manifest["artifact_count"],
        }
    )

    started = time.perf_counter()
    adapter = CodeT5P110MEmbeddingAdapter(
        model_dir, batch_size=batch_size, max_length=360, device="cpu"
    )
    stages.append(
        {
            "stage": "real_model_load",
            "status": "passed",
            "duration_seconds": time.perf_counter() - started,
            "adapter_load_seconds": adapter.load_seconds,
        }
    )

    started = time.perf_counter()
    smoke = run_real_smoke_test(adapter)
    stages.append(
        {
            "stage": "real_cpu_smoke_dimension_norm_batch_single",
            "status": "passed",
            "duration_seconds": time.perf_counter() - started,
            "dimension": smoke["dimension"],
            "max_batch_single_absolute_delta": smoke[
                "max_batch_single_absolute_delta"
            ],
        }
    )
    (results_dir / "real_model_smoke_test.json").write_text(
        json.dumps(smoke, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    model_manifest["adapter"] = adapter.info.to_dict()
    model_manifest["environment"] = _environment()
    model_manifest["experiment_settings"] = {
        "batch_size": batch_size,
        "max_length": 360,
        "dtype": "float32",
        "device": "cpu",
        "source_preprocessing": "unaltered FunctionRecord.source_code",
        "pooling": "official model CLS token projection",
        "normalization": "official F.normalize plus CodeMatch L2 validation",
        "test_split_used_for_tuning": False,
    }
    (results_dir / "model_manifest.json").write_text(
        json.dumps(model_manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    started = time.perf_counter()
    experiment = run_embedding_experiment(
        adapter,
        dataset_dir=dataset_dir,
        results_dir=results_dir,
        model_manifest=model_manifest,
        smoke_test=smoke,
    )
    stages.append(
        {
            "stage": "real_embedding_full_corpus_ranking_and_evaluation",
            "status": "passed",
            "duration_seconds": time.perf_counter() - started,
            "function_count": experiment["dataset"]["function_count"],
            "comparison_count": experiment["dataset"]["comparisons"],
            "cache_hit": experiment["cache"]["hit"],
        }
    )

    output = results_dir / "embedding_pipeline_run.json"
    result = {
        "pipeline": (
            "Frozen Dataset -> Pinned CodeT5+ -> Real CPU Smoke -> Embeddings/Cache -> "
            "Exact Cosine Full Ranking -> General/Strict Evaluation -> AST Comparison"
        ),
        "status": "passed",
        "real_model_executed": True,
        "fake_adapter_used_for_results": False,
        "dataset_dir": str(dataset_dir.resolve()),
        "model_dir": str(model_dir.resolve()),
        "results_dir": str(results_dir.resolve()),
        "total_duration_seconds": time.perf_counter() - overall_started,
        "stages": stages,
        "result_files": sorted(
            str(path.resolve()) for path in results_dir.rglob("*") if path.is_file()
        ),
    }
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    print(f"Pipeline result: {output.resolve()}")
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--allow-download", action="store_true")
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args(argv)
    run_pipeline(
        dataset_dir=args.dataset,
        results_dir=args.results,
        model_dir=args.model_dir,
        allow_download=args.allow_download,
        batch_size=args.batch_size,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
