from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Any, Dict, List

from .base import PluginSpec


class PluginRegistry:
    def __init__(self, config_path: str = "") -> None:
        self.config_path = Path(config_path) if config_path else Path(__file__).resolve().parents[1] / "config" / "agent_plugins.json"
        self.specs = self._load_specs()

    def _load_specs(self) -> List[PluginSpec]:
        with self.config_path.open(encoding="utf-8") as f:
            rows = json.load(f)["plugins"]
        specs = []
        for row in rows:
            payload = dict(row)
            payload.setdefault("config", {})
            specs.append(PluginSpec(**payload))
        return specs

    def enabled(self, plugin_type: str = "") -> List[PluginSpec]:
        return [spec for spec in self.specs if spec.enabled and (not plugin_type or spec.type == plugin_type)]

    def instantiate(self, spec: PluginSpec, **kwargs: Any) -> Any:
        module_name, attr = spec.target.rsplit(".", 1)
        module = importlib.import_module(module_name)
        cls = getattr(module, attr)
        return cls(**kwargs)

    def summary(self) -> Dict[str, List[str]]:
        grouped: Dict[str, List[str]] = {}
        for spec in self.enabled():
            grouped.setdefault(spec.type, []).append(spec.name)
        return grouped
