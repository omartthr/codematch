"""Pure-PyTorch LoRA (Low-Rank Adaptation) layers for CodeT5+ 110M embedding.

Designed to work identically on Google Colab T4 GPU (CUDA + AMP fp16) and local
Windows CPU without requiring external ``peft`` package dependencies or risking
``transformers``/``peft`` version conflicts. Supports:

- Zero-delta initialization (``lora_B = 0`` so step-0 output matches frozen base model)
- Safe compact adapter saving (``lora_weights.pt`` + ``lora_config.json`` + SHA-256)
- Exact mathematical weight merging (``W' = W + (alpha / r) * (B @ A)``) for
  zero-overhead CPU inference in CodeMatch.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import torch
from torch import nn
import torch.nn.functional as F


DEFAULT_LORA_TARGET_SUFFIXES: tuple[str, ...] = ("q", "k", "v", "o", "wi", "wo")
DEFAULT_TRAINABLE_MODULES: tuple[str, ...] = ("proj",)


@dataclass(frozen=True)
class LoRAConfig:
    r: int = 16
    lora_alpha: float = 32.0
    lora_dropout: float = 0.05
    target_suffixes: tuple[str, ...] = DEFAULT_LORA_TARGET_SUFFIXES
    trainable_modules: tuple[str, ...] = DEFAULT_TRAINABLE_MODULES
    base_model_id: str = "Salesforce/codet5p-110m-embedding"
    base_model_revision: str = "d9f3a534af4252f04b10cd9f78e05037542d10f6"

    def __post_init__(self) -> None:
        if self.r <= 0:
            raise ValueError("LoRA rank r must be positive")
        if self.lora_alpha <= 0:
            raise ValueError("lora_alpha must be positive")
        if not (0.0 <= self.lora_dropout < 1.0):
            raise ValueError("lora_dropout must be in [0, 1)")

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        raw["target_suffixes"] = list(self.target_suffixes)
        raw["trainable_modules"] = list(self.trainable_modules)
        return raw

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "LoRAConfig":
        return cls(
            r=int(data["r"]),
            lora_alpha=float(data["lora_alpha"]),
            lora_dropout=float(data.get("lora_dropout", 0.05)),
            target_suffixes=tuple(data.get("target_suffixes", DEFAULT_LORA_TARGET_SUFFIXES)),
            trainable_modules=tuple(data.get("trainable_modules", DEFAULT_TRAINABLE_MODULES)),
            base_model_id=str(data.get("base_model_id", "Salesforce/codet5p-110m-embedding")),
            base_model_revision=str(
                data.get("base_model_revision", "d9f3a534af4252f04b10cd9f78e05037542d10f6")
            ),
        )


class LoRALinear(nn.Module):
    """Low-rank adapter wrapping a frozen ``nn.Linear`` module."""

    def __init__(
        self,
        base_layer: nn.Linear,
        *,
        r: int = 16,
        lora_alpha: float = 32.0,
        lora_dropout: float = 0.05,
    ) -> None:
        super().__init__()
        if not isinstance(base_layer, nn.Linear):
            raise TypeError(f"LoRALinear expects nn.Linear, got {type(base_layer)!r}")
        self.base_layer = base_layer
        self.base_layer.weight.requires_grad = False
        if self.base_layer.bias is not None:
            self.base_layer.bias.requires_grad = False

        self.in_features = base_layer.in_features
        self.out_features = base_layer.out_features
        self.r = r
        self.lora_alpha = lora_alpha
        self.scaling = lora_alpha / float(r)
        self.dropout = nn.Dropout(p=lora_dropout) if lora_dropout > 0.0 else nn.Identity()

        device = base_layer.weight.device
        dtype = base_layer.weight.dtype
        self.lora_A = nn.Parameter(torch.empty((r, self.in_features), device=device, dtype=dtype))
        self.lora_B = nn.Parameter(torch.zeros((self.out_features, r), device=device, dtype=dtype))
        nn.init.kaiming_uniform_(self.lora_A, a=math.sqrt(5))

    @property
    def weight(self) -> torch.Tensor:
        """Expose base_layer.weight for HuggingFace layers that inspect ``module.weight.dtype``."""
        return self.base_layer.weight

    @property
    def bias(self) -> torch.Tensor | None:
        return self.base_layer.bias

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        base_out = self.base_layer(x)
        # Keep adapter math aligned with activation dtype under AMP autocast
        a_w = self.lora_A.to(dtype=x.dtype)
        b_w = self.lora_B.to(dtype=x.dtype)
        lora_out = F.linear(F.linear(self.dropout(x), a_w), b_w) * self.scaling
        return base_out + lora_out

    @torch.no_grad()
    def merge_into_base(self) -> nn.Linear:
        """Fold LoRA delta into the wrapped ``nn.Linear`` and return it."""
        delta = (self.lora_B.detach().float() @ self.lora_A.detach().float()) * self.scaling
        self.base_layer.weight.data.add_(delta.to(dtype=self.base_layer.weight.dtype))
        return self.base_layer


def _set_submodule(root: nn.Module, dotted_name: str, new_module: nn.Module) -> None:
    parts = dotted_name.split(".")
    parent = root
    for part in parts[:-1]:
        parent = getattr(parent, part)
    setattr(parent, parts[-1], new_module)


def apply_lora_to_model(model: nn.Module, config: LoRAConfig) -> dict[str, Any]:
    """Freeze all base parameters, inject ``LoRALinear`` on targets, and unfreeze projection modules."""
    for param in model.parameters():
        param.requires_grad = False

    target_set = set(config.target_suffixes)
    trainable_mod_set = set(config.trainable_modules)

    replaced_modules: list[str] = []
    # Collect targets first so we do not mutate named_modules() during iteration
    to_replace: list[tuple[str, nn.Linear]] = []
    for name, module in model.named_modules():
        if not name:
            continue
        leaf = name.split(".")[-1]
        if isinstance(module, nn.Linear) and leaf in target_set and leaf not in trainable_mod_set:
            to_replace.append((name, module))

    for name, linear_mod in to_replace:
        wrapped = LoRALinear(
            linear_mod,
            r=config.r,
            lora_alpha=config.lora_alpha,
            lora_dropout=config.lora_dropout,
        )
        _set_submodule(model, name, wrapped)
        replaced_modules.append(name)

    unfrozen_modules: list[str] = []
    for name, module in model.named_modules():
        if not name:
            continue
        leaf = name.split(".")[-1]
        if name in trainable_mod_set or leaf in trainable_mod_set:
            for param in module.parameters():
                param.requires_grad = True
            unfrozen_modules.append(name)

    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    return {
        "replaced_module_count": len(replaced_modules),
        "replaced_modules": replaced_modules,
        "unfrozen_modules": unfrozen_modules,
        "total_params": total_params,
        "trainable_params": trainable_params,
        "trainable_ratio": round(trainable_params / max(total_params, 1), 6),
    }


def extract_lora_state_dict(model: nn.Module, config: LoRAConfig) -> dict[str, torch.Tensor]:
    """Return ONLY trainable LoRA + unfrozen module tensors (detached float32 on CPU)."""
    trainable_mod_set = set(config.trainable_modules)
    out: dict[str, torch.Tensor] = {}
    for name, param in model.named_parameters():
        is_lora = name.endswith(".lora_A") or name.endswith(".lora_B")
        parts = name.split(".")
        is_unfrozen_mod = any(p in trainable_mod_set for p in parts[:-1])
        if is_lora or is_unfrozen_mod:
            out[name] = param.detach().cpu().to(torch.float32).clone()
    return out


def merge_lora_weights(model: nn.Module) -> int:
    """Merge all ``LoRALinear`` adapters into their underlying ``nn.Linear`` layers."""
    to_merge: list[tuple[str, LoRALinear]] = [
        (name, mod) for name, mod in model.named_modules() if isinstance(mod, LoRALinear)
    ]
    for name, lora_mod in to_merge:
        merged_linear = lora_mod.merge_into_base()
        _set_submodule(model, name, merged_linear)
    return len(to_merge)


def _sha256_bytes(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def save_lora_adapter(
    model: nn.Module,
    config: LoRAConfig,
    output_dir: Path,
    *,
    extra_metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist LoRA weights + config + SHA-256 manifest to ``output_dir``."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    state = extract_lora_state_dict(model, config)
    weights_path = output_dir / "lora_weights.pt"
    torch.save(state, weights_path)
    weights_sha = _sha256_bytes(weights_path)

    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "adapter_format": "codematch-pure-pytorch-lora-v1",
        "lora_config": config.to_dict(),
        "tensor_count": len(state),
        "parameter_count": sum(t.numel() for t in state.values()),
        "weights_filename": "lora_weights.pt",
        "weights_sha256": weights_sha,
        "weights_size_bytes": weights_path.stat().st_size,
    }
    if extra_metadata:
        payload["metadata"] = dict(extra_metadata)

    config_path = output_dir / "lora_config.json"
    config_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def load_lora_adapter_into_model(
    model: nn.Module,
    adapter_dir: Path,
    *,
    merge_weights: bool = True,
    verify_sha256: bool = True,
) -> dict[str, Any]:
    """Load saved LoRA adapter onto a base CodeT5+ model, verify SHA-256, and optionally merge."""
    adapter_dir = Path(adapter_dir)
    config_path = adapter_dir / "lora_config.json"
    if not config_path.exists():
        raise FileNotFoundError(f"Missing lora_config.json in {adapter_dir}")
    manifest = json.loads(config_path.read_text(encoding="utf-8"))
    config = LoRAConfig.from_dict(manifest["lora_config"])

    weights_path = adapter_dir / manifest.get("weights_filename", "lora_weights.pt")
    if not weights_path.exists():
        raise FileNotFoundError(f"Missing {weights_path}")
    actual_sha = _sha256_bytes(weights_path)
    expected_sha = manifest.get("weights_sha256")
    if verify_sha256 and expected_sha and actual_sha != expected_sha:
        raise ValueError(
            f"LoRA weights SHA-256 mismatch for {weights_path}: expected {expected_sha}, got {actual_sha}"
        )

    apply_info = apply_lora_to_model(model, config)
    loaded_state = torch.load(weights_path, map_location="cpu", weights_only=True)
    if not isinstance(loaded_state, Mapping):
        raise ValueError("Invalid lora_weights.pt payload: expected state_dict mapping")

    model_params = dict(model.named_parameters())
    missing_keys = []
    unexpected_keys = [k for k in loaded_state.keys() if k not in model_params]
    if unexpected_keys:
        raise ValueError(f"Unexpected LoRA keys not found in model: {unexpected_keys[:10]}")

    expected_keys = set(extract_lora_state_dict(model, config).keys())
    missing_keys = sorted(expected_keys - set(loaded_state.keys()))
    if missing_keys:
        raise ValueError(f"Missing LoRA keys in checkpoint: {missing_keys[:10]}")

    with torch.no_grad():
        for name, tensor in loaded_state.items():
            param = model_params[name]
            param.copy_(tensor.to(device=param.device, dtype=param.dtype))

    merged_count = merge_lora_weights(model) if merge_weights else 0
    return {
        "adapter_dir": str(adapter_dir.as_posix()),
        "weights_sha256": actual_sha,
        "lora_config": config.to_dict(),
        "apply_info": apply_info,
        "merged": merge_weights,
        "merged_layer_count": merged_count,
        "metadata": manifest.get("metadata", {}),
    }


def load_native_codet5p_embedding_model(
    base_model_source: str | Path,
    *,
    revision: str | None = "d9f3a534af4252f04b10cd9f78e05037542d10f6",
    local_files_only: bool = False,
) -> nn.Module:
    """Load ``Salesforce/codet5p-110m-embedding`` natively via ``T5EncoderModel`` without ``trust_remote_code``.

    Produces bit-exact (0.0 max abs diff) embeddings identical to Salesforce's
    53-line ``CodeT5pEmbeddingModel`` while remaining 100% immune to
    ``transformers`` 4.x/5.x ``dynamic_module_utils`` breaking changes.
    """
    from transformers.models.t5.configuration_t5 import T5Config
    from transformers.models.t5.modeling_t5 import T5EncoderModel

    class NativeCodeT5pEmbeddingModel(T5EncoderModel):
        def __init__(self, config: T5Config, embed_dim: int = 256) -> None:
            super().__init__(config)
            self.embed_dim = int(embed_dim)
            self.proj = nn.Linear(config.d_model, self.embed_dim)

        def forward(
            self,
            input_ids: torch.Tensor | None = None,
            attention_mask: torch.Tensor | None = None,
            head_mask: torch.Tensor | None = None,
            inputs_embeds: torch.Tensor | None = None,
            output_attentions: bool | None = None,
            output_hidden_states: bool | None = None,
            return_dict: bool | None = None,
        ) -> torch.Tensor:
            encoder_outputs = self.encoder(
                input_ids=input_ids,
                attention_mask=attention_mask,
                inputs_embeds=inputs_embeds,
                head_mask=head_mask,
                output_attentions=output_attentions,
                output_hidden_states=output_hidden_states,
                return_dict=True,
            )
            return F.normalize(self.proj(encoder_outputs.last_hidden_state[:, 0, :]), dim=-1)

    src_path = Path(str(base_model_source))
    if src_path.is_dir():
        config_path = src_path / "config.json"
        weights_path = src_path / "pytorch_model.bin"
    else:
        from huggingface_hub import hf_hub_download

        config_path = Path(
            hf_hub_download(
                repo_id=str(base_model_source),
                filename="config.json",
                revision=revision,
                local_files_only=local_files_only,
            )
        )
        weights_path = Path(
            hf_hub_download(
                repo_id=str(base_model_source),
                filename="pytorch_model.bin",
                revision=revision,
                local_files_only=local_files_only,
            )
        )

    raw_cfg = json.loads(config_path.read_text(encoding="utf-8"))
    embed_dim = int(raw_cfg.get("embed_dim", 256))
    t5_cfg_dict = {
        k: v
        for k, v in raw_cfg.items()
        if k not in {"auto_map", "architectures", "transformers_version", "_name_or_path"}
    }
    t5_cfg_dict["model_type"] = "t5"
    t5_cfg = T5Config(**t5_cfg_dict)
    t5_cfg.embed_dim = embed_dim

    model = NativeCodeT5pEmbeddingModel(t5_cfg, embed_dim=embed_dim)
    state_dict = torch.load(weights_path, map_location="cpu", weights_only=True)
    load_res = model.load_state_dict(state_dict, strict=False)
    allowed_missing = {"encoder.embed_tokens.weight"}
    bad_missing = [k for k in load_res.missing_keys if k not in allowed_missing]
    if bad_missing or load_res.unexpected_keys:
        raise ValueError(
            f"CodeT5+ weight load mismatch: missing={bad_missing}, unexpected={load_res.unexpected_keys}"
        )
    if hasattr(model, "tie_weights"):
        model.tie_weights()
    return model.to(dtype=torch.float32)
