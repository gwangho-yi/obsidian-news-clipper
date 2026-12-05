# Obsidian News Clipper Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** URL 목록을 받아 `<article>` 본문·이미지를 Obsidian `개인공부/news/<연도>/`에 저장하는 stdio MCP 서버.

**Architecture:** `clipper.py`(순수 로직: HTML→마크다운, 이미지 저장, 파일명)와 `server.py`(FastMCP 도구 래퍼)로 분리. 네트워크는 `httpx.Client`를 주입해 테스트에서 `MockTransport`로 대체.

**Tech Stack:** Python ≥3.11 (uv 관리), mcp(FastMCP), httpx, beautifulsoup4, markdownify, pytest.

**Spec:** `docs/superpowers/specs/2026-12-05-obsidian-news-clipper-design.md`

## Global Constraints
- 기본 루트: `~/Documents/Obsidian/개인공부/news`, 환경변수 `NEWS_CLIPPER_ROOT`로 덮어씀
- 노트 경로: `<root>/<YYYY>/<제목>.md`, 이미지: `<root>/<YYYY>/attachments/<제목>-<n>.<ext>`
- frontmatter 키: `source`, `title`, `clipped`(YYYY-MM-DD), `tags: [news]`
- 이미지 임베드: `![[<파일명>]]`
- 중복 파일명: `제목 (2).md`, `제목 (3).md` …
- 설계 변경(내 판단): 단일 파일 대신 `pyproject.toml` + 두 모듈 — 테스트 가능성 때문

## Review Focus
1. `<article>` 없음 → `<body>` 전체 사용
2. lazy-load 이미지(`data-src`, `srcset`만 있음) → 실제 URL로 다운로드
3. 이미지 하나 다운로드 실패 → 노트는 저장, 원본 URL 링크로 남김
4. 한 URL 실패(404, 타임아웃) → 나머지 URL 계속 처리, 결과에 에러 표시
5. 제목에 `/ : ? " < > | * \ #` 등 → 제거, 빈 제목이면 `untitled`

---

### Task 1: clipper 핵심 로직

**Files:** Create `pyproject.toml`, `clipper.py`, `tests/test_clipper.py`

**Interfaces — Produces:**
- `sanitize_filename(name: str) -> str`
- `unique_path(directory: Path, stem: str, ext: str) -> Path`
- `clip_url(url: str, root: Path, client: httpx.Client, today: date) -> ClipResult`
- `@dataclass ClipResult(url: str, ok: bool, path: str | None, images: int, error: str | None)`

- [ ] Step 1: 테스트 작성 — `test_sanitize_filename`(금지문자 제거, 빈→`untitled`), `test_unique_path_adds_suffix`, `test_clip_uses_article`(article 밖 텍스트 미포함, frontmatter 키 존재, 경로 `root/2026/제목.md`), `test_clip_falls_back_to_body`, `test_clip_lazy_image_downloaded`(`data-src` 이미지 → attachments에 파일, 노트에 `![[`), `test_image_failure_keeps_link`, `test_http_error_returns_not_ok`
- [ ] Step 2: `uv run pytest` → FAIL
- [ ] Step 3: 구현. 제목은 `og:title` → `<title>` → `<h1>` 순. 이미지 src 우선순위 `data-src`, `data-original`, `data-lazy-src`, `src`, `srcset` 첫 항목; `urljoin`으로 절대화; 확장자는 Content-Type → URL 순, 기본 `.jpg`. 이미지 태그를 placeholder 텍스트로 치환 후 markdownify, placeholder를 임베드로 교체. `script/style/noscript/iframe` 제거.
- [ ] Step 4: `uv run pytest` → PASS

### Task 2: MCP 서버 + 실사용 검증 + 등록

**Files:** Create `server.py`, `README.md`

**Interfaces — Consumes:** `clip_url`, `ClipResult`. **Produces:** MCP tool `clip_articles(urls: list[str]) -> str`(사람이 읽는 결과 요약).

- [ ] Step 1: `server.py` — FastMCP("obsidian-news-clipper"), 브라우저 UA·timeout 20s·follow_redirects의 httpx.Client, URL별 `clip_url` 호출
- [ ] Step 2: 실제 기사 URL 2~3개로 `clip_url`을 임시 루트에 실행, 결과 노트 확인
- [ ] Step 3: `claude mcp add --scope user obsidian-news-clipper -- uv run --directory <path> server.py`, `claude mcp list`에서 Connected 확인
