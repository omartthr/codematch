"""Reproducible acquisition of pinned open-licensed Python/Java/C++ datasets.

Downloads pinned Hugging Face dataset files into ``.runtime_cache/external_sources``
(gitignored) and writes a SHA-256 acquisition manifest recording exact repository
URLs, commit SHAs, SPDX licenses, license evidence files, retrieval timestamps,
and file digests.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence


DEFAULT_CACHE_ROOT = Path(".runtime_cache") / "external_sources"


@dataclass(frozen=True)
class PinnedSourceSpec:
    source_id: str
    repo_id: str
    repo_url: str
    commit_sha: str
    license_spdx: str
    license_evidence_file: str
    files: tuple[str, ...]
    description: str


PINNED_SOURCES: tuple[PinnedSourceSpec, ...] = (
    PinnedSourceSpec(
        source_id="humaneval_x",
        repo_id="THUDM/humaneval-x",
        repo_url="https://huggingface.co/datasets/THUDM/humaneval-x",
        commit_sha="62c78627f3072a1454fa0cb0184737cafe5e4198",
        license_spdx="Apache-2.0",
        license_evidence_file="README.md",
        files=(
            "README.md",
            "data/python/data/humaneval.jsonl",
            "data/java/data/humaneval.jsonl",
            "data/cpp/data/humaneval.jsonl",
        ),
        description=(
            "HumanEval-X multilingual benchmark (164 parallel Python, Java, "
            "and C++ functional solutions aligned by task_id)."
        ),
    ),
    PinnedSourceSpec(
        source_id="xlcost_program_level",
        repo_id="codeparrot/xlcost-text-to-code",
        repo_url="https://huggingface.co/datasets/codeparrot/xlcost-text-to-code",
        commit_sha="60c5c133f043a5cffe162f9de1c62b9d88f309cf",
        license_spdx="CC-BY-SA-4.0",
        license_evidence_file="README.md",
        files=(
            "README.md",
            "data/Python-program-level/train.json",
            "data/Python-program-level/valid.json",
            "data/Python-program-level/test.json",
            "data/Java-program-level/train.json",
            "data/Java-program-level/valid.json",
            "data/Java-program-level/test.json",
            "data/C++-program-level/train.json",
            "data/C++-program-level/valid.json",
            "data/C++-program-level/test.json",
        ),
        description=(
            "XLCoST program-level multilingual corpus (parallel Python, Java, "
            "and C++ solutions aligned by GeeksforGeeks problem ID)."
        ),
    ),
)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def acquire_pinned_sources(
    cache_root: Path = DEFAULT_CACHE_ROOT,
    sources: Sequence[PinnedSourceSpec] = PINNED_SOURCES,
    local_files_only: bool = False,
) -> dict[str, Any]:
    """Download pinned files into ``cache_root`` and emit an integrity manifest."""
    from huggingface_hub import hf_hub_download

    cache_root = Path(cache_root)
    cache_root.mkdir(parents=True, exist_ok=True)
    retrieved_at = datetime.now(timezone.utc).isoformat()

    source_entries: list[dict[str, Any]] = []
    for spec in sources:
        target_dir = cache_root / spec.source_id
        target_dir.mkdir(parents=True, exist_ok=True)
        downloaded_files: dict[str, dict[str, Any]] = {}
        for rel_file in spec.files:
            local_path_str = hf_hub_download(
                repo_id=spec.repo_id,
                filename=rel_file,
                repo_type="dataset",
                revision=spec.commit_sha,
                local_dir=str(target_dir),
                local_files_only=local_files_only,
            )
            local_path = Path(local_path_str)
            downloaded_files[rel_file] = {
                "local_path": str(local_path.as_posix()),
                "size_bytes": local_path.stat().st_size,
                "sha256": file_sha256(local_path),
            }
        source_entries.append(
            {
                "source_id": spec.source_id,
                "repo_id": spec.repo_id,
                "repo_url": spec.repo_url,
                "commit_sha": spec.commit_sha,
                "license_spdx": spec.license_spdx,
                "license_evidence_file": spec.license_evidence_file,
                "description": spec.description,
                "retrieved_at_utc": retrieved_at,
                "files": downloaded_files,
            }
        )

    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "generated_at_utc": retrieved_at,
        "cache_root": str(cache_root.as_posix()),
        "sources": source_entries,
    }
    manifest_path = cache_root / "acquisition_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def load_acquisition_manifest(cache_root: Path = DEFAULT_CACHE_ROOT) -> Mapping[str, Any]:
    manifest_path = Path(cache_root) / "acquisition_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"Acquisition manifest not found at {manifest_path}. "
            "Run `python -m codematch.multilang_acquire` first."
        )
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download pinned multi-language datasets into local cache."
    )
    parser.add_argument(
        "--cache-root",
        type=Path,
        default=DEFAULT_CACHE_ROOT,
        help="Destination cache directory (default: .runtime_cache/external_sources).",
    )
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Verify already-downloaded files without network calls.",
    )
    args = parser.parse_args(argv)
    manifest = acquire_pinned_sources(
        cache_root=args.cache_root,
        local_files_only=args.local_only,
    )
    print(
        json.dumps(
            {
                "manifest": str((args.cache_root / "acquisition_manifest.json").as_posix()),
                "sources": [
                    {
                        "source_id": s["source_id"],
                        "commit_sha": s["commit_sha"],
                        "license_spdx": s["license_spdx"],
                        "file_count": len(s["files"]),
                        "total_bytes": sum(f["size_bytes"] for f in s["files"].values()),
                    }
                    for s in manifest["sources"]
                ],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
