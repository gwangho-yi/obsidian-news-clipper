"""MCP server: clip news articles (node screenshot + text) into an Obsidian vault."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from capture import ArticleCapturer
from clipper import clip_url

DEFAULT_ROOT = Path.home() / "Documents" / "Obsidian" / "개인공부" / "news"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

mcp = MCPServer("obsidian-news-clipper")


def _root() -> Path:
    return Path(os.environ.get("NEWS_CLIPPER_ROOT") or DEFAULT_ROOT).expanduser()


@mcp.tool()
async def clip_articles(urls: list[str]) -> str:
    """Save news articles to the Obsidian vault (개인공부/news/<year>/).

    For each URL, opens the page in headless Chrome, takes a node screenshot of
    the main <article> element (falls back to <body>), and writes a Markdown note
    with the screenshot embedded followed by the article text.
    """
    root = _root()
    lines = []
    ok = 0
    async with ArticleCapturer(USER_AGENT) as capture:
        for url in urls:
            r = await clip_url(url.strip(), root, capture, date.today())
            if r.ok:
                ok += 1
                shot = "screenshot" if r.screenshot else f"NO screenshot ({r.error})"
                lines.append(f"OK  {url}\n    -> {r.path} [{shot}]")
            else:
                lines.append(f"ERR {url}\n    -> {r.error}")
    return f"{ok}/{len(urls)} clipped\n\n" + "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
