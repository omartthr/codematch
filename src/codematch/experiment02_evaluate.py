"""Evaluate the frozen Experiment 01 AST scores with Experiment 02 metrics."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .dataset import load_validated_dataset
from .evaluation import evaluate_rankings, rank_scores
from .experiment import run_experiment
from .experiment02_data import EXPERIMENT_02, function_id, query_id


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "results" / "experiment_02_ast_baselines.json"


def build_ast_rankings() -> dict[str, dict[str, list[str]]]:
    score_fields = {
        "raw_ast": "raw_ast_similarity",
        "normalized_ast": "normalized_ast_similarity",
    }
    scores: dict[str, dict[str, dict[str, float]]] = {
        method: {} for method in score_fields
    }
    for row in run_experiment():
        query = query_id(str(row["function_a"]))
        candidate = function_id(str(row["function_b"]))
        for method, score_field in score_fields.items():
            scores[method].setdefault(query, {})[candidate] = float(row[score_field])
    return {
        method: {
            query: rank_scores(candidate_scores)
            for query, candidate_scores in query_scores.items()
        }
        for method, query_scores in scores.items()
    }


def evaluate_ast_baselines(
    dataset_dir: Path = EXPERIMENT_02,
    output_path: Path | None = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    _, queries, qrels = load_validated_dataset(dataset_dir)
    rankings = build_ast_rankings()
    methods = {
        method: asdict(
            evaluate_rankings(
                method_rankings,
                qrels,
                k_values=(1, 3, 5, 10),
                judged_only=True,
            )
        )
        for method, method_rankings in rankings.items()
    }
    result = {
        "dataset_id": "codematch_experiment_02_sanity_v1",
        "evaluation_scope": {
            "judged_only": True,
            "query_count": len(queries),
            "note": (
                "Unknown and unjudged candidates are excluded. Queries without a "
                "positive judgement are reported but omitted from macro metrics."
            ),
        },
        "methods": methods,
    }
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return result


def main() -> None:
    result = evaluate_ast_baselines()
    for method, metrics in result["methods"].items():
        print(
            f"{method}: MRR={metrics['mrr']:.4f}, "
            f"P@1={metrics['precision_at_k'][1]:.4f}, "
            f"R@3={metrics['recall_at_k'][3]:.4f}, "
            f"NDCG@3={metrics['ndcg_at_k'][3]:.4f}"
        )
    print(f"Rapor: {DEFAULT_OUTPUT}")


if __name__ == "__main__":
    main()
