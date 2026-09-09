from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class PluginSpec:
    name: str
    type: str
    target: str
    enabled: bool = True
    config: Dict[str, Any] = None

