# obsidian-news-clipper

기사 URL 목록을 받아 `<article>` 영역의 노드 스크린샷(헤드리스 Chrome)과 본문 텍스트를 Obsidian 볼트에 저장하는 MCP 서버.

- `<article>`이 여러 개면 텍스트가 가장 긴 것, 없으면 `<body>`
- 고정/스티키 헤더는 캡처 중 숨김, lazy-load 이미지는 스크롤로 로딩
- 노트 구조: frontmatter → `![[스크린샷.png]]` → `## 본문`

- 저장 위치: `~/Documents/Obsidian/개인공부/news/<연도>/` (이미지: `attachments/`)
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
