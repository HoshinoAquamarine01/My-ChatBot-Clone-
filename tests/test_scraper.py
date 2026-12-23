from unittest.mock import MagicMock

from job.scraper import ZendeskScraper, slugify


def test_slugify_normalizes_titles():
    assert slugify("How to Use YouTube with OptiSigns!") == "how-to-use-youtube-with-optisigns"
    assert slugify("   ???   ", fallback="article-1") == "article-1"


def test_zendesk_scraper_handles_pagination_and_deduplicates_slugs():
    session = MagicMock()

    resp_search = MagicMock()
    resp_search.json.return_value = {
        "results": [
            {
                "id": 1,
                "title": "YouTube Guide",
                "html_url": "https://support.optisigns.com/hc/en-us/articles/1",
                "updated_at": "2026-12-01T00:00:00Z",
                "draft": False,
                "body": "<p>YouTube steps</p>",
            }
        ]
    }

    resp_page1 = MagicMock()
    resp_page1.json.return_value = {
        "articles": [
            {
                "id": 2,
                "title": "YouTube Guide",
                "html_url": "https://support.optisigns.com/hc/en-us/articles/2",
                "updated_at": "2026-12-02T00:00:00Z",
                "draft": False,
                "body": "<p>Second guide</p>",
            },
            {
                "id": 3,
                "title": "Draft Article",
                "html_url": "https://support.optisigns.com/hc/en-us/articles/3",
                "updated_at": "2026-12-02T00:00:00Z",
                "draft": True,
                "body": "<p>Should be ignored</p>",
            },
        ],
        "next_page": None,
    }

    session.get.side_effect = [resp_search, resp_page1]

    scraper = ZendeskScraper(session=session)
    articles = scraper.fetch_articles(max_articles=5, priority_queries=("YouTube",))

    assert len(articles) == 2
    assert [a.article_id for a in articles] == ["1", "2"]
    assert articles[0].slug == "youtube-guide"
    assert articles[1].slug == "youtube-guide-2"
