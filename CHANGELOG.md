# Changelog

모든 주요 변경 사항은 이 파일에 기록됩니다.  
포맷: [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/), 버전: [Semantic Versioning](https://semver.org/lang/ko/).

## [Unreleased] — 실행 기능 강화

### Added

- `workspace_runner.py` — 워크스페이스 실행 옵션 감지와 subprocess 실행을 API에서 분리
- `GET /api/workspace/{session_id}/run-options` — HTML 미리보기, Python/Node/Shell 진입점, npm/pip 설치·테스트·빌드 명령 감지
- `GET /preview/{session_id}/{path}` — 생성된 HTML이 상대 CSS/JS 리소스를 그대로 불러오도록 전용 미리보기 경로 제공
- 워크스페이스 헤더의 프로젝트 실행 버튼과 실행 옵션 선택 모달
- 실행 결과 모달에 `cwd`, elapsed time, 출력 제한/타임아웃 표시

### Changed

- 단일 파일 실행도 공용 러너를 사용하도록 통합
- E2E FakeLLM 생성 파일을 `main.py`로 정리해 프로젝트 실행 감지와 직접 연결

### Fixed

- VS Code 열기용 `dryRun` 요청이 Finder를 실제로 여는 문제
- 파일 트리 액션 버튼이 키보드 포커스 상태에서 드러나지 않던 접근성 문제
- HTML 미리보기에서 상대 경로 리소스가 `/api/workspace/...`로 잘못 해석되던 문제

### Tests

- 124 passed
- Playwright E2E: 생성 → 저장 → 프로젝트 실행 결과 검증 포함, 9 passed
- ruff · mypy 녹색

## [0.2.0] — 2026-04-21 — 범용 팀 프리셋

4-에이전트 프레임은 유지한 채 **교체 가능한 "팀 프리셋"** 개념을 도입. 앱 개발 외에도 오류 수정·데이터 분석·콘텐츠 작성·조사·운영 이슈까지 같은 UI로 처리.

### Added

- **6개 번들 팀**:
  - `dev` 앱 개발 (PM · Architect · Developer · QA)
  - `debug` 오류 수정 (Triager · Analyzer · Fixer · Reviewer)
  - `data` 데이터 분석 (DataPM · Analyst · Engineer · Validator)
  - `content` 콘텐츠 작성 (Editor · Copywriter · Designer · Proofer)
  - `research` 조사·리포트 (Planner · Researcher · Writer · Critic)
  - `ops` 운영 이슈 (SRE · Diagnoser · Remediator · Verifier)
- **세션별 팀 선택** — 세션 생성 시 드롭다운에서 선택, 세션 목록에 이모지 배지 표시
- **팀 에디터 모달** — 설정 → "팀 관리" 탭에서 번들 복제 / 슬롯별 이름·역할·이모지·색상·프롬프트·모델 편집 / 특수 훅(시작·코드저장·판정·재시도) 지정 / JSON 내보내기 / 삭제
- **Team 스키마** (`backend/teams/models.py`) — Pydantic 검증(슬롯 id 유니크, 훅이 slot 안 참조, 4개 슬롯 강제)
- **TeamRegistry** (`backend/teams/registry.py`) — 번들 + 사용자 커스텀 통합 조회, 폴백 chain
- **REST API** — `GET/POST/PATCH/DELETE /api/teams`, `POST /api/teams` 에 `{"from": "debug"}` 복제 지원
- **WS 확장** — `hello` 이벤트에 전체 팀 요약 포함, `SessionCreate.team_id`로 세션 팀 지정

### Changed

- **Orchestrator 일반화** — `MENTION_PATTERN` 팀별 동적 빌드, `start_agent` / `code_save_agent` / `verdict_agent` / `autofix_agent` 훅 팀에서 주입, `feedback_edge`로 그래프 곡선 커스터마이즈
- **Storage 마이그레이션** — `sessions.team_id` 컬럼(기본 `dev`, 기존 세션 자동 귀속), 신규 `teams` 테이블(번들·커스텀 공용 저장), `load_agent_histories(agent_ids)` 동적 파라미터화
- **Frontend 동적 렌더** — `graph.js`의 ORDER/DISPLAY/feedback_edge 팀 주입, `app.js`의 AGENT 맵·아바타 색상 팀에서 런타임 구성, `--pm/--architect` CSS 변수 제거

### Fixed

- QA 무한 로딩 — `verdict_agent` 응답이 판정 형식을 못 찍을 때 `work_complete: rejected` 명시 발행
- "What shall we build?" 빈 상태가 채팅 시작 후에도 보이던 CSS 버그
- 그래프 노드 밖으로 튀어나오던 모델명 툴팁 (`<title>` → `data-model` 속성, `textLength` 자동 압축)
- 백엔드 선호(Ollama/MLX) 프로세스 재시작 시 휘발되던 문제 — SQLite `settings` 테이블로 영속화

### Tests

- 75 passed (기존 49 + 팀 스키마 15 + 팀 API 11)
- ruff · mypy 녹색
- Playwright E2E 8 passed

---

## [0.1.0] — 2026-04-20

최초 릴리즈. 로컬 4-에이전트 협업 시스템을 GUI 앱으로 제공.

### Added — 기능

- **GUI 앱** (FastAPI + WebSocket + Vanilla JS + SQLite)
- **Ollama / MLX 런타임 전환** — 단일 앱에서 두 백엔드 선택
- **4-에이전트 자동 협업** — PM → Architect → Developer → QA
- **SVG 팀 관계도** — 턴별 상태(thinking/done/rejected) 애니메이션
- **실시간 스트리밍** — 토큰 단위 청크, 깜박이는 커서
- **마크다운 렌더링** — marked + DOMPurify + highlight.js
- **코드 블록 자동 추출** — Developer 출력 → `workspace/<session>/`에 파일 저장
- **QA 판정 루프** — `APPROVED` / `REJECT` 자동 수정(최대 3회)
- **세션 관리** — 생성/이름변경/삭제, SQLite 저장, 다중 턴 컨텍스트 복원
- **커스텀 프롬프트** — 에이전트별 시스템 프롬프트 오버라이드
- **모델 매핑** — 백엔드·에이전트별 모델 변경
- **커맨드 팔레트** — `⌘K`로 명령·세션 검색
- **키보드 단축키** — `⌘K`, `⌘N`, `⌘B`, `⌘,`, `⌘/`, `⌘↵`, `Esc`
- **라이트/다크 테마** — 시스템 자동 / 수동 토글
- **다국어** — 한국어 / English (ko/en)
- **반응형 레이아웃** — 데스크톱 · 태블릿 · 모바일 드로어
- **접근성** — 모달 포커스 트랩, aria-label, VoiceOver 호환
- **파일 브라우저** — 워크스페이스 트리 + CodeMirror 뷰어
- **채팅 가상화** — `content-visibility: auto` + 오래된 메시지 자동 축소

### Added — 운영

- **`/api/health`** — uptime, DB, 백엔드 상태, WS 수, 로드된 MLX 모델
- **`/api/metrics`** — `runs_total`, `runs_cancelled`, `tokens_*_total`, `ws_connections_active`
- **구조화 JSON 로그** — `request_id` / `ws_id` / `session_id` / `agent` contextvar
- **파일 로그 rotation** — `LOG_TO_FILE=1` 환경 변수로 `app.log` (10MB×5) + `app.error.log`
- **Pydantic 검증** — WS 수신 `discriminator='type'` 유니언, REST DTO
- **에러 분류** — `AppError` 계층 (`ValidationError`, `NotFoundError`, `ConflictError`, `BackendUnavailable`, `ResourceExhausted`)
- **리소스 관리** — MLX LRU(2) + 취소 스레드 조기 종료 플래그
- **동시성 락** — Ollama 스트림 직렬화, `RunManager`로 WS별 run 격리
- **보안** — NULL 바이트·심볼릭 링크·경로 탈출 거부

### Testing

- **pytest 49건** — 파서 3종, Storage, REST, WS, Orchestrator, Multi-turn, Health/Metrics
- **Playwright E2E 9건** — 초기 로드·세션 CRUD·설정·전송·팔레트·테마·i18n·모바일
- **mypy** — 타입 검사 0 에러 (28 소스 파일)
- **ruff** — 린트 0 에러

### Packaging

- **PyInstaller `.app` 빌드** — `./.venv/bin/python build_app.py --sign`
- **DMG 생성 옵션** — `--dmg` 플래그
- **커스텀 아이콘** — `assets/make_icon.sh`로 생성

### Known Limitations

- MLX 최초 모델 로드는 수 분 소요 (Hugging Face 다운로드)
- MLX는 Apple Silicon 전용
- 단일 유저 로컬 전용 (`127.0.0.1` 바인딩)
- 다국어는 ko/en 2개만 제공
