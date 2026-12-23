from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag
from markdownify import MarkdownConverter

from job.scraper import RawArticle

NOISE_TAGS = ("script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg")
NOISE_CLASS_PATTERN = re.compile(
    r"\b(ad|ads|advert|banner|cookie|nav|navbar|sidebar|promo|breadcrumb|social-share|footer)\b",
    re.IGNORECASE,
)


class _CleanMarkdownConverter(MarkdownConverter):
    """Custom markdownify converter preserving fenced code blocks and relative links."""

    def convert_pre(self, el: Tag, text: str, parent_tags: set[str] | None = None, **kwargs) -> str:
        code_tag = el.find("code")
        language = ""
        if code_tag:
            for cls in code_tag.get("class") or []:
                match = re.match(r"(?:language|lang)-([a-zA-Z0-9_+-]+)", str(cls))
                if match:
                    language = match.group(1)
                    break
            raw_code = code_tag.get_text()
        else:
            raw_code = el.get_text()
        raw_code = raw_code.strip("\n")
        return f"\n\n```{language}\n{raw_code}\n```\n\n"

    def convert_a(self, el: Tag, text: str, parent_tags: set[str] | None = None, **kwargs) -> str:
        href = (el.get("href") or "").strip()
        label = text.strip()
        if not href:
            return label
        if not label:
            return f"<{href}>"
        return f"[{label}]({href})"


def html_to_clean_markdown(html: str) -> str:
    """Strip navigation/ads/noise and convert HTML to normalized Markdown."""
    soup = BeautifulSoup(html or "", "html.parser")

    for tag_name in NOISE_TAGS:
        for tag in soup.find_all(tag_name):
            tag.decompose()

    for tag in list(soup.find_all(True)):
        if not isinstance(tag, Tag) or tag.attrs is None:
            continue
        classes = " ".join(tag.get("class") or [])
        elem_id = str(tag.get("id") or "")
        role = str(tag.get("role") or "")
        if (
            role in {"navigation", "banner", "complementary"}
            or NOISE_CLASS_PATTERN.search(classes)
            or NOISE_CLASS_PATTERN.search(elem_id)
        ):
            tag.decompose()

    for tag in soup.find_all(True):
        if "style" in tag.attrs:
            del tag.attrs["style"]

    converter = _CleanMarkdownConverter(
        heading_style="ATX",
        bullets="-",
        strip=["iframe"],
    )
    md = converter.convert_soup(soup)

    md = md.replace("\r\n", "\n").replace("\r", "\n")
    md = re.sub(r"[ \t]+\n", "\n", md)
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip()


def format_article_markdown(article: RawArticle) -> str:
    """Wrap cleaned article body with canonical metadata header for RAG citations."""
    body_md = html_to_clean_markdown(article.body_html)
    header_lines = [
        f"# {article.title}",
        "",
        f"Article URL: {article.html_url}",
    ]
    if article.updated_at:
        header_lines.append(f"Last Updated: {article.updated_at}")
    header_lines.extend(["", "---", ""])
    return "\n".join(header_lines) + body_md + "\n"
