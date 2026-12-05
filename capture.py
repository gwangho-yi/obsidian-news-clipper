"""Render a page in headless Chrome and take a node screenshot of its main <article>."""

from __future__ import annotations

from dataclasses import dataclass

from playwright.async_api import Browser, async_playwright

from imaging import encode_screenshot

TARGET_ATTR = "data-clip-target"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Mark the <article> with the most text (falls back to <body>) so the screenshot
# and the text extraction use the same element.
MARK_TARGET_JS = f"""
() => {{
  const arts = [...document.querySelectorAll('article')];
  let el = document.body;
  if (arts.length) el = arts.reduce((a, b) => (b.innerText.length > a.innerText.length ? b : a));
  el.setAttribute('{TARGET_ATTR}', '1');
}}
"""

# Scroll through the target so lazy-loaded images load, then back to the top.
SCROLL_JS = f"""
async () => {{
  const el = document.querySelector('[{TARGET_ATTR}]');
  const r = el.getBoundingClientRect();
  const top = r.top + window.scrollY, bottom = top + r.height;
  for (let y = top; y < bottom; y += window.innerHeight * 0.7) {{
    window.scrollTo(0, y);
    await new Promise(res => setTimeout(res, 150));
  }}
  window.scrollTo(0, 0);
  el.querySelectorAll('img').forEach(img => {{ img.loading = 'eager'; }});
}}
"""

# Hide fixed/sticky overlays (headers, banners) that would cover the element.
# Sites switch headers to position:fixed only after scrolling, so keep re-checking
# while the screenshot is taken.
HIDE_OVERLAYS_JS = f"""
() => {{
  const target = document.querySelector('[{TARGET_ATTR}]');
  const hide = () => {{
    for (const el of document.querySelectorAll('body *')) {{
      if (target.contains(el) || el.contains(target)) continue;
      const pinned = [null, '::before', '::after'].some(pe => {{
        const pos = getComputedStyle(el, pe).position;
        return pos === 'fixed' || pos === 'sticky';
      }});
      if (pinned) el.style.setProperty('visibility', 'hidden', 'important');
    }}
  }};
  hide();
  window.__clipHide = setInterval(hide, 50);
  window.addEventListener('scroll', hide, {{ passive: true }});
}}
"""


@dataclass
class Capture:
    final_url: str
    html: str
    image: bytes | None
    error: str | None = None
    image_ext: str = ".webp"
    image_mime: str = "image/webp"


class ArticleCapturer:
    """Holds one Chrome instance for a batch of URLs."""

    def __init__(self, user_agent: str, scale: float = 2.0):
        self.user_agent = user_agent
        self.scale = scale
        self._pw = None
        self._browser: Browser | None = None

    async def __aenter__(self) -> "ArticleCapturer":
        self._pw = await async_playwright().start()
        try:
            self._browser = await self._pw.chromium.launch(channel="chrome", headless=True)
        except Exception:
            self._browser = await self._pw.chromium.launch(headless=True)
        return self

    async def __aexit__(self, *exc) -> None:
        if self._browser:
            await self._browser.close()
        if self._pw:
            await self._pw.stop()

    async def __call__(self, url: str) -> Capture:
        ctx = await self._browser.new_context(
            user_agent=self.user_agent,
            viewport={"width": 1280, "height": 900},
            device_scale_factor=self.scale,
            locale="ko-KR",
        )
        page = await ctx.new_page()
        try:
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            if resp is not None and resp.status >= 400:
                raise RuntimeError(f"HTTP {resp.status}")
            try:
                await page.wait_for_load_state("networkidle", timeout=8000)
            except Exception:
                pass
            await page.evaluate(MARK_TARGET_JS)
            html = await page.content()
            image, ext, mime, err = None, ".webp", "image/webp", None
            try:
                await page.evaluate(SCROLL_JS)
                try:
                    await page.wait_for_load_state("networkidle", timeout=5000)
                except Exception:
                    pass
                target = page.locator(f"[{TARGET_ATTR}]").first
                await page.evaluate(HIDE_OVERLAYS_JS)
                await target.scroll_into_view_if_needed(timeout=5000)
                await page.wait_for_timeout(300)
                png = await target.screenshot(timeout=20000)
                image, ext, mime = encode_screenshot(png)
            except Exception as e:
                err = f"screenshot failed: {e}"
            return Capture(page.url, html, image, err, ext, mime)
        finally:
            await ctx.close()
