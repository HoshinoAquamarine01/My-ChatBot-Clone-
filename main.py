from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from job.cleaner import format_article_markdown
from job.config import Settings
from job.scraper import ZendeskScraper
from job.state import ArticleState, StateStore, compute_content_hash
from job.uploader import GeminiFileSearchUploader, estimate_chunk_count

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("kb-sync")


def run_sync(settings: Settings, dry_run: bool = False) -> dict:
    """Execute one full scrape -> clean -> delta detect -> API upload cycle."""
    started_at = datetime.now(timezone.utc).isoformat()
    settings.output_dir.mkdir(parents=True, exist_ok=True)

    state = StateStore(settings.state_file)
    state.load()

    uploader: GeminiFileSearchUploader | None = None
    store_name: str | None = settings.store_name
    remote_docs: dict[str, tuple[str, str]] = {}

    if not dry_run:
        uploader = GeminiFileSearchUploader(
            api_key=settings.api_key,
            store_display_name=settings.store_display_name,
            store_name=settings.store_name,
            chunk_max_tokens=settings.chunk_max_tokens,
            chunk_overlap_tokens=settings.chunk_overlap_tokens,
        )
        store_name = uploader.ensure_store()
        remote_docs = uploader.list_remote_documents()

        for art_id, (doc_name, remote_hash) in remote_docs.items():
            if art_id not in state.records and remote_hash:
                state.upsert(
                    ArticleState(
                        article_id=art_id,
                        slug="",
                        html_url="",
                        updated_at="",
                        content_hash=remote_hash,
                        document_name=doc_name,
                    )
                )

    scraper = ZendeskScraper(
        base_url=settings.zendesk_base_url,
        locale=settings.zendesk_locale,
    )
    articles = scraper.fetch_articles(max_articles=settings.max_articles)

    counts = {"added": 0, "updated": 0, "skipped": 0}
    files_uploaded = 0
    chunks_embedded = 0

    for article in articles:
        markdown = format_article_markdown(article)
        content_hash = compute_content_hash(markdown)
        md_path: Path = settings.output_dir / f"{article.slug}.md"
        md_path.write_text(markdown, encoding="utf-8")

        action = state.classify(article.article_id, content_hash, article.updated_at)
        counts[action] += 1

        if action == "skipped":
            continue

        existing = state.records.get(article.article_id)
        old_doc_name = (existing.document_name if existing else None) or (
            remote_docs.get(article.article_id, (None, ""))[0]
        )

        if dry_run:
            est_chunks = estimate_chunk_count(
                markdown,
                max_tokens=settings.chunk_max_tokens,
                overlap_tokens=settings.chunk_overlap_tokens,
            )
            files_uploaded += 1
            chunks_embedded += est_chunks
            new_doc_name = old_doc_name
            logger.info("[DRY-RUN] Would upload %s (%s, ~%d chunks)", md_path.name, action, est_chunks)
        else:
            assert uploader is not None
            if action == "updated" and old_doc_name:
                uploader.delete_document(old_doc_name)
            result = uploader.upload_markdown_file(
                file_path=md_path,
                article_id=article.article_id,
                content_hash=content_hash,
                html_url=article.html_url,
            )
            files_uploaded += 1
            chunks_embedded += result.estimated_chunks
            new_doc_name = result.document_name

        state.upsert(
            ArticleState(
                article_id=article.article_id,
                slug=article.slug,
                html_url=article.html_url,
                updated_at=article.updated_at,
                content_hash=content_hash,
                document_name=new_doc_name,
            )
        )

    if not dry_run:
        state.save(store_name=store_name)

    summary = {
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "dry_run": dry_run,
        "store_name": store_name,
        "total_scraped": len(articles),
        "added": counts["added"],
        "updated": counts["updated"],
        "skipped": counts["skipped"],
        "files_uploaded": files_uploaded,
        "chunks_embedded": chunks_embedded,
    }

    settings.last_run_file.parent.mkdir(parents=True, exist_ok=True)
    settings.last_run_file.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    logger.info(
        "Sync complete | scraped=%d | added=%d | updated=%d | skipped=%d | files_uploaded=%d | chunks_embedded=%d",
        summary["total_scraped"],
        summary["added"],
        summary["updated"],
        summary["skipped"],
        summary["files_uploaded"],
        summary["chunks_embedded"],
    )
    return summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape support docs and delta-sync to Gemini File Search Store.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Scrape, clean Markdown, and compute delta without calling Gemini API.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    settings = Settings.from_env()
    run_sync(settings=settings, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
