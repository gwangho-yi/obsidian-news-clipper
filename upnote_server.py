"""MCP server: clip news articles (node screenshot + text) into UpNote."""

from __future__ import annotations

import asyncio
import os
from datetime import date

from mcp.server.mcpserver import MCPServer

from capture import USER_AGENT, ArticleCapturer
from clipper import extract_published, extract_text
from upnote_writer import build_create_url, build_note_text, note_title, notebook_path, open_url

DEFAULT_PARENT_NOTEBOOK = "뉴스"
# Give UpNote time to ingest one (multi-MB) note before the next URL arrives.
PAUSE_BETWEEN_NOTES = 2.0

mcp = MCPServer("upnote-news-clipper")


@mcp.tool()
async def clip_to_upnote(urls: list[str]) -> str:
    """Save each news article as a new UpNote note in the 뉴스/<year> notebook.

    For each URL, opens the page in headless Chrome, takes a node screenshot of
    the main <article> element (falls back to <body>), and creates a note titled
    with the article title: source line, screenshot, then the article text.
    UpNote gives no confirmation back, so "sent" means the note was handed to UpNote.
    """
    parent = os.environ.get("UPNOTE_NEWS_NOTEBOOK") or DEFAULT_PARENT_NOTEBOOK
    lines, sent = [], 0
    async with ArticleCapturer(USER_AGENT) as capture:
        for i, url in enumerate(u.strip() for u in urls):
            notebook = "?"
            try:
                cap = await capture(url)
                title, body = extract_text(cap.html, cap.final_url)
                published = extract_published(cap.html) or date.today()
                notebook = notebook_path(parent, published)
                title = note_title(published, title)
                text = build_note_text(cap.final_url, published, cap.image, body, cap.image_mime, date.today())
                if i:
                    await asyncio.sleep(PAUSE_BETWEEN_NOTES)
                await open_url(build_create_url(title, text, notebook))
            except Exception as e:
                lines.append(f"ERR {url}\n    -> {type(e).__name__}: {e}")
                continue
            sent += 1
            shot = "screenshot" if cap.image else f"NO screenshot ({cap.error})"
            lines.append(f"SENT {url}\n    -> 「{title}」 in {notebook} [{shot}]")
    return f"{sent}/{len(urls)} sent to UpNote\n\n" + "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
