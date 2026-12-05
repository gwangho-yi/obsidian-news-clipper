import base64
from datetime import date
from urllib.parse import parse_qs, urlparse

from upnote_writer import build_create_url, build_note_text, note_title, notebook_path

PNG = b"\x89PNG\r\n\x1a\nfake"
SRC = "https://n.news.naver.com/article/009/1?date=20261201"


def test_note_text_order_and_content():
    text = build_note_text(SRC, date(2026, 12, 5), PNG, "본문 첫 줄")
    assert text.startswith(f"출처: [{SRC}]({SRC}) · 발행: 2026-12-05")
    img = f"![](data:image/webp;base64,{base64.b64encode(PNG).decode()})"
    assert text.index(img) < text.index("## 본문") < text.index("본문 첫 줄")


def test_note_text_without_screenshot():
    text = build_note_text(SRC, date(2026, 12, 5), None, "글")
    assert "data:image" not in text and "## 본문" in text


def test_notebook_path_is_parent_slash_year():
    assert notebook_path("뉴스", date(2026, 12, 5)) == "뉴스/2026"
    assert notebook_path("뉴스", date(2027, 1, 1)) == "뉴스/2027"


def test_create_url_round_trips_params():
    url = build_create_url("제목 & 기호?", "본문 #1 &x=y", "뉴스/2026")
    parsed = urlparse(url)
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == "upnote://x-callback-url/note/new"
    q = parse_qs(parsed.query)
    assert q == {"title": ["제목 & 기호?"], "text": ["본문 #1 &x=y"], "notebook": ["뉴스/2026"], "markdown": ["true"]}


def test_note_title_has_date_prefix():
    assert note_title(date(2026, 11, 30), "기사 제목") == "2026-11-30 기사 제목"


def test_note_text_with_clipped_date():
    text = build_note_text(SRC, date(2026, 11, 30), None, "글", clipped=date(2026, 12, 5))
    assert text.startswith(f"출처: [{SRC}]({SRC}) · 발행: 2026-11-30 · 스크랩: 2026-12-05")
