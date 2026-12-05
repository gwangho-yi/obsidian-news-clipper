"""Turn a captured article (HTML + node screenshot) into an Obsidian note."""

from __future__ import annotations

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
    year_dir = root / str(today.year)
    year_dir.mkdir(parents=True, exist_ok=True)
    note_path = unique_path(year_dir, sanitize_filename(title), ".md")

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
