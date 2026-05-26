# 로컬 Agent AI — GUI 앱

[![tests](https://img.shields.io/badge/tests-128%20passed-brightgreen)]()
[![e2e](https://img.shields.io/badge/e2e-9%20passed-brightgreen)]()
[![mypy](https://img.shields.io/badge/mypy-0%20errors-blue)]()
[![ruff](https://img.shields.io/badge/ruff-clean-blue)]()
[![license](https://img.shields.io/badge/license-MIT-lightgrey)](LICENSE)
[![python](https://img.shields.io/badge/python-3.11%2B-blue)]()

원본 AI Army와 유사한 웹 기반 GUI. FastAPI + WebSocket + Vanilla JS + SQLite.  
**Ollama / MLX 두 백엔드를 런타임 전환**하며 PM · Architect · Developer · QA 4-에이전트가 협업해 코드를 자동 생성합니다.

## 스크린샷

```
┌─────────────────────────────────────────────────────────────┐
│ 🪖 로컬 Agent AI  [세션]  [🦙 Ollama ▼]  [⚙]               │
├──────────┬───────────────────────────────────┬──────────────┤
│ 📁 세션   │  🧭PM → 🏗️Arch → 💻Dev → 🔍QA     │ 📁 workspace │
│          │                                    │  └ todo.py   │
│ • my-app │  [마크다운 + 하이라이트 스트리밍]   │              │
│ • 실험   │                                    │ 📊 통계      │
│          │  [💬 요청 입력…]            [전송]  │ 턴: 4/15    │
└──────────┴───────────────────────────────────┴──────────────┘
```

## 주요 기능

- 🎭 **6개 팀 프리셋** — `dev`·`debug`·`data`·`content`·`research`·`ops` 중 세션마다 선택. 사용자 커스텀 팀도 에디터로 만들 수 있음
- 🧭 **4-에이전트 자동 협업** — @멘션 기반 라우팅, 판정 루프 (팀마다 시작/저장/판정/재시도 에이전트 지정)
- 🔀 **Ollama ↔ MLX 런타임 전환** — 설정 모달 또는 `⌘K` 팔레트
- 📡 **실시간 스트리밍** — 토큰 단위 렌더, 깜박이는 커서, 취소 버튼(`Esc`)
- 📝 **마크다운 + 코드 하이라이팅** — marked + DOMPurify + highlight.js
- ▶ **생성물 실행 강화** — 워크스페이스에서 Python/Node/Shell/TS 단일 파일 실행, 프로젝트 실행 옵션 자동 감지, HTML/CSS/JS 상대 경로 미리보기
- 💾 **다중 턴 세션 복원** — SQLite 영속, 재오픈 시 에이전트 히스토리 자동 주입
- ⚙️ **커스텀 프롬프트** — 에이전트별 시스템 프롬프트 덮어쓰기
- 🎨 **라이트/다크 테마 + ko/en** — OS 자동 감지 + 수동 토글
- ⌨️ **키보드 단축키** — `⌘K/N/B/,`·`Esc`·`⌘↵`
- 📱 **반응형** — 데스크톱·태블릿·모바일 drawer
- ♿ **접근성** — 모달 포커스 트랩, aria-label, VoiceOver 호환
- 📊 **관찰성** — `/api/health`, `/api/metrics`, 구조화 JSON 로그

## 빠른 시작

### 사전 준비 — Ollama 사용 시
```bash
brew install ollama
ollama serve &
ollama pull gemma4:26b
ollama pull gemma4:31b
ollama pull deepseek-r1:70b
```

### MLX 백엔드 사용 시 (Apple Silicon)
```bash
cd "/Users/tjdwo0609/Documents/로컬 agent ai/gui_app"
./.venv/bin/pip install -r requirements-mlx.txt
```
모델은 처음 사용 시 Hugging Face에서 자동 다운로드됩니다.

### 실행
```bash
# 1. 더블클릭
./실행.command

# 2. 터미널
make run            # = ./.venv/bin/python launcher.py

# 3. 빌드된 .app
make build          # dist/LocalAgentAI.app 생성
open dist/LocalAgentAI.app
```

브라우저가 자동으로 `http://127.0.0.1:8765`로 열립니다.

## 개발

```bash
make install        # 런타임 의존성
make dev            # 개발 의존성(pytest, mypy, ruff)
make check          # lint + typecheck + test
make e2e            # Playwright E2E
```

## 프로젝트 구조

```
gui_app/
├── backend/
│   ├── api.py              # FastAPI + WebSocket interface adapter
│   ├── app_state.py        # 싱글톤 상태
│   ├── domains/            # DDD bounded contexts
│   │   ├── agent_orchestration/
│   │   │   ├── domain/      # @멘션/판정/코드블록 파싱 규칙
│   │   │   └── application/ # Agent, Orchestrator
│   │   ├── session_management/
│   │   ├── team_management/
│   │   ├── configuration/
│   │   └── workspace/
│   ├── infrastructure/
│   │   └── persistence/     # SQLite Storage adapter
│   ├── orchestrator.py     # 하위 호환 shim
│   ├── run_manager.py      # WS별 실행 라이프사이클
│   ├── workspace_runner.py # 하위 호환 shim
│   ├── client_pool.py      # LLM 클라이언트 캐시
│   ├── storage.py          # 하위 호환 shim
│   ├── models.py           # Pydantic discriminator union
│   ├── errors.py           # AppError 계층
│   ├── metrics.py          # in-memory 카운터
│   ├── logging_setup.py    # JSON 로그 + rotation
│   ├── clients/
│   │   ├── ollama_client.py   # HTTP 스트림 + 락
│   │   └── mlx_client.py      # mlx-lm + LRU + stop flag
│   ├── agents/
│   │   ├── base.py, prompts.py
│   └── tests/              # pytest 124건
├── frontend/
│   ├── index.html
│   └── src/
│       ├── app.js, graph.js, sessions.js, settings.js
│       ├── files.js, stats.js, commands.js
│       ├── markdown.js, toast.js, theme.js, i18n.js, a11y.js
│       └── style.css
├── e2e/                    # Playwright 9건
├── assets/
│   ├── icon.icns
│   └── make_icon.sh
├── workspace/              # 세션별 생성 코드 (런타임)
├── data/                   # SQLite + 로그 (런타임)
├── launcher.py             # uvicorn 기동
├── build_app.py            # PyInstaller .app 빌드
├── Makefile                # make help 참고
├── requirements.txt
├── requirements-dev.txt
├── requirements-mlx.txt
├── playwright.config.ts
├── pyproject.toml          # mypy + ruff + pytest 설정
└── 실행.command
```

## 키보드 단축키

| 키 | 동작 |
|----|-----|
| `⌘ K` | 커맨드 팔레트 |
| `⌘ N` | 새 세션 |
| `⌘ B` | 사이드바 토글 |
| `⌘ ,` | 설정 |
| `⌘ /` | 입력창 포커스 |
| `⌘ ↵` | 전송 |
| `Esc` | 모달 닫기 / 실행 취소 |

## 팀 프리셋

4-에이전트 프레임은 유지한 채 역할 묶음을 교체해서 다양한 시나리오를 처리합니다.

| 팀 | 이름 | 슬롯 | 용도 |
|---|-----|------|-----|
| `dev` | 앱 개발 | 🧭 PM · 🏗️ Architect · 💻 Developer · 🔍 QA | 기능/기능 구현 |
| `debug` | 오류 수정 | 🩺 Triager · 🔬 Analyzer · 🔧 Fixer · 👁 Reviewer | 버그·크래시 복구 |
| `data` | 데이터 분석 | 📊 DataPM · 🧪 Analyst · 🗄 Engineer · ✅ Validator | SQL·스크립트 분석 |
| `content` | 콘텐츠 작성 | ✍️ Editor · 💬 Copywriter · 🎨 Designer · 🔎 Proofer | 블로그·공지·원고 |
| `research` | 조사·리포트 | 🗺 Planner · 🔭 Researcher · 📝 Writer · 🎯 Critic | 리서치·보고서 |
| `ops` | 운영 이슈 | 🚨 SRE · 🩻 Diagnoser · 🛠 Remediator · ☑️ Verifier | 장애 대응·런북 |

- **세션마다** 다른 팀 선택 (세션 생성 드롭다운)
- **팀 에디터** — 설정 → 팀 관리에서 번들 복제 → 이름·역할·프롬프트·모델·색상 커스터마이즈 → JSON 내보내기
- 팀 프리셋 JSON: [`backend/teams/presets/`](backend/teams/presets/)

## 기본 모델 매핑

각 팀 슬롯은 **팀 JSON에서** 기본 모델을 지정합니다. 세션 내에서 "모델 매핑"으로 오버라이드 가능.

`dev` 팀의 예:

| 슬롯 | Ollama | MLX |
|-----|--------|-----|
| PM | `gemma4:26b` | `mlx-community/gemma-4-26b-a4b-it-4bit` |
| Architect | `gemma4:31b` | `mlx-community/gemma-4-31b-it-4bit` |
| Developer | `deepseek-r1:70b` | `mlx-community/DeepSeek-R1-Distill-Llama-70B-4bit` |
| QA | `gemma4:26b` | `mlx-community/gemma-4-26b-a4b-it-4bit` |

설정 모달 → 모델 매핑에서 에이전트별 변경 가능. SQLite에 저장되어 재시작 후 유지.

## 환경 변수

| 변수 | 기본값 | 설명 |
|------|-------|------|
| `LOCALAGENT_PORT` | 8765 | HTTP/WS 포트 |
| `LOCALAGENT_HOST` | 127.0.0.1 | 바인드 주소 |
| `LOCALAGENT_E2E` | (미설정) | `1`일 때 FakeLLM 모드 |
| `LOCALAGENT_DB` | `sessions.db` | SQLite 파일명 |
| `LOG_TO_FILE` | (미설정) | `1`일 때 `data/logs/app.log` 기록 |
| `LOG_LEVEL` | INFO | DEBUG/INFO/WARNING |

## API

| 메서드 | 경로 | 설명 |
|-------|-----|-----|
| GET | `/` | 프론트엔드 |
| WS | `/ws` | 스트리밍 이벤트 채널 |
| GET | `/api/sessions` | 세션 목록 |
| POST/PATCH/DELETE | `/api/sessions[/{id}]` | 세션 CRUD |
| GET | `/api/sessions/{id}/messages` | 히스토리 |
| GET | `/api/sessions/{id}/stats` | 턴/토큰 통계 |
| GET | `/api/workspace/{id}[/file]` | 파일 트리 / 내용 |
| GET | `/preview/{id}/{path}` | HTML/CSS/JS 상대 경로 보존 미리보기 |
| GET | `/api/workspace/{id}/run-options` | 실행 가능한 프로젝트 진입점 감지 |
| POST | `/api/workspace/{id}/run` | 파일·프로젝트 명령 실행 |
| GET/POST | `/api/prompts[/{agent}]` | 커스텀 프롬프트 |
| GET/POST | `/api/models` | 모델 매핑 |
| GET | `/api/backends/status` | 백엔드 헬스 |
| GET | `/api/health` | 종합 상태 |
| GET | `/api/metrics` | 카운터/게이지 |
| GET | `/api/config` | 설정 요약 |

## 품질 지표

- **pytest 124 passed** — 파서·Storage·REST·WS·Orchestrator·Multi-turn·Health·Team·Runner 전 경로
- **Playwright 9 passed** — 데스크톱 + 모바일 E2E 시나리오
- **mypy 0 errors** — 37 소스 파일 타입 체크
- **ruff clean** — E/F/I/UP/B/W 규칙 통과
- **코드 총량** — 약 4,700 LOC (backend 1,700 + frontend 3,000)

## 라이선스

MIT — [LICENSE](LICENSE) 참고.
