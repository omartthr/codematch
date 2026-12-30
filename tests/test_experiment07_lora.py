"""Automated tests for Experiment 07 LoRA layers, contrastive trainer, Colab bundle,
notebook validity, and Before-vs-After evaluation harness.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import torch
from torch import nn

from codematch.experiment07_evaluate import (
    CodeT5P110MLoRAEmbeddingAdapter,
    compute_before_vs_after_comparison,
)
from codematch.hard_negative_mining import DEFAULT_MODEL_DIR
from codematch.lora_layers import (
    LoRAConfig,
    LoRALinear,
    apply_lora_to_model,
    load_lora_adapter_into_model,
    load_native_codet5p_embedding_model,
    merge_lora_weights,
    save_lora_adapter,
)
from codematch.pack_colab_bundle import create_colab_bundle
from codematch.train_lora_contrastive import (
    TrainingConfig,
    _read_triplets_jsonl,
    compute_family_masked_contrastive_loss,
    extract_primary_function_name,
    mask_primary_function_name,
    train_lora_contrastive,
)


class _TinyToyEncoder(nn.Module):
    def __init__(self, d: int = 16) -> None:
        super().__init__()
        self.q = nn.Linear(d, d)
        self.v = nn.Linear(d, d)
        self.other = nn.Linear(d, d)
        self.proj = nn.Linear(d, 8)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = torch.relu(self.q(x) + self.v(x)) + self.other(x)
        return torch.nn.functional.normalize(self.proj(h), dim=-1)


def test_lora_zero_delta_init_save_reload_and_exact_merge(tmp_path: Path) -> None:
    torch.manual_seed(7)
    base = _TinyToyEncoder(16)
    x = torch.randn(4, 16)
    with torch.no_grad():
        y_base = base(x).clone()

    cfg = LoRAConfig(r=4, lora_alpha=8.0, lora_dropout=0.0, target_suffixes=("q", "v"), trainable_modules=("proj",))
    info = apply_lora_to_model(base, cfg)
    assert info["replaced_module_count"] == 2
    assert isinstance(base.q, LoRALinear)
    assert isinstance(base.v, LoRALinear)
    assert isinstance(base.other, nn.Linear)
    assert base.other.weight.requires_grad is False
    assert base.proj.weight.requires_grad is True

    # Step-0 zero-delta invariant
    with torch.no_grad():
        y_step0 = base(x)
    assert torch.allclose(y_base, y_step0, atol=1e-6)

    # Simulate non-zero LoRA update
    with torch.no_grad():
        base.q.lora_B.fill_(0.05)
        base.v.lora_B.fill_(-0.03)
        base.proj.weight.add_(0.02)
        y_adapted = base(x).clone()
    assert not torch.allclose(y_base, y_adapted, atol=1e-4)

    # Save & reload into a fresh identical base model with merge_weights=True
    saved = save_lora_adapter(base, cfg, tmp_path / "adapter")
    assert (tmp_path / "adapter" / "lora_weights.pt").exists()
    assert saved["weights_sha256"]

    # Reload into clone of original base weights before merge
    torch.manual_seed(7)
    fresh = _TinyToyEncoder(16)
    load_info = load_lora_adapter_into_model(fresh, tmp_path / "adapter", merge_weights=True, verify_sha256=True)
    assert load_info["merged"] is True
    assert load_info["merged_layer_count"] == 2
    assert isinstance(fresh.q, nn.Linear) and not isinstance(fresh.q, LoRALinear)
    with torch.no_grad():
        y_merged = fresh(x)
    assert torch.allclose(y_adapted, y_merged, atol=1e-5)

    # Corrupt SHA check must fail loudly
    (tmp_path / "adapter" / "lora_weights.pt").write_bytes(b"corrupted")
    torch.manual_seed(7)
    fresh2 = _TinyToyEncoder(16)
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        load_lora_adapter_into_model(fresh2, tmp_path / "adapter", verify_sha256=True)


def test_function_name_masking_across_python_java_cpp() -> None:
    py_src = "def fib_rec(n):\n    if n <= 1:\n        return n\n    return fib_rec(n - 1) + fib_rec(n - 2)\n"
    assert extract_primary_function_name(py_src, "python") == "fib_rec"
    py_masked = mask_primary_function_name(py_src, "python", "func")
    assert "fib_rec" not in py_masked
    assert py_masked.count("func(") == 3

    java_src = "static int maxPresum(int[] a, int[] b) { return a[0] + b[0]; }"
    assert extract_primary_function_name(java_src, "java") == "maxPresum"
    assert "maxPresum" not in mask_primary_function_name(java_src, "java", "func")

    cpp_src = "int countPairs(vector<int> a, int k) { if (k == 0) return 0; return a.size(); }"
    assert extract_primary_function_name(cpp_src, "cpp") == "countPairs"
    assert "countPairs" not in mask_primary_function_name(cpp_src, "cpp", "func")


def test_contrastive_loss_and_test_split_refusal(tmp_path: Path) -> None:
    a = torch.nn.functional.normalize(torch.randn(4, 16, requires_grad=True), dim=-1)
    p = torch.nn.functional.normalize(torch.randn(4, 16, requires_grad=True), dim=-1)
    n = torch.nn.functional.normalize(torch.randn(4, 16, requires_grad=True), dim=-1)
    loss, stats = compute_family_masked_contrastive_loss(a, p, n, ["f1", "f1", "f2", "f3"])
    assert torch.isfinite(loss)
    loss.backward()
    assert stats["loss"] > 0.0

    bad_file = tmp_path / "bad.jsonl"
    bad_file.write_text(json.dumps({"split": "test", "family_id": "f1"}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="test-split"):
        _read_triplets_jsonl(bad_file)


def test_colab_notebook_and_bundle_valid(tmp_path: Path) -> None:
    nb_path = Path("notebooks/experiment_07_colab_lora_training.ipynb")
    assert nb_path.exists()
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    assert len(nb["cells"]) >= 5
    joined = "\n".join("".join(c.get("source", [])) for c in nb["cells"])
    assert "train_lora_contrastive" in joined
    assert "7985d423b6b248eea558bf3cbc66441f1fcc111f0e6e5c5ed1eab50adc8a916e" in joined

    bundle_info = create_colab_bundle(output_zip=tmp_path / "bundle.zip")
    assert bundle_info["size_bytes"] > 100_000
    assert Path(str(bundle_info["bundle_path"])).exists()


def test_before_vs_after_comparison_deltas() -> None:
    stub_slice = {"evaluated_queries": 10, "mrr_at_10": 0.5, "ndcg_at_10": 0.4, "recall_at_1": 0.2, "recall_at_5": 0.4, "recall_at_10": 0.6}
    better_slice = {"evaluated_queries": 10, "mrr_at_10": 0.8, "ndcg_at_10": 0.7, "recall_at_1": 0.5, "recall_at_5": 0.75, "recall_at_10": 0.9}
    def _mk(s):
        return {
            "overall": s,
            "within_language": s,
            "cross_language": s,
            "by_query_language": {"python": s, "java": s, "cpp": s},
            "by_source_dataset": {"expanded_v2": s, "humaneval_x": s, "xlcost_program_level": s},
        }
    before = {**_mk(stub_slice), "function_name_masked": _mk(stub_slice)}
    after = {**_mk(better_slice), "function_name_masked": _mk(better_slice)}
    cmp = compute_before_vs_after_comparison(before, after)
    assert cmp["function_name_masked"]["overall"]["delta"]["mrr_at_10"] == 0.3
    assert cmp["function_name_masked"]["by_source_dataset"]["humaneval_x"]["delta"]["recall_at_5"] == 0.35


@pytest.mark.skipif(
    not DEFAULT_MODEL_DIR.exists(),
    reason="Pinned local CodeT5+ 110M snapshot not present",
)
def test_real_codet5p_lora_one_step_train_save_and_reload_smoke(tmp_path: Path) -> None:
    """End-to-end smoke test on the REAL pinned CodeT5+ 110M model (tiny 4-triplet slice on CPU)."""
    out_dir = tmp_path / "lora_smoke"
    cfg = TrainingConfig(
        train_jsonl="results/experiment_06c_multilang_dataset_v3/contrastive_train.jsonl",
        dev_jsonl="results/experiment_06c_multilang_dataset_v3/contrastive_dev.jsonl",
        output_dir=str(out_dir),
        base_model_source=str(DEFAULT_MODEL_DIR),
        local_files_only=True,
        epochs=1,
        batch_size=2,
        grad_accum_steps=1,
        max_length=128,
        within_lang_repeat=1,
        device="cpu",
        use_fp16=False,
        max_train_samples=4,
        max_dev_samples=4,
    )
    report = train_lora_contrastive(cfg)
    assert report["status"] == "completed"
    assert report["lora_info"]["replaced_module_count"] == 72
    assert (out_dir / "lora_weights.pt").exists()
    assert (out_dir / "lora_config.json").exists()
    assert (out_dir / "training_history.json").exists()

    adapter = CodeT5P110MLoRAEmbeddingAdapter(
        base_model_dir=DEFAULT_MODEL_DIR,
        lora_adapter_dir=out_dir,
        batch_size=2,
        max_length=128,
        device="cpu",
        merge_weights=True,
    )
    vecs = adapter.encode_batch(["def f(x):\n    return x + 1\n", "int f(int x) { return x + 1; }"])
    assert vecs.shape == (2, 256)
    assert np.all(np.isfinite(vecs))

    # Also confirm native trust_remote_code-free loader is bit-exact against official remote-code model
    from transformers import AutoModel, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(str(DEFAULT_MODEL_DIR), local_files_only=True)
    ref = AutoModel.from_pretrained(str(DEFAULT_MODEL_DIR), local_files_only=True, trust_remote_code=True).eval()
    nat = load_native_codet5p_embedding_model(DEFAULT_MODEL_DIR, local_files_only=True).eval()
    enc = tok(["def add(a, b):\n    return a + b\n"], padding=True, return_tensors="pt")
    with torch.no_grad():
        assert torch.allclose(ref(**enc), nat(**enc), atol=1e-6)
