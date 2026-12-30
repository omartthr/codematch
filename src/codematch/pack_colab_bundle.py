"""Pack a compact self-contained ZIP bundle for Google Colab Experiment 07 training.

Bundles ONLY the verified Experiment 06C train/dev contrastive triplets and the
CodeMatch pure-PyTorch LoRA training modules (~2 MB compressed) into
``.runtime_cache/colab_bundle/exp07_colab_bundle.zip`` (gitignored) so the user
can upload a single small file to Google Colab regardless of GitHub repo privacy.
"""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path
from typing import Sequence

from .dataset_v2_schema import sha256_file


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BUNDLE_PATH = ROOT / ".runtime_cache" / "colab_bundle" / "exp07_colab_bundle.zip"

BUNDLE_FILES: tuple[str, ...] = (
    "src/codematch/__init__.py",
    "src/codematch/lora_layers.py",
    "src/codematch/train_lora_contrastive.py",
    "results/experiment_06c_multilang_dataset_v3/contrastive_train.jsonl",
    "results/experiment_06c_multilang_dataset_v3/contrastive_dev.jsonl",
    "results/experiment_06c_multilang_dataset_v3/colab_training_manifest.json",
)


def create_colab_bundle(
    output_zip: Path = DEFAULT_BUNDLE_PATH,
    root_dir: Path = ROOT,
) -> dict[str, object]:
    output_zip = Path(output_zip)
    output_zip.parent.mkdir(parents=True, exist_ok=True)
    file_hashes: dict[str, str] = {}

    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel in BUNDLE_FILES:
            src_path = root_dir / rel
            if not src_path.exists():
                raise FileNotFoundError(f"Required bundle file missing: {src_path}")
            zf.write(src_path, arcname=rel)
            file_hashes[rel] = sha256_file(src_path)

    return {
        "bundle_path": str(output_zip.as_posix()),
        "size_bytes": output_zip.stat().st_size,
        "size_mb": round(output_zip.stat().st_size / (1024 * 1024), 2),
        "bundle_sha256": sha256_file(output_zip),
        "files": file_hashes,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create Google Colab Experiment 07 training bundle.")
    parser.add_argument("--output", type=Path, default=DEFAULT_BUNDLE_PATH)
    args = parser.parse_args(argv)
    info = create_colab_bundle(output_zip=args.output)
    print(json.dumps(info, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
