from job.cleaner import format_article_markdown, html_to_clean_markdown
from job.scraper import RawArticle


def test_html_to_clean_markdown_preserves_headings_links_and_code_blocks():
    html = """
    <nav class="navbar">Top Navigation</nav>
    <div class="ad-banner">Buy Now!</div>
    <h2>Add a Video</h2>
    <p>See <a href="/hc/en-us/articles/12345">Related Guide</a> or jump to <a href="#steps">Steps</a>.</p>
    <pre><code class="language-json">{"type": "youtube"}</code></pre>
    <footer>Copyright footer</footer>
    <script>alert("xss")</script>
    """
    md = html_to_clean_markdown(html)

    assert "Top Navigation" not in md
    assert "Buy Now!" not in md
    assert "Copyright footer" not in md
    assert "alert(" not in md
    assert "## Add a Video" in md
    assert "[Related Guide](/hc/en-us/articles/12345)" in md
    assert "[Steps](#steps)" in md
    assert '```json\n{"type": "youtube"}\n```' in md


def test_format_article_markdown_includes_article_url_header():
    article = RawArticle(
        article_id="42",
        title="How to Use YouTube with OptiSigns",
        slug="how-to-use-youtube-with-optisigns",
        html_url="https://support.optisigns.com/hc/en-us/articles/42-youtube",
        updated_at="2026-12-01T00:00:00Z",
        body_html="<p>Step 1: Click <strong>Files/Assets</strong>.</p>",
    )
    md = format_article_markdown(article)

    assert md.startswith("# How to Use YouTube with OptiSigns\n")
    assert "Article URL: https://support.optisigns.com/hc/en-us/articles/42-youtube" in md
    assert "Last Updated: 2026-12-01T00:00:00Z" in md
    assert "**Files/Assets**" in md
