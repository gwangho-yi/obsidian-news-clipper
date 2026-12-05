"""Turn a captured article (HTML + node screenshot) into an Obsidian note."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Awaitable, Callable
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from markdownify import markdownify

from capture import TARGET_ATTR, Capture

FORBIDDEN = re.compile(r'[\\/:*?"<>|#^\[\]\x00-\x1f]')
STRIP_TAGS = ("script", "style", "noscript", "iframe", "svg", "form", "button", "img", "picture", "figure", "audio", "video")

CaptureFn = Callable[[str], Awaitable[Capture]]


@dataclass
class ClipResult:
    url: str
    ok: bool
    path: str | None = None
    screenshot: bool = False
    error: str | None = None


def sanitize_filename(name: str) -> str:
    cleaned = FORBIDDEN.sub("", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned[:120].strip() or "untitled"


def unique_path(directory: Path, stem: str, ext: str) -> Path:
    candidate = directory / f"{stem}{ext}"
    n = 2
    while candidate.exists():
        candidate = directory / f"{stem} ({n}){ext}"
        n += 1
    return candidate


def _title(soup: BeautifulSoup) -> str:
    og = soup.find("meta", attrs={"property": "og:title"})
    if og and og.get("content"):
        return og["content"].strip()
    if soup.title and soup.title.string:
        return soup.title.string.strip()
    h1 = soup.find("h1")
    return h1.get_text(strip=True) if h1 else ""


DATE_RE = re.compile(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})")
PUBLISHED_META = (
    {"property": "article:published_time"},
    {"name": "article:published_time"},
    {"property": "og:article:published_time"},
    {"itemprop": "datePublished"},
    {"name": "pubdate"},
    {"name": "date"},
)


def _parse_date(value: str | None) -> date | None:
    m = DATE_RE.search(value or "")
    if not m:
        return None
    try:
        return date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return None


def _json_ld_dates(soup: BeautifulSoup):
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        stack = [data]
        while stack:
            item = stack.pop()
            if isinstance(item, list):
                stack.extend(item)
            elif isinstance(item, dict):
                if "datePublished" in item:
                    yield item["datePublished"]
                stack.extend(v for v in item.values() if isinstance(v, (dict, list)))


def extract_published(html: str) -> date | None:
    """Article publish date from common page metadata, or None."""
    soup = BeautifulSoup(html, "html.parser")
    candidates = []
    for attrs in PUBLISHED_META:
        tag = soup.find("meta", attrs=attrs)
        if tag:
            candidates.append(tag.get("content"))
    candidates.extend(_json_ld_dates(soup))
    naver = soup.select_one("._ARTICLE_DATE_TIME[data-date-time], [data-date-time]")  # Naver News
    if naver:
        candidates.append(naver.get("data-date-time"))
    t = soup.find("time", attrs={"datetime": True})
    if t:
        candidates.append(t["datetime"])
    for value in candidates:
        if isinstance(value, str) and (d := _parse_date(value)):
            return d
    return None


def extract_text(html: str, base: str) -> tuple[str, str]:
    """Return (title, markdown body text) of the main article. Images are dropped."""
    soup = BeautifulSoup(html, "html.parser")
    title = _title(soup) or urlparse(base).path.rsplit("/", 1)[-1]
    content = soup.find(attrs={TARGET_ATTR: True})
    if content is None:
        articles = soup.find_all("article")
        content = max(articles, key=lambda a: len(a.get_text(strip=True))) if articles else (soup.body or soup)
    for tag in content.find_all(STRIP_TAGS):
        tag.decompose()
    for a in content.find_all("a", href=True):
        a["href"] = urljoin(base, a["href"])
    body = markdownify(str(content), heading_style="ATX", bullets="-")
    body = re.sub(r"[ \t]+\n", "\n", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return title, body


async def clip_url(url: str, root: Path, capture: CaptureFn, today: date) -> ClipResult:
    try:
        cap = await capture(url)
    except Exception as e:
        return ClipResult(url, False, error=f"{type(e).__name__}: {e}")

    title, body = extract_text(cap.html, cap.final_url)
    published = extract_published(cap.html) or today
    year_dir = root / str(published.year)
    year_dir.mkdir(parents=True, exist_ok=True)
    # Date prefix so the file explorer's name sort is chronological.
    note_path = unique_path(year_dir, f"{published.isoformat()} {sanitize_filename(title)}", ".md")

    embed = ""
    if cap.image:
        attach_dir = year_dir / "attachments"
        attach_dir.mkdir(parents=True, exist_ok=True)
        img_path = unique_path(attach_dir, note_path.stem, cap.image_ext)
        img_path.write_bytes(cap.image)
        embed = f"![[{img_path.name}]]\n\n"

    safe_title = title.replace('"', '\\"')
    note = (
        "---\n"
        f"source: {cap.final_url}\n"
        f'title: "{safe_title}"\n'
        f"published: {published.isoformat()}\n"
        f"clipped: {today.isoformat()}\n"
        "tags: [news]\n"
        "---\n\n"
        f"# {title}\n\n"
        f"{embed}"
        "## 본문\n\n"
        f"{body}\n"
    )
    note_path.write_text(note, encoding="utf-8")
    return ClipResult(url, True, path=str(note_path), screenshot=bool(cap.image), error=cap.error)
