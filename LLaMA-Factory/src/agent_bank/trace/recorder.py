from __future__ import annotations

import json
import uuid
from dataclasses import asdict, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict


class TraceRecorder:
    def __init__(self, trace_dir: str = "agent_bank_traces") -> None:
        self.trace_dir = Path(trace_dir)
        self.trace_dir.mkdir(parents=True, exist_ok=True)

    def new_trace_id(self) -> str:
        return "bank-trace-" + uuid.uuid4().hex[:12]

    def record(self, trace_id: str, event: str, payload: Dict[str, Any]) -> None:
        path = self.trace_dir / f"{trace_id}.jsonl"
        row = {
            "time": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "event": event,
            "payload": self._serialize(payload),
        }
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def _serialize(self, value: Any) -> Any:
        if is_dataclass(value):
            return asdict(value)
        if isinstance(value, dict):
            return {key: self._serialize(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._serialize(item) for item in value]
        return value

