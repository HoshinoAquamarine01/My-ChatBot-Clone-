from pathlib import Path

from job.state import ArticleState, StateStore, compute_content_hash


def test_state_store_detects_added_updated_and_skipped(tmp_path: Path):
    state_file = tmp_path / "state.json"
    store = StateStore(state_file)
    store.load()

    h1 = compute_content_hash("# Doc v1")
    assert store.classify("101", h1, "2026-12-01T00:00:00Z") == "added"

    store.upsert(
        ArticleState(
            article_id="101",
            slug="doc",
            html_url="https://example.com/101",
            updated_at="2026-12-01T00:00:00Z",
            content_hash=h1,
            document_name="fileSearchStores/s1/documents/d1",
        )
    )
    store.save(store_name="fileSearchStores/s1")

    reloaded = StateStore(state_file)
    reloaded.load()

    assert reloaded.classify("101", h1, "2026-12-01T00:00:00Z") == "skipped"
    h2 = compute_content_hash("# Doc v2 with new section")
    assert reloaded.classify("101", h2, "2026-12-02T00:00:00Z") == "updated"
    assert reloaded.classify("102", h1, "2026-12-02T00:00:00Z") == "added"
