# obsidian-news-clipper

기사 URL 목록을 받아 `<article>` 영역의 노드 스크린샷(헤드리스 Chrome)과 본문 텍스트를 Obsidian 볼트에 저장하는 MCP 서버.

- `<article>`이 여러 개면 텍스트가 가장 긴 것, 없으면 `<body>`
- 고정/스티키 헤더는 캡처 중 숨김, lazy-load 이미지는 스크롤로 로딩
- 노트 구조: frontmatter → `![[스크린샷.webp]]` → `## 본문`
- 스크린샷은 2배 해상도 WebP(품질 80), 16383px 초과 시 JPEG

- 저장 위치: `~/Documents/Obsidian/개인공부/news/<발행 연도>/<발행일> <제목>.md` (이미지: `attachments/`)
- 속성: `source`, `title`, `published`(발행일), `clipped`(스크랩한 날), `tags: [news]`
- 발행일: `article:published_time` 메타 → JSON-LD `datePublished` → 네이버 `data-date-time` → `<time>`, 못 찾으면 스크랩한 날
- 경로 변경: 환경변수 `NEWS_CLIPPER_ROOT`
- 도구: `clip_articles(urls: list[str])`

## 등록 (Claude Code, 사용자 범위)
```bash
claude mcp add --scope user obsidian-news-clipper -- uv run --directory ~/Projects/obsidian-news-clipper server.py
```

## 테스트
```bash
uv run pytest
```

## UpNote 버전 (`upnote_server.py`)

같은 캡처 로직으로 기사마다 UpNote 새 노트를 만든다 (macOS, `upnote://` URL scheme).

- 도구: `clip_to_upnote(urls: list[str])`
- 노트북: `뉴스/<연도>` (상위 이름은 환경변수 `UPNOTE_NEWS_NOTEBOOK`). 이름만 주면 최상위 노트북만 찾으므로 `상위/하위` 경로를 쓴다. 연도 하위 노트북은 미리 만들어 둘 것.
- 노트 제목: `<발행일> <기사 제목>`, 노트북은 발행 연도
- 노트: 출처·발행일·스크랩일 줄 → 스크린샷(data URI, UpNote가 첨부로 가져감) → `## 본문`
- 수 MB URL은 `open`의 인자 길이 제한을 넘어서 임시 파일 + AppleScript `open location`으로 연다.
- 한계: 태그 지정 불가, 생성 성공 여부 회신 없음.

```bash
claude mcp add --scope user upnote-news-clipper -- uv run --directory ~/Projects/obsidian-news-clipper upnote_server.py
```
