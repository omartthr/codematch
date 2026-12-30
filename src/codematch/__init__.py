"""CodeMatch AST similarity and multi-language retrieval research package.

Uses PEP 562 lazy exports so subpackages that do not require Tree-sitter
(such as ``codematch.lora_layers`` and ``codematch.train_lora_contrastive``
on Google Colab) can be imported without triggering parser initialization.
"""

from __future__ import annotations

from typing import Any

__all__ = ["FunctionInfo", "ParseError", "parse_python"]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from . import parser

        return getattr(parser, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
