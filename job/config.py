from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


@dataclass(frozen=True)
class Settings:
    api_key: str
    store_display_name: str
    store_name: str | None
    zendesk_base_url: str
    zendesk_locale: str
    max_articles: int
    chunk_max_tokens: int
    chunk_overlap_tokens: int
    output_dir: Path
    state_file: Path
    last_run_file: Path

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY") or "").strip()
        return cls(
            api_key=api_key,
            store_display_name=os.getenv("GEMINI_STORE_DISPLAY_NAME", "kb-support-docs").strip(),
            store_name=os.getenv("GEMINI_STORE_NAME", "").strip() or None,
            zendesk_base_url=os.getenv("ZENDESK_BASE_URL", "https://support.optisigns.com").rstrip("/"),
            zendesk_locale=os.getenv("ZENDESK_LOCALE", "en-us").strip(),
            max_articles=int(os.getenv("MAX_ARTICLES", "40")),
            chunk_max_tokens=int(os.getenv("CHUNK_MAX_TOKENS", "400")),
            chunk_overlap_tokens=int(os.getenv("CHUNK_OVERLAP_TOKENS", "40")),
            output_dir=Path(os.getenv("OUTPUT_DIR", "data/articles")),
            state_file=Path(os.getenv("STATE_FILE", "data/state.json")),
            last_run_file=Path(os.getenv("LAST_RUN_FILE", "data/last_run.json")),
        )
