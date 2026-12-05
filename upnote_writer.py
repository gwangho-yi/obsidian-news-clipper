"""Create UpNote notes through the upnote:// x-callback-url scheme (macOS)."""

from __future__ import annotations

import asyncio
import base64
import os
import tempfile
from datetime import date
from urllib.parse import quote

CREATE_NOTE = "upnote://x-callback-url/note/new"


def notebook_path(parent: str, published: date) -> str:
    """UpNote's `notebook` param matches top-level names only (an unknown name
    creates a new top-level notebook); a "Parent/Child" path reaches a sub-notebook."""
    return f"{parent}/{published.year}"


def build_note_text(
    source: str,
    published: date,
    image: bytes | None,
    body: str,
    mime: str = "image/webp",
    clipped: date | None = None,
) -> str:
    """Markdown body: source line, screenshot (as data URI), then the article text.

    UpNote imports a data: URI image as its own attachment; file:// paths are dropped.
    """
    line = f"출처: [{source}]({source}) · 발행: {published.isoformat()}"
    if clipped:
        line += f" · 스크랩: {clipped.isoformat()}"
    parts = [line]
    if image:
        parts.append(f"![](data:{mime};base64,{base64.b64encode(image).decode()})")
    parts.append("## 본문")
    parts.append(body)
    return "\n\n".join(parts) + "\n"


def note_title(published: date, title: str) -> str:
    """Date prefix so UpNote's title sort is chronological."""
    return f"{published.isoformat()} {title}"


def build_create_url(title: str, text: str, notebook: str) -> str:
    params = {"title": title, "text": text, "notebook": notebook, "markdown": "true"}
    return CREATE_NOTE + "?" + "&".join(f"{k}={quote(v, safe='')}" for k, v in params.items())


async def open_url(url: str) -> None:
    """Hand the URL to UpNote.

    Screenshot URLs run to several MB, past the argv limit of `open`, so the URL
    is written to a temp file and AppleScript reads it from there.
    """
    fd, path = tempfile.mkstemp(prefix="upnote-", suffix=".url")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(url)
        script = f'open location (read POSIX file "{path}" as «class utf8»)'
        proc = await asyncio.create_subprocess_exec(
            "osascript", "-e", script,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        _, err = await asyncio.wait_for(proc.communicate(), timeout=60)
        if proc.returncode != 0:
            raise RuntimeError(f"osascript failed: {err.decode(errors='replace').strip()}")
    finally:
        os.unlink(path)
