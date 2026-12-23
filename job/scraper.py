from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

import requests

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RawArticle:
    article_id: str
    title: str
    slug: str
    html_url: str
    updated_at: str
    body_html: str


def slugify(text: str, fallback: str = "article") -> str:
    """Convert an article title into a clean, filesystem-safe slug."""
    cleaned = text.lower().strip()
    cleaned = re.sub(r"[^a-z0-9]+", "-", cleaned)
    cleaned = cleaned.strip("-")
    return cleaned[:90] or fallback


class ZendeskScraper:
    """Fetches published Help Center articles via the public Zendesk REST API."""

    def __init__(
        self,
        base_url: str = "https://support.optisigns.com",
        locale: str = "en-us",
        timeout: int = 30,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.locale = locale
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/json",
                "User-Agent": "kb-sync-bot/1.0 (+https://support.optisigns.com)",
            }
        )

    def _to_raw_article(self, item: dict[str, Any]) -> RawArticle | None:
        if item.get("draft"):
            return None
        body = (item.get("body") or "").strip()
        if not body:
            return None

        article_id = str(item["id"])
        title = (item.get("title") or f"Article {article_id}").strip()
        html_url = (item.get("html_url") or "").strip()
        updated_at = (item.get("updated_at") or item.get("edited_at") or "").strip()
        slug = slugify(title, fallback=f"article-{article_id}")
        return RawArticle(
            article_id=article_id,
            title=title,
            slug=slug,
            html_url=html_url,
            updated_at=updated_at,
            body_html=body,
        )

    def _fetch_search_articles(self, query: str, per_page: int = 10) -> list[RawArticle]:
        url = f"{self.base_url}/api/v2/help_center/articles/search.json"
        params = {"query": query, "locale": self.locale, "per_page": per_page}
        resp = self.session.get(url, params=params, timeout=self.timeout)
        resp.raise_for_status()
        payload = resp.json()
        results: list[RawArticle] = []
        for item in payload.get("results", []):
            parsed = self._to_raw_article(item)
            if parsed is not None:
                results.append(parsed)
        return results

    def fetch_articles(
        self,
        max_articles: int = 40,
        priority_queries: tuple[str, ...] = ("YouTube",),
    ) -> list[RawArticle]:
        """Fetch up to `max_articles` articles (0 = fetch all)."""
        articles_by_id: dict[str, RawArticle] = {}

        if max_articles > 0 and priority_queries:
            for query in priority_queries:
                try:
                    for art in self._fetch_search_articles(query=query, per_page=5):
                        articles_by_id.setdefault(art.article_id, art)
                except requests.RequestException as exc:
                    logger.warning("Priority search for %r failed: %s", query, exc)

        next_url: str | None = (
            f"{self.base_url}/api/v2/help_center/{self.locale}/articles.json?per_page=100"
        )
        while next_url:
            if max_articles > 0 and len(articles_by_id) >= max_articles:
                break
            resp = self.session.get(next_url, timeout=self.timeout)
            resp.raise_for_status()
            payload = resp.json()

            for item in payload.get("articles", []):
                parsed = self._to_raw_article(item)
                if parsed is None:
                    continue
                articles_by_id.setdefault(parsed.article_id, parsed)
                if max_articles > 0 and len(articles_by_id) >= max_articles:
                    break

            next_url = payload.get("next_page")

        used_slugs: set[str] = set()
        final_articles: list[RawArticle] = []
        for art in articles_by_id.values():
            slug = art.slug
            if slug in used_slugs:
                slug = f"{slug}-{art.article_id}"
            used_slugs.add(slug)
            final_articles.append(
                RawArticle(
                    article_id=art.article_id,
                    title=art.title,
                    slug=slug,
                    html_url=art.html_url,
                    updated_at=art.updated_at,
                    body_html=art.body_html,
                )
            )

        logger.info("Fetched %d published articles from %s", len(final_articles), self.base_url)
        return final_articles
