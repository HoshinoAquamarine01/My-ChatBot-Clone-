from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from job.uploader import GeminiFileSearchUploader, estimate_chunk_count


def test_estimate_chunk_count_respects_window_and_overlap():
    assert estimate_chunk_count("") == 0
    assert estimate_chunk_count("short doc with ten words total right here now") == 1
    long_text = " ".join(["word"] * 800)
    assert estimate_chunk_count(long_text, max_tokens=400, overlap_tokens=40) >= 3


def test_uploader_creates_store_and_uploads_file(tmp_path: Path):
    md_file = tmp_path / "youtube.md"
    md_file.write_text("# YouTube\n\nArticle URL: https://example.com\n\nSteps here.", encoding="utf-8")

    fake_client = MagicMock()
    fake_client.file_search_stores.list.return_value = []
    fake_client.file_search_stores.create.return_value = SimpleNamespace(
        name="fileSearchStores/store-123"
    )
    fake_client.file_search_stores.upload_to_file_search_store.return_value = SimpleNamespace(
        done=True,
        error=None,
        response=SimpleNamespace(document_name="fileSearchStores/store-123/documents/doc-1"),
    )

    uploader = GeminiFileSearchUploader(
        api_key="test-key",
        store_display_name="kb-support-docs",
        chunk_max_tokens=400,
        chunk_overlap_tokens=40,
        poll_interval_seconds=0,
        client=fake_client,
    )
    result = uploader.upload_markdown_file(
        file_path=md_file,
        article_id="99",
        content_hash="abc123",
        html_url="https://example.com",
    )

    assert uploader.store_name == "fileSearchStores/store-123"
    assert result.document_name == "fileSearchStores/store-123/documents/doc-1"
    assert result.estimated_chunks == 1
    fake_client.file_search_stores.upload_to_file_search_store.assert_called_once()
