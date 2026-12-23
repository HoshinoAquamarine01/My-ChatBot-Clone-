from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

DeltaAction = Literal["added", "updated", "skipped"]


@dataclass
class ArticleState:
    article_id: str
    slug: str
    html_url: str
    updated_at: str
    content_hash: str
    document_name: str | None = None


def compute_content_hash(markdown_text: str) -> str:
    return hashlib.sha256(markdown_text.encode("utf-8")).hexdigest()


class StateStore:
    """Persists article fingerprints to detect added, updated, and skipped items."""

    def __init__(self, state_file: Path) -> None:
        self.state_file = state_file
        self.records: dict[str, ArticleState] = {}

    def load(self) -> None:
        if not self.state_file.exists():
            self.records = {}
            return
        raw = json.loads(self.state_file.read_text(encoding="utf-8"))
        self.records = {
            art_id: ArticleState(**entry)
            for art_id, entry in raw.get("articles", {}).items()
        }

    def save(self, store_name: str | None = None) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "store_name": store_name,
            "articles": {
                art_id: asdict(record)
                for art_id, record in sorted(self.records.items())
            },
        }
        self.state_file.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def classify(self, article_id: str, content_hash: str, updated_at: str) -> DeltaAction:
        existing = self.records.get(article_id)
        if existing is None:
            return "added"
        if existing.content_hash != content_hash:
            return "updated"
        if updated_at and existing.updated_at and existing.updated_at != updated_at:
            return "skipped"
        return "skipped"

    def upsert(self, record: ArticleState) -> None:
        self.records[record.article_id] = record
