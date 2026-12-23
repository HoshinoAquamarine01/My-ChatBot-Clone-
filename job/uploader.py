from __future__ import annotations

import logging
import math
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from google import genai

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class UploadResult:
    document_name: str | None
    estimated_chunks: int


def estimate_chunk_count(text: str, max_tokens: int = 400, overlap_tokens: int = 40) -> int:
    """Estimate chunk count matching white_space_config(max_tokens, overlap)."""
    words = re.findall(r"\S+", text)
    if not words:
        return 0
    approx_tokens = math.ceil(len(words) * 1.3)
    if approx_tokens <= max_tokens:
        return 1
    step = max(1, max_tokens - overlap_tokens)
    return 1 + math.ceil((approx_tokens - max_tokens) / step)


class GeminiFileSearchUploader:
    """Programmatically manages a Gemini File Search Store and delta document uploads."""

    def __init__(
        self,
        api_key: str,
        store_display_name: str = "kb-support-docs",
        store_name: str | None = None,
        chunk_max_tokens: int = 400,
        chunk_overlap_tokens: int = 40,
        poll_interval_seconds: float = 2.0,
        client: Any | None = None,
    ) -> None:
        if not api_key and client is None:
            raise ValueError("Missing GEMINI_API_KEY (or API_KEY) environment variable.")
        self.client = client or genai.Client(api_key=api_key)
        self.store_display_name = store_display_name
        self.store_name = store_name
        self.chunk_max_tokens = chunk_max_tokens
        self.chunk_overlap_tokens = chunk_overlap_tokens
        self.poll_interval_seconds = poll_interval_seconds

    def ensure_store(self) -> str:
        """Return existing store name or create a new Gemini File Search Store."""
        if self.store_name:
            return self.store_name

        for store in self.client.file_search_stores.list():
            if getattr(store, "display_name", None) == self.store_display_name:
                self.store_name = store.name
                logger.info(
                    "Reusing Gemini File Search Store: %s (%s)",
                    self.store_name,
                    self.store_display_name,
                )
                return self.store_name

        created = self.client.file_search_stores.create(
            config={"display_name": self.store_display_name}
        )
        self.store_name = created.name
        logger.info(
            "Created Gemini File Search Store: %s (%s)",
            self.store_name,
            self.store_display_name,
        )
        return self.store_name

    def list_remote_documents(self) -> dict[str, tuple[str, str]]:
        """Map article_id -> (document_name, content_hash) from remote store metadata."""
        store_name = self.ensure_store()
        remote_map: dict[str, tuple[str, str]] = {}
        try:
            for doc in self.client.file_search_stores.documents.list(parent=store_name):
                meta = {}
                for item in getattr(doc, "custom_metadata", None) or []:
                    key = getattr(item, "key", None)
                    val = getattr(item, "string_value", None)
                    if key and val is not None:
                        meta[key] = val
                article_id = meta.get("article_id")
                content_hash = meta.get("content_hash", "")
                if article_id and getattr(doc, "name", None):
                    remote_map[article_id] = (doc.name, content_hash)
        except Exception as exc:
            logger.warning("Could not list remote documents (continuing with local state): %s", exc)
        return remote_map

    def delete_document(self, document_name: str) -> None:
        """Delete a stale document from the File Search Store before re-uploading."""
        try:
            self.client.file_search_stores.documents.delete(
                name=document_name,
                config={"force": True},
            )
            logger.info("Deleted stale document: %s", document_name)
        except TypeError:
            self.client.file_search_stores.documents.delete(name=document_name)
            logger.info("Deleted stale document: %s", document_name)
        except Exception as exc:
            logger.warning("Failed to delete stale document %s: %s", document_name, exc)

    def upload_markdown_file(
        self,
        file_path: Path,
        article_id: str,
        content_hash: str,
        html_url: str,
    ) -> UploadResult:
        """Upload a Markdown file to the File Search Store and wait for indexing."""
        store_name = self.ensure_store()
        text = file_path.read_text(encoding="utf-8")
        est_chunks = estimate_chunk_count(
            text,
            max_tokens=self.chunk_max_tokens,
            overlap_tokens=self.chunk_overlap_tokens,
        )

        operation = self.client.file_search_stores.upload_to_file_search_store(
            file=str(file_path),
            file_search_store_name=store_name,
            config={
                "display_name": file_path.name,
                "mime_type": "text/markdown",
                "chunking_config": {
                    "white_space_config": {
                        "max_tokens_per_chunk": self.chunk_max_tokens,
                        "max_overlap_tokens": self.chunk_overlap_tokens,
                    }
                },
                "custom_metadata": [
                    {"key": "article_id", "string_value": article_id},
                    {"key": "content_hash", "string_value": content_hash},
                    {"key": "article_url", "string_value": html_url},
                ],
            },
        )

        while not getattr(operation, "done", False):
            time.sleep(self.poll_interval_seconds)
            operation = self.client.operations.get(operation)

        if getattr(operation, "error", None):
            raise RuntimeError(f"Gemini upload failed for {file_path.name}: {operation.error}")

        response = getattr(operation, "response", None)
        doc_name = getattr(response, "document_name", None) or getattr(response, "name", None)
        logger.info(
            "Uploaded & embedded %s (chunks=%d, doc=%s)",
            file_path.name,
            est_chunks,
            doc_name or "indexed",
        )
        return UploadResult(document_name=doc_name, estimated_chunks=est_chunks)
