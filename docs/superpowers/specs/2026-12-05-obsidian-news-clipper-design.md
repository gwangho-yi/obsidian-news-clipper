# Obsidian News Clipper — 설계 (short)

## 목적
기사 URL 여러 개를 Claude에게 주면 본문과 이미지를 Obsidian `개인공부` 볼트에 스크랩한다. 단순 보관 용도. 광고 혼입은 허용하고 결과를 본 뒤 대응한다.

## 목표 / 비목표
- 목표: `<article>` 안 텍스트·이미지를 마크다운 노트 + 로컬 이미지로 저장, Claude가 MCP 도구로 바로 호출.
- 비목표(지금은): UpNote 버전(추후 저장부만 교체한 별도 버전), 광고 필터링, 로그인 필요한 유료 기사, JS 렌더링 전용 사이트.

## 접근 방식
| 방식 | 장단점 | 결정 |
|---|---|---|
| A. Python stdio MCP, 볼트에 직접 쓰기 | 이미지 로컬 보존, Obsidian 꺼져도 동작, 빌드 없음 | **채택** |
| B. 추출만 하고 mcp-obsidian으로 저장 | 이미지를 볼트에 못 넣음, 본문을 Claude가 중계 | 탈락 |
| C. Kotlin(Ktor Client + Jsoup) stdio | JVM 기동/메모리, 빌드 필요, 본문추출 라이브러리 부족 | 탈락 |

## 동작
- 도구 `clip_articles(urls: list[str])`
- URL별: fetch → `<article>` (없으면 `<body>`) → 마크다운 변환 → 이미지 다운로드, `![[...]]` 임베드
- 반환: 성공/실패 목록, 저장 경로, 이미지 개수. 한 URL 실패가 나머지를 막지 않는다.

## 저장 구조
```
~/Documents/Obsidian/개인공부/news/<스크랩 연도>/
├── 기사제목.md
└── attachments/기사제목-1.jpg ...
```
- 연도 폴더는 스크랩 날짜 기준 자동, 없으면 생성.
- frontmatter: `source`, `title`, `clipped`, `tags: [news]`
- 파일명 금지문자 제거, 중복 시 ` (2)` 접미사.

## 코드 위치 / 등록
- `~/Projects/obsidian-news-clipper/server.py` 단일 파일, `uv` 인라인 의존성.
- `claude mcp add --scope user` 로 등록.

## 빌더 재량 (내 판단)
- 라이브러리: `mcp`(FastMCP), `httpx`, `beautifulsoup4`, `markdownify`.
- 볼트 경로는 환경변수 `NEWS_CLIPPER_ROOT`로 덮어쓸 수 있게, 기본값은 위 경로.
- 상대 이미지 URL은 페이지 URL 기준으로 절대화, `data-src`/`srcset` 등 lazy-load 속성도 확인.
- 브라우저 User-Agent 사용(일반적인 뉴스 사이트 차단 회피용, 개인 식별정보 미포함).

## 변경 (2026-12-05): 노드 스크린샷 방식
사용자 의도는 DevTools "노드 스크린샷"처럼 `<article>`을 보이는 그대로 이미지 한 장으로 저장하는 것이었다.
- Playwright(설치된 Chrome, `channel="chrome"`)로 렌더링 → 가장 긴 `<article>`(없으면 `<body>`) 요소 스크린샷, device scale 2
- 노트: frontmatter → `![[<제목>.png]]` → `## 본문`(검색용 텍스트, 이미지 제외)
- 개별 이미지 다운로드는 제거
- 고정 헤더: 스크롤 후에야 fixed로 바뀌는 경우(네이버 `#_LNB_WRAP`, `::after`)가 있어 캡처 중 50ms마다 fixed/sticky 요소와 가상요소를 숨김

## 추가 (2026-12-05): UpNote 버전
- 기사마다 기사 제목으로 새 노트, 접기 섹션 없음, 노트북 `뉴스/<연도>`.
- 스파이크 결과: data URI 이미지 OK(3.7MB 확인), file:// 무시, `notebook=이름`은 최상위만 매칭(없으면 최상위 생성), `notebook=뉴스/2026` 경로로 하위 노트북 지정 OK, `notebookId`는 무시됨.
- DB 직접 쓰기는 동기화 손상 위험으로 배제.
