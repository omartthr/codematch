"""Multi-language LoRA contrastive fine-tuning for CodeT5+ 110M (Experiment 07).

Designed to run identically on Google Colab T4 GPU (CUDA + fp16 AMP) or locally
via CLI without external ``peft`` dependencies. Trains strictly on
``contrastive_train.jsonl`` and selects the best checkpoint strictly on
``contrastive_dev.jsonl``; the locked ``test`` split is NEVER touched here.

Key scientific safeguards:
- Family-aware InfoNCE masking (prevents false in-batch negatives from same family)
- Independent function-name masking augmentation on train (breaks identifier-name
  cheating observed in Experiment 06C)
- Within-language upsampling (balances Py<->Py / Java<->Java / C++<->C++ alongside
  cross-language Py<->Java<->C++)
- Explicit hard-negative margin auxiliary term (reinforces behavioral counterexamples)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import random
import re
import time
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

# Disable TensorFlow/Flax probes inside transformers BEFORE importing transformers
# (prevents Colab NumPy 2.6 + TensorFlow import crashes in pure-PyTorch runs)
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("USE_FLAX", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
os.environ.setdefault("USE_TORCH", "1")
# Reduce CUDA memory fragmentation on long padded code batches
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import numpy as np
import torch
import torch.nn.functional as F
from torch.optim import AdamW
from transformers import AutoTokenizer

from .lora_layers import (
    DEFAULT_LORA_TARGET_SUFFIXES,
    DEFAULT_TRAINABLE_MODULES,
    LoRAConfig,
    apply_lora_to_model,
    load_native_codet5p_embedding_model,
    save_lora_adapter,
)


DEFAULT_BASE_MODEL_ID = "Salesforce/codet5p-110m-embedding"
DEFAULT_BASE_MODEL_REVISION = "d9f3a534af4252f04b10cd9f78e05037542d10f6"

_NEUTRAL_FUNC_NAMES: tuple[str, ...] = (
    "func",
    "compute",
    "solve",
    "process",
    "evaluate",
    "run_task",
    "transform",
    "helper_fn",
)

_PY_DEF_RE = re.compile(r"^\s*(?:async\s+)?def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", re.MULTILINE)
_CLIKE_DEF_RE = re.compile(
    r"(?:^|\n)\s*(?:(?:public|private|protected|static|final|inline|virtual|constexpr|synchronized)\s+)*"
    r"[A-Za-z_][A-Za-z0-9_:<>,\[\]\s\*&]*?\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(",
    re.MULTILINE,
)
_CLIKE_CONTROL_KEYWORDS = frozenset({"if", "for", "while", "switch", "catch", "return", "sizeof", "else"})


@dataclass(frozen=True)
class TrainingConfig:
    train_jsonl: str
    dev_jsonl: str
    output_dir: str
    base_model_source: str = DEFAULT_BASE_MODEL_ID
    base_model_revision: str = DEFAULT_BASE_MODEL_REVISION
    local_files_only: bool = False
    seed: int = 1506
    epochs: int = 4
    batch_size: int = 16
    grad_accum_steps: int = 2
    learning_rate: float = 2e-4
    weight_decay: float = 0.01
    warmup_ratio: float = 0.10
    max_length: int = 360
    temperature: float = 0.05
    margin: float = 0.25
    margin_loss_weight: float = 0.25
    name_mask_prob: float = 0.50
    within_lang_repeat: int = 3
    lora_r: int = 16
    lora_alpha: float = 32.0
    lora_dropout: float = 0.05
    device: str = "auto"
    use_fp16: bool = True
    gradient_checkpointing: bool = True
    max_train_samples: int | None = None
    max_dev_samples: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def extract_primary_function_name(source_code: str, language: str) -> str | None:
    """Dependency-free extraction of the primary function name for fast masking augmentation."""
    if language == "python":
        m = _PY_DEF_RE.search(source_code)
        return m.group(1) if m else None
    for m in _CLIKE_DEF_RE.finditer(source_code):
        cand = m.group(1)
        if cand not in _CLIKE_CONTROL_KEYWORDS:
            return cand
    return None


def mask_primary_function_name(
    source_code: str,
    language: str,
    replacement: str = "func",
) -> str:
    """Replace the function's primary identifier name (including recursive calls) with ``replacement``."""
    name = extract_primary_function_name(source_code, language)
    if not name or not name.isidentifier():
        return source_code
    return re.sub(rf"\b{re.escape(name)}\b", replacement, source_code)


def _read_triplets_jsonl(path: Path, limit: int | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("split") == "test":
            raise ValueError(f"Refusing to load test-split row from {path}")
        rows.append(row)
        if limit is not None and len(rows) >= limit:
            break
    if not rows:
        raise ValueError(f"No triplets found in {path}")
    return rows


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def set_deterministic_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def compute_family_masked_contrastive_loss(
    anchor_emb: torch.Tensor,
    pos_emb: torch.Tensor,
    neg_emb: torch.Tensor,
    family_ids: Sequence[str],
    *,
    temperature: float = 0.05,
    margin: float = 0.25,
    margin_loss_weight: float = 0.25,
) -> tuple[torch.Tensor, dict[str, float]]:
    """Symmetric InfoNCE over in-batch + explicit hard negatives with family-collision masking."""
    bsz = anchor_emb.size(0)
    device = anchor_emb.device
    targets = torch.arange(bsz, device=device, dtype=torch.long)

    # Candidate pools: [positives (B), explicit hard negatives (B)] -> shape (2B, D)
    cand_for_anchor = torch.cat([pos_emb, neg_emb], dim=0)
    cand_for_pos = torch.cat([anchor_emb, neg_emb], dim=0)

    logits_a = (anchor_emb.float() @ cand_for_anchor.float().T) / temperature
    logits_p = (pos_emb.float() @ cand_for_pos.float().T) / temperature

    # Mask any off-diagonal same-family positive so equivalent siblings are never pushed apart
    for i in range(bsz):
        fam_i = family_ids[i]
        for j in range(bsz):
            if i != j and family_ids[j] == fam_i:
                logits_a[i, j] = -1e4
                logits_p[i, j] = -1e4

    ce_a = F.cross_entropy(logits_a, targets)
    ce_p = F.cross_entropy(logits_p, targets)
    infonce_loss = 0.5 * (ce_a + ce_p)

    pos_cos = (anchor_emb.float() * pos_emb.float()).sum(dim=-1)
    neg_cos = (anchor_emb.float() * neg_emb.float()).sum(dim=-1)
    margin_loss = F.relu(margin + neg_cos - pos_cos).mean()
    total_loss = infonce_loss + margin_loss_weight * margin_loss

    stats = {
        "loss": float(total_loss.detach().item()),
        "infonce_loss": float(infonce_loss.detach().item()),
        "margin_loss": float(margin_loss.detach().item()),
        "pos_cos_mean": float(pos_cos.detach().mean().item()),
        "neg_cos_mean": float(neg_cos.detach().mean().item()),
    }
    return total_loss, stats


def _build_family_distinct_batches(
    rows: Sequence[dict[str, Any]],
    *,
    batch_size: int,
    within_lang_repeat: int,
    rng: random.Random,
) -> list[list[dict[str, Any]]]:
    """Expand within-language triplets and pack batches minimizing same-family collisions."""
    pool: list[dict[str, Any]] = []
    for row in rows:
        reps = within_lang_repeat if row.get("pair_type") == "within_language" else 1
        for _ in range(max(1, reps)):
            pool.append(row)
    rng.shuffle(pool)

    batches: list[list[dict[str, Any]]] = []
    cur_batch: list[dict[str, Any]] = []
    cur_fams: set[str] = set()
    deferred: list[dict[str, Any]] = []

    for item in pool:
        fam = str(item.get("family_id", ""))
        if fam in cur_fams and len(cur_batch) < batch_size:
            deferred.append(item)
            continue
        cur_batch.append(item)
        cur_fams.add(fam)
        if len(cur_batch) == batch_size:
            batches.append(cur_batch)
            cur_batch = []
            cur_fams = set()

    # Pack any remaining deferred items cleanly
    leftover = cur_batch + deferred
    for start in range(0, len(leftover), batch_size):
        chunk = leftover[start : start + batch_size]
        if len(chunk) >= 2:
            batches.append(chunk)
    return batches


@torch.no_grad()
def _encode_texts(
    model: torch.nn.Module,
    tokenizer: Any,
    texts: Sequence[str],
    *,
    device: torch.device,
    max_length: int,
    batch_size: int,
    use_amp: bool,
) -> np.ndarray:
    model.eval()
    order = sorted(range(len(texts)), key=lambda i: (len(texts[i]), i))
    sorted_texts = [texts[i] for i in order]
    chunks: list[np.ndarray] = []
    for start in range(0, len(sorted_texts), batch_size):
        batch = sorted_texts[start : start + batch_size]
        enc = tokenizer(
            batch,
            padding=True,
            truncation=True,
            max_length=max_length,
            return_tensors="pt",
        )
        enc = {k: v.to(device) for k, v in enc.items()}
        with torch.amp.autocast(device_type=device.type, enabled=use_amp):
            out = model(**enc)
        vecs = F.normalize(out.float(), dim=-1).cpu().numpy()
        chunks.append(vecs)
    sorted_vecs = np.concatenate(chunks, axis=0)
    result = np.empty_like(sorted_vecs)
    for pos_idx, orig_idx in enumerate(order):
        result[orig_idx] = sorted_vecs[pos_idx]
    return result


@torch.no_grad()
def evaluate_on_dev_triplets(
    model: torch.nn.Module,
    tokenizer: Any,
    dev_rows: Sequence[dict[str, Any]],
    *,
    device: torch.device,
    max_length: int,
    batch_size: int,
    use_amp: bool,
) -> dict[str, Any]:
    """Evaluate triplet accuracy, margin, and dev-pool MRR@10 on both original & name-masked dev."""
    # Collect unique functions appearing in dev_rows
    unique_code: dict[str, tuple[str, str, str]] = {}
    for row in dev_rows:
        unique_code[row["anchor_function_id"]] = (
            row["anchor_source_code"],
            row["anchor_language"],
            row["family_id"],
        )
        unique_code[row["positive_function_id"]] = (
            row["positive_source_code"],
            row["positive_language"],
            row["family_id"],
        )
        unique_code[row["hard_negative_function_id"]] = (
            row["hard_negative_source_code"],
            row["hard_negative_language"],
            f"neg_only:{row['hard_negative_function_id']}",
        )

    fids = sorted(unique_code.keys())
    idx_of = {fid: i for i, fid in enumerate(fids)}
    orig_texts = [unique_code[fid][0] for fid in fids]
    masked_texts = [
        mask_primary_function_name(unique_code[fid][0], unique_code[fid][1], "func")
        for fid in fids
    ]

    def _score_mode(vecs: np.ndarray) -> dict[str, float]:
        sim = vecs @ vecs.T
        correct = 0
        margins: list[float] = []
        pos_sims: list[float] = []
        neg_sims: list[float] = []
        mrr10_vals: list[float] = []

        # Group positive partners per anchor within dev
        pos_by_anchor: dict[str, set[str]] = defaultdict(set)
        for row in dev_rows:
            a, p = row["anchor_function_id"], row["positive_function_id"]
            pos_by_anchor[a].add(p)
            pos_by_anchor[p].add(a)

            ia, ip, ineg = idx_of[a], idx_of[p], idx_of[row["hard_negative_function_id"]]
            sp = float(sim[ia, ip])
            sn = float(sim[ia, ineg])
            pos_sims.append(sp)
            neg_sims.append(sn)
            margins.append(sp - sn)
            if sp > sn:
                correct += 1

        for anchor_fid, pos_set in sorted(pos_by_anchor.items()):
            ia = idx_of[anchor_fid]
            row_scores = sim[ia]
            # Top-11 excluding self
            top_indices = np.argpartition(-row_scores, min(11, len(fids) - 1))[: min(12, len(fids))]
            ranked = sorted(
                (int(i) for i in top_indices if int(i) != ia),
                key=lambda i: (-float(row_scores[i]), fids[i]),
            )
            rr = 0.0
            for rank_pos, cand_idx in enumerate(ranked[:10], start=1):
                if fids[cand_idx] in pos_set:
                    rr = 1.0 / rank_pos
                    break
            mrr10_vals.append(rr)

        n = max(len(dev_rows), 1)
        return {
            "triplet_accuracy": round(correct / n, 4),
            "mean_margin": round(float(np.mean(margins)), 4),
            "mean_pos_cos": round(float(np.mean(pos_sims)), 4),
            "mean_neg_cos": round(float(np.mean(neg_sims)), 4),
            "dev_mrr_at_10": round(float(np.mean(mrr10_vals)), 4) if mrr10_vals else 0.0,
        }

    orig_vecs = _encode_texts(
        model, tokenizer, orig_texts, device=device, max_length=max_length, batch_size=batch_size, use_amp=use_amp
    )
    masked_vecs = _encode_texts(
        model, tokenizer, masked_texts, device=device, max_length=max_length, batch_size=batch_size, use_amp=use_amp
    )
    orig_metrics = _score_mode(orig_vecs)
    masked_metrics = _score_mode(masked_vecs)
    selection_score = round(0.5 * orig_metrics["dev_mrr_at_10"] + 0.5 * masked_metrics["dev_mrr_at_10"], 4)
    return {
        "original": orig_metrics,
        "function_name_masked": masked_metrics,
        "selection_score": selection_score,
        "dev_unique_functions": len(fids),
        "dev_triplets": len(dev_rows),
    }


def _resolve_device(requested: str) -> torch.device:
    if requested == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    return torch.device(requested)


def train_lora_contrastive(cfg: TrainingConfig) -> dict[str, Any]:
    """Run full Experiment 07 LoRA contrastive training and persist best adapter + manifest."""
    started = time.perf_counter()
    set_deterministic_seed(cfg.seed)
    rng = random.Random(cfg.seed)

    train_path = Path(cfg.train_jsonl)
    dev_path = Path(cfg.dev_jsonl)
    output_dir = Path(cfg.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    train_rows = _read_triplets_jsonl(train_path, limit=cfg.max_train_samples)
    dev_rows = _read_triplets_jsonl(dev_path, limit=cfg.max_dev_samples)

    device = _resolve_device(cfg.device)
    use_amp = bool(cfg.use_fp16 and device.type == "cuda")

    print(
        f"[exp07] device={device} amp_fp16={use_amp} "
        f"train_triplets={len(train_rows)} dev_triplets={len(dev_rows)}",
        flush=True,
    )

    tokenizer = AutoTokenizer.from_pretrained(
        cfg.base_model_source,
        revision=cfg.base_model_revision if not Path(cfg.base_model_source).exists() else None,
        local_files_only=cfg.local_files_only,
        trust_remote_code=False,
    )
    model = load_native_codet5p_embedding_model(
        cfg.base_model_source,
        revision=cfg.base_model_revision if not Path(cfg.base_model_source).exists() else None,
        local_files_only=cfg.local_files_only,
    )
    lora_cfg = LoRAConfig(
        r=cfg.lora_r,
        lora_alpha=cfg.lora_alpha,
        lora_dropout=cfg.lora_dropout,
        target_suffixes=DEFAULT_LORA_TARGET_SUFFIXES,
        trainable_modules=DEFAULT_TRAINABLE_MODULES,
        base_model_id=DEFAULT_BASE_MODEL_ID,
        base_model_revision=cfg.base_model_revision,
    )
    lora_info = apply_lora_to_model(model, lora_cfg)
    model.to(device)
    gc_enabled = False
    if cfg.gradient_checkpointing and hasattr(model, "gradient_checkpointing_enable"):
        # Recompute layer activations in backward instead of storing all 12 layers (cuts VRAM ~5-8x)
        try:
            model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        except TypeError:
            model.gradient_checkpointing_enable()
            if hasattr(model, "enable_input_require_grads"):
                model.enable_input_require_grads()
        gc_enabled = True
    print(f"[exp07] gradient_checkpointing={gc_enabled}", flush=True)
    print(
        f"[exp07] LoRA injected: replaced={lora_info['replaced_module_count']} "
        f"unfrozen={lora_info['unfrozen_modules']} "
        f"trainable={lora_info['trainable_params']:,}/{lora_info['total_params']:,} "
        f"({lora_info['trainable_ratio']*100:.2f}%)",
        flush=True,
    )

    # Epoch 0 (frozen step-0 baseline on dev before any gradient updates)
    dev_epoch0 = evaluate_on_dev_triplets(
        model,
        tokenizer,
        dev_rows,
        device=device,
        max_length=cfg.max_length,
        batch_size=max(16, cfg.batch_size),
        use_amp=use_amp,
    )
    print(
        f"[exp07] epoch=0 (baseline) "
        f"dev_orig_mrr10={dev_epoch0['original']['dev_mrr_at_10']:.4f} "
        f"dev_masked_mrr10={dev_epoch0['function_name_masked']['dev_mrr_at_10']:.4f} "
        f"sel={dev_epoch0['selection_score']:.4f}",
        flush=True,
    )

    if device.type == "cuda":
        torch.cuda.empty_cache()

    trainable_params = [p for p in model.parameters() if p.requires_grad]
    optimizer = AdamW(trainable_params, lr=cfg.learning_rate, weight_decay=cfg.weight_decay)

    # Pre-estimate total optimizer steps for cosine schedule with linear warmup
    sample_batches = _build_family_distinct_batches(
        train_rows,
        batch_size=cfg.batch_size,
        within_lang_repeat=cfg.within_lang_repeat,
        rng=random.Random(cfg.seed),
    )
    steps_per_epoch = max(1, math.ceil(len(sample_batches) / cfg.grad_accum_steps))
    total_steps = max(1, steps_per_epoch * cfg.epochs)
    warmup_steps = max(1, int(total_steps * cfg.warmup_ratio))

    def _lr_lambda(step: int) -> float:
        if step < warmup_steps:
            return float(step + 1) / float(warmup_steps)
        progress = (step - warmup_steps) / float(max(1, total_steps - warmup_steps))
        return max(0.05, 0.5 * (1.0 + math.cos(math.pi * min(1.0, progress))))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, _lr_lambda)
    scaler = torch.amp.GradScaler(device.type, enabled=use_amp)

    history: list[dict[str, Any]] = [
        {"epoch": 0, "train": None, "dev": dev_epoch0, "is_best": False}
    ]
    best_selection_score = -1.0
    best_epoch = 0
    saved_manifest: dict[str, Any] | None = None
    global_step = 0

    for epoch in range(1, cfg.epochs + 1):
        ep_start = time.perf_counter()
        model.train()
        batches = _build_family_distinct_batches(
            train_rows,
            batch_size=cfg.batch_size,
            within_lang_repeat=cfg.within_lang_repeat,
            rng=rng,
        )
        optimizer.zero_grad(set_to_none=True)
        ep_losses: list[float] = []
        ep_pos_cos: list[float] = []
        ep_neg_cos: list[float] = []

        for b_idx, batch in enumerate(batches, start=1):
            anchors_txt: list[str] = []
            pos_txt: list[str] = []
            neg_txt: list[str] = []
            fam_ids: list[str] = []

            for row in batch:
                a_src = row["anchor_source_code"]
                p_src = row["positive_source_code"]
                n_src = row["hard_negative_source_code"]
                if cfg.name_mask_prob > 0.0:
                    if rng.random() < cfg.name_mask_prob:
                        a_src = mask_primary_function_name(
                            a_src, row["anchor_language"], rng.choice(_NEUTRAL_FUNC_NAMES)
                        )
                    if rng.random() < cfg.name_mask_prob:
                        p_src = mask_primary_function_name(
                            p_src, row["positive_language"], rng.choice(_NEUTRAL_FUNC_NAMES)
                        )
                    if rng.random() < cfg.name_mask_prob:
                        n_src = mask_primary_function_name(
                            n_src, row["hard_negative_language"], rng.choice(_NEUTRAL_FUNC_NAMES)
                        )
                anchors_txt.append(a_src)
                pos_txt.append(p_src)
                neg_txt.append(n_src)
                fam_ids.append(str(row["family_id"]))

            # Encode all 3B sequences in one padded tensor for maximal GPU utilization
            bsz = len(batch)
            enc = tokenizer(
                anchors_txt + pos_txt + neg_txt,
                padding=True,
                truncation=True,
                max_length=cfg.max_length,
                return_tensors="pt",
            )
            enc = {k: v.to(device) for k, v in enc.items()}

            with torch.amp.autocast(device_type=device.type, enabled=use_amp):
                all_emb = model(**enc)
                all_emb = F.normalize(all_emb.float(), dim=-1)
                a_emb, p_emb, n_emb = all_emb[:bsz], all_emb[bsz : 2 * bsz], all_emb[2 * bsz :]
                loss, step_stats = compute_family_masked_contrastive_loss(
                    a_emb,
                    p_emb,
                    n_emb,
                    fam_ids,
                    temperature=cfg.temperature,
                    margin=cfg.margin,
                    margin_loss_weight=cfg.margin_loss_weight,
                )
                scaled_loss = loss / cfg.grad_accum_steps

            scaler.scale(scaled_loss).backward()
            ep_losses.append(step_stats["loss"])
            ep_pos_cos.append(step_stats["pos_cos_mean"])
            ep_neg_cos.append(step_stats["neg_cos_mean"])

            if (b_idx % cfg.grad_accum_steps == 0) or (b_idx == len(batches)):
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(trainable_params, max_norm=1.0)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
                scheduler.step()
                global_step += 1

            if b_idx % 50 == 0 or b_idx == len(batches):
                print(
                    f"[exp07] epoch={epoch}/{cfg.epochs} batch={b_idx}/{len(batches)} "
                    f"loss={np.mean(ep_losses[-50:]):.4f} "
                    f"pos_cos={np.mean(ep_pos_cos[-50:]):.4f} "
                    f"neg_cos={np.mean(ep_neg_cos[-50:]):.4f}",
                    flush=True,
                )

        train_summary = {
            "batches": len(batches),
            "mean_loss": round(float(np.mean(ep_losses)), 4),
            "mean_pos_cos": round(float(np.mean(ep_pos_cos)), 4),
            "mean_neg_cos": round(float(np.mean(ep_neg_cos)), 4),
            "learning_rate_end": round(float(scheduler.get_last_lr()[0]), 7),
            "epoch_seconds": round(time.perf_counter() - ep_start, 2),
        }
        dev_eval = evaluate_on_dev_triplets(
            model,
            tokenizer,
            dev_rows,
            device=device,
            max_length=cfg.max_length,
            batch_size=max(16, cfg.batch_size),
            use_amp=use_amp,
        )
        if device.type == "cuda":
            torch.cuda.empty_cache()
        is_best = dev_eval["selection_score"] > best_selection_score
        if is_best:
            best_selection_score = dev_eval["selection_score"]
            best_epoch = epoch
            saved_manifest = save_lora_adapter(
                model,
                lora_cfg,
                output_dir,
                extra_metadata={
                    "experiment_id": "experiment_07_codet5p_lora_multilang",
                    "dataset_revision": "expanded_v3",
                    "best_epoch": best_epoch,
                    "best_dev_selection_score": best_selection_score,
                    "best_dev_metrics": dev_eval,
                    "train_triplets_sha256": _file_sha256(train_path),
                    "dev_triplets_sha256": _file_sha256(dev_path),
                    "training_config": cfg.to_dict(),
                },
            )
        history.append(
            {
                "epoch": epoch,
                "train": train_summary,
                "dev": dev_eval,
                "is_best": is_best,
            }
        )
        print(
            f"[exp07] END epoch={epoch} loss={train_summary['mean_loss']:.4f} "
            f"dev_orig_mrr10={dev_eval['original']['dev_mrr_at_10']:.4f} "
            f"dev_masked_mrr10={dev_eval['function_name_masked']['dev_mrr_at_10']:.4f} "
            f"sel={dev_eval['selection_score']:.4f} best={is_best}",
            flush=True,
        )

    total_seconds = round(time.perf_counter() - started, 2)
    run_report = {
        "experiment_id": "experiment_07_codet5p_lora_multilang",
        "status": "completed",
        "total_duration_seconds": total_seconds,
        "best_epoch": best_epoch,
        "best_dev_selection_score": best_selection_score,
        "device": str(device),
        "cuda_device_name": torch.cuda.get_device_name(0) if device.type == "cuda" else None,
        "environment": {
            "python_version": platform.python_version(),
            "torch_version": torch.__version__,
            "platform": platform.platform(),
        },
        "training_config": cfg.to_dict(),
        "lora_info": lora_info,
        "train_triplets_sha256": _file_sha256(train_path),
        "dev_triplets_sha256": _file_sha256(dev_path),
        "saved_adapter_manifest": saved_manifest,
        "history": history,
    }
    (output_dir / "training_history.json").write_text(
        json.dumps(run_report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return run_report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train CodeT5+ 110M LoRA contrastive adapter (Experiment 07).")
    parser.add_argument(
        "--train-jsonl",
        default="results/experiment_06c_multilang_dataset_v3/contrastive_train.jsonl",
    )
    parser.add_argument(
        "--dev-jsonl",
        default="results/experiment_06c_multilang_dataset_v3/contrastive_dev.jsonl",
    )
    parser.add_argument(
        "--output-dir",
        default="models/codet5p-110m-lora-exp07",
    )
    parser.add_argument("--base-model-source", default=DEFAULT_BASE_MODEL_ID)
    parser.add_argument("--base-model-revision", default=DEFAULT_BASE_MODEL_REVISION)
    parser.add_argument("--local-files-only", action="store_true")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--grad-accum-steps", type=int, default=2)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--max-length", type=int, default=360)
    parser.add_argument("--name-mask-prob", type=float, default=0.50)
    parser.add_argument("--within-lang-repeat", type=int, default=3)
    parser.add_argument("--lora-r", type=int, default=16)
    parser.add_argument("--lora-alpha", type=float, default=32.0)
    parser.add_argument("--seed", type=int, default=1506)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--no-fp16", action="store_true")
    parser.add_argument("--no-gradient-checkpointing", action="store_true")
    parser.add_argument("--max-train-samples", type=int, default=None)
    parser.add_argument("--max-dev-samples", type=int, default=None)
    args = parser.parse_args(argv)

    cfg = TrainingConfig(
        train_jsonl=args.train_jsonl,
        dev_jsonl=args.dev_jsonl,
        output_dir=args.output_dir,
        base_model_source=args.base_model_source,
        base_model_revision=args.base_model_revision,
        local_files_only=args.local_files_only,
        epochs=args.epochs,
        batch_size=args.batch_size,
        grad_accum_steps=args.grad_accum_steps,
        learning_rate=args.learning_rate,
        max_length=args.max_length,
        name_mask_prob=args.name_mask_prob,
        within_lang_repeat=args.within_lang_repeat,
        lora_r=args.lora_r,
        lora_alpha=args.lora_alpha,
        seed=args.seed,
        device=args.device,
        use_fp16=not args.no_fp16,
        gradient_checkpointing=not args.no_gradient_checkpointing,
        max_train_samples=args.max_train_samples,
        max_dev_samples=args.max_dev_samples,
    )
    report = train_lora_contrastive(cfg)
    print(
        json.dumps(
            {
                "status": report["status"],
                "best_epoch": report["best_epoch"],
                "best_dev_selection_score": report["best_dev_selection_score"],
                "total_duration_seconds": report["total_duration_seconds"],
                "output_dir": cfg.output_dir,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
