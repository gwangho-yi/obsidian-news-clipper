import asyncio
from datetime import date
from pathlib import Path

from capture import Capture
from clipper import clip_url, extract_text, sanitize_filename, unique_path

TODAY = date(2026, 12, 5)
PNG = b"\x89PNG\r\n\x1a\nfake"
URL = "https://news.example.com/a/1"


def page(body: str, title: str = "테스트 기사") -> str:
    return f"<html><head><title>{title}</title></head><body>{body}</body></html>"


def fake_capture(html: str, image: bytes | None = PNG, error: str | None = None):
    async def cap(url: str) -> Capture:
        return Capture(url, html, image, error)
    return cap


def run(url, root, cap):
    return asyncio.run(clip_url(url, root, cap, TODAY))


def test_sanitize_filename():
    assert sanitize_filename('a/b:c?"d<e>f|g*h\\i#j') == "abcdefghij"
    assert sanitize_filename("  제목  ") == "제목"
    assert sanitize_filename("///") == "untitled"


def test_unique_path_adds_suffix(tmp_path: Path):
    (tmp_path / "기사.md").write_text("x")
    assert unique_path(tmp_path, "기사", ".md") == tmp_path / "기사 (2).md"
    (tmp_path / "기사 (2).md").write_text("x")
    assert unique_path(tmp_path, "기사", ".md") == tmp_path / "기사 (3).md"


def test_note_has_screenshot_then_text(tmp_path: Path):
    html = page("<nav>메뉴</nav><article><p>본문 내용</p><img src='x.jpg'></article><footer>푸터</footer>")
    r = run(URL, tmp_path, fake_capture(html))
    assert r.ok and r.screenshot
    note = Path(r.path)
    assert note == tmp_path / "2026" / "2026-12-05 테스트 기사.md"
    assert (tmp_path / "2026" / "attachments" / "2026-12-05 테스트 기사.webp").read_bytes() == PNG
    text = note.read_text()
    assert text.index("![[2026-12-05 테스트 기사.webp]]") < text.index("본문 내용")
    assert "메뉴" not in text and "푸터" not in text and "x.jpg" not in text
    for line in (f"source: {URL}", "published: 2026-12-05", "tags: [news]"):
        assert line in text


def test_marked_target_wins_over_largest_article():
    html = page("<article data-clip-target='1'><p>표시된 본문</p></article>"
                "<article><p>더 긴 다른 아티클 더 긴 다른 아티클 더 긴 다른 아티클</p></article>")
    _, body = extract_text(html, URL)
    assert "표시된 본문" in body and "다른 아티클" not in body


def test_unmarked_picks_largest_article_and_absolutizes_links():
    html = page("<article><p>요약 세 줄</p></article>"
                "<article><p>진짜 본문이 훨씬 깁니다. 진짜 본문이 훨씬 깁니다.</p><a href='/arti/x'>링크</a></article>")
    _, body = extract_text(html, URL)
    assert "진짜 본문" in body and "요약 세 줄" not in body
    assert "(https://news.example.com/arti/x)" in body


def test_falls_back_to_body():
    _, body = extract_text(page("<div><p>아티클 없는 본문</p></div>"), URL)
    assert "아티클 없는 본문" in body


def test_screenshot_failure_still_saves_text(tmp_path: Path):
    r = run(URL, tmp_path, fake_capture(page("<article><p>글</p></article>"), image=None, error="screenshot failed"))
    assert r.ok and not r.screenshot and r.error == "screenshot failed"
    text = Path(r.path).read_text()
    assert "![[" not in text and "글" in text


def test_capture_exception_returns_not_ok(tmp_path: Path):
    async def boom(url):
        raise RuntimeError("HTTP 404")
    r = run(URL, tmp_path, boom)
    assert not r.ok and "404" in r.error


from datetime import date as _date  # noqa: E402

from clipper import extract_published  # noqa: E402


def test_published_from_meta():
    html = page("<p>x</p>").replace("<head>", "<head><meta property='article:published_time' content='2026-12-02T08:03:05+09:00'>")
    assert extract_published(html) == _date(2026, 12, 2)


def test_published_from_json_ld():
    ld = '<script type="application/ld+json">{"@type":"NewsArticle","datePublished":"2026-12-04T10:00:00Z"}</script>'
    assert extract_published(page(ld)) == _date(2026, 12, 4)


def test_published_from_naver_data_date_time():
    html = page('<span class="media_end_head_info_datestamp_time _ARTICLE_DATE_TIME" data-date-time="2026-11-30 17:37:13">x</span>')
    assert extract_published(html) == _date(2026, 11, 30)


def test_published_from_time_tag_and_none():
    assert extract_published(page('<time datetime="2026-10-01T09:00">x</time>')) == _date(2026, 10, 1)
    assert extract_published(page("<p>날짜 없음</p>")) is None


def test_note_uses_published_date(tmp_path: Path):
    html = page("<article><p>본문</p></article>").replace(
        "<head>", "<head><meta property='article:published_time' content='2026-11-30T17:37:13+09:00'>")
    r = run(URL, tmp_path, fake_capture(html))
    note = Path(r.path)
    assert note.name == "2026-11-30 테스트 기사.md"
    assert (tmp_path / "2026" / "attachments" / "2026-11-30 테스트 기사.webp").exists()
    text = note.read_text()
    assert "published: 2026-11-30\nclipped: 2026-12-05\n" in text


def test_note_without_published_falls_back_to_today(tmp_path: Path):
    r = run(URL, tmp_path, fake_capture(page("<article><p>본문</p></article>")))
    assert Path(r.path).name == "2026-12-05 테스트 기사.md"
    assert "published: 2026-12-05" in Path(r.path).read_text()
