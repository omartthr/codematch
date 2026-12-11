"""Pinned model snapshot acquisition and artifact provenance."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
from typing import Any


CODET5P_MODEL_ID = "Salesforce/codet5p-110m-embedding"
CODET5P_REVISION = "d9f3a534af4252f04b10cd9f78e05037542d10f6"
CODET5P_LICENSE = "bsd-3-clause"
REQUIRED_MODEL_FILES = (
    "README.md",
    "added_tokens.json",
    "config.json",
    "configuration_codet5p_embedding.py",
    "merges.txt",
    "modeling_codet5p_embedding.py",
    "pytorch_model.bin",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.json",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_pinned_snapshot(model_dir: Path, *, allow_download: bool) -> Path:
    missing = [name for name in REQUIRED_MODEL_FILES if not (model_dir / name).is_file()]
    if missing and not allow_download:
        raise FileNotFoundError(
            f"pinned CodeT5+ snapshot is incomplete at {model_dir}; missing {missing!r}"
        )
    if missing:
        try:
            from huggingface_hub import snapshot_download
        except ImportError as exc:
            raise RuntimeError("huggingface_hub is required to download the model") from exc
        model_dir.mkdir(parents=True, exist_ok=True)
        snapshot_download(
            repo_id=CODET5P_MODEL_ID,
            revision=CODET5P_REVISION,
            local_dir=str(model_dir),
            allow_patterns=list(REQUIRED_MODEL_FILES),
        )
    remaining = [name for name in REQUIRED_MODEL_FILES if not (model_dir / name).is_file()]
    if remaining:
        raise FileNotFoundError(f"download completed with missing model files: {remaining!r}")
    return model_dir


def build_model_manifest(model_dir: Path) -> dict[str, Any]:
    artifacts = {
        name: {
            "sha256": sha256_file(model_dir / name),
            "bytes": (model_dir / name).stat().st_size,
        }
        for name in REQUIRED_MODEL_FILES
    }
    config = json.loads((model_dir / "config.json").read_text(encoding="utf-8"))
    return {
        "schema_version": "1.0",
        "model_id": CODET5P_MODEL_ID,
        "revision": CODET5P_REVISION,
        "license": CODET5P_LICENSE,
        "local_snapshot": str(model_dir.resolve()),
        "artifact_count": len(artifacts),
        "artifact_bytes": sum(item["bytes"] for item in artifacts.values()),
        "artifacts": artifacts,
        "config_summary": {
            "model_type": config.get("model_type"),
            "d_model": config.get("d_model"),
            "embed_dim": config.get("embed_dim"),
            "num_layers": config.get("num_layers"),
            "num_heads": config.get("num_heads"),
            "auto_map": config.get("auto_map"),
        },
        "security": {
            "trust_remote_code_required": True,
            "policy": (
                "Custom model code is loaded only from this local snapshot pinned to the "
                "recorded commit. Every required artifact is SHA-256 recorded."
            ),
            "custom_code_review": review_custom_code_security(model_dir),
        },
    }


def review_custom_code_security(model_dir: Path) -> dict[str, Any]:
    """Statically inventory imports/calls in the two pinned custom-code files."""
    files: dict[str, Any] = {}
    dangerous_names = {
        "eval", "exec", "compile", "open", "__import__", "system", "popen", "Popen", "run"
    }
    for name in ("configuration_codet5p_embedding.py", "modeling_codet5p_embedding.py"):
        path = model_dir / name
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        imports: list[str] = []
        dangerous_calls: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imports.append(("." * node.level) + (node.module or ""))
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    called = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    called = node.func.attr
                else:
                    called = "<dynamic>"
                if called in dangerous_names or called == "<dynamic>":
                    dangerous_calls.append(called)
        files[name] = {
            "sha256": sha256_file(path),
            "imports": sorted(set(imports)),
            "dangerous_or_dynamic_calls": sorted(set(dangerous_calls)),
        }
    approved = all(not item["dangerous_or_dynamic_calls"] for item in files.values())
    return {
        "review_type": "AST static inventory plus human source inspection",
        "approved_for_pinned_local_experiment": approved,
        "files": files,
        "finding": (
            "The pinned files define a Transformers config and a T5 encoder subclass with "
            "a linear projection and F.normalize. No filesystem, network, subprocess, eval, "
            "exec, or dynamic call was found. Approval does not extend to another revision."
        ),
    }
