"""One-command Experiment 02 expanded dataset-to-evaluation pipeline."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any, Sequence

from .dataset import validate_dataset
from .expanded_ast_experiment import DEFAULT_RESULTS, run_experiment
from .expanded_benchmark import DEFAULT_OUTPUT, build_dataset
from .functional_validation import validate_functions


def run_pipeline(dataset_dir: Path, results_dir: Path) -> dict[str, Any]:
    started = time.perf_counter()
    stages: list[dict[str, Any]] = []

    stage_started = time.perf_counter()
    manifest = build_dataset(dataset_dir)
    stages.append(
        {
            "stage": "dataset_and_function_extraction",
            "status": "passed",
            "duration_seconds": time.perf_counter() - stage_started,
            "counts": manifest["counts"],
        }
    )

    stage_started = time.perf_counter()
    validation = validate_dataset(dataset_dir)
    validation.raise_for_errors()
    stages.append(
        {
            "stage": "dataset_validation_and_leakage_checks",
            "status": "passed",
            "duration_seconds": time.perf_counter() - stage_started,
            "counts": validation.counts,
            "warning_count": len(validation.warnings),
        }
    )

    stage_started = time.perf_counter()
    functional = validate_functions(dataset_dir, results_dir)
    stages.append(
        {
            "stage": "controlled_functional_validation",
            "status": "passed",
            "duration_seconds": time.perf_counter() - stage_started,
            "summary": functional["summary"],
        }
    )

    stage_started = time.perf_counter()
    experiment = run_experiment(dataset_dir, results_dir)
    stages.append(
        {
            "stage": "ast_similarity_full_corpus_ranking_and_evaluation",
            "status": "passed",
            "duration_seconds": time.perf_counter() - stage_started,
            "comparison_count_per_method": experiment["dataset"]["comparison_count_per_method"],
        }
    )

    result = {
        "pipeline": (
            "Dataset -> Function Extraction/Loading -> AST Similarity -> "
            "Candidate Ranking -> Evaluation -> Result Files"
        ),
        "status": "passed",
        "embedding_model_used": False,
        "total_duration_seconds": time.perf_counter() - started,
        "stages": stages,
        "dataset_dir": str(dataset_dir.resolve()),
        "results_dir": str(results_dir.resolve()),
        "result_files": sorted(
            str(path.resolve()) for path in results_dir.iterdir() if path.is_file()
        ),
    }
    results_dir.mkdir(parents=True, exist_ok=True)
    output = results_dir / "pipeline_run.json"
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    args = parser.parse_args(argv)
    result = run_pipeline(args.dataset, args.results)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    print(f"Pipeline result: {(args.results / 'pipeline_run.json').resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
