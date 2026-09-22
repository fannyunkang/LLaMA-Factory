from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..schemas.state import Evidence


class WikiStore:
    def __init__(self, base_dir: Optional[Path] = None) -> None:
        self.base_dir = base_dir or Path(__file__).resolve().parent
        self.pages = self._load_pages("products.json") + self._load_pages("policies.json")
        self.customers = self._load_pages("customers.json")

    def _load_pages(self, file_name: str) -> List[Dict[str, Any]]:
        path = self.base_dir / file_name
        with path.open(encoding="utf-8") as f:
            return json.load(f)

    def search(self, query: str, limit: int = 5) -> List[Evidence]:
        terms = [term.lower() for term in re.split(r"[\s,，。；;、:/]+", query) if term.strip()]
        scored = []
        for page in self.pages:
            haystack = " ".join(
                [
                    page.get("id", ""),
                    page.get("title", ""),
                    page.get("category", ""),
                    " ".join(page.get("tags", [])),
                    page.get("content", ""),
                    " ".join(page.get("links", [])),
                ]
            ).lower()
            score = sum(1 for term in terms if term in haystack)
            if score or not terms:
                scored.append((score, page))

        scored.sort(key=lambda item: (item[0], item[1].get("id", "")), reverse=True)
        return [self._to_evidence(page) for _, page in scored[:limit]]

    def read_page(self, page_id: str) -> Optional[Evidence]:
        for page in self.pages:
            if page.get("id") == page_id:
                return self._to_evidence(page)
        return None

    def find_customer(self, query: str) -> Optional[Dict[str, Any]]:
        lowered = query.lower()
        for customer in self.customers:
            aliases = [customer["id"], customer["name"], customer.get("industry", "")]
            if any(alias and alias.lower() in lowered for alias in aliases):
                return customer
        return self.customers[0] if self.customers else None

    def _to_evidence(self, page: Dict[str, Any]) -> Evidence:
        return Evidence(
            id=page["id"],
            title=page["title"],
            source=page.get("source", page.get("category", "wiki")),
            content=page["content"],
        )
