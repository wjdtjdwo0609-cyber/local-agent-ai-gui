# DDD Moduleization - 로컬 Agent AI GUI

## 현재 결론

`gui_app`은 이미 앱 내부 업무를 bounded context 기준으로 나눈 상태다. FastAPI 라우터와 호환용 import 파일은 얇은 입구로 남기고, 실제 규칙은 `backend/domains/*` 아래의 도메인별 application/domain 계층으로 모여 있다.

## Bounded Context

### Agent Orchestration

경로: `backend/domains/agent_orchestration`

- 역할: 에이전트 턴 실행, 팀 프리셋 기반 라우팅, `@mention` 파싱, QA 판정, 자동 수정 루프, 코드 블록 저장 이벤트 처리
- 도메인 언어: `Agent`, `AgentConfig`, `mention`, `verdict`, `turn`, `auto_fix`
- 핵심 파일:
  - `domain/parsing.py`: 멘션, 판정, 코드 블록 파싱 규칙
  - `application/agent.py`: LLM 클라이언트와 대화하는 에이전트 실행 단위
  - `application/orchestrator.py`: 팀 워크플로우 실행 use case

### Team Management

경로: `backend/domains/team_management`

- 역할: 번들 팀 프리셋과 사용자 커스텀 팀을 하나의 팀 레지스트리로 조회/저장
- 도메인 언어: `Team`, `AgentSlot`, `start_agent`, `verdict_agent`, `feedback_edge`
- 핵심 파일:
  - `domain/models.py`: 팀/슬롯 스키마와 참조 무결성 규칙
  - `application/registry.py`: 프리셋 로딩, 커스텀 팀 조회/저장

### Session Management

경로: `backend/domains/session_management`

- 역할: 세션 생성, 세션 메타데이터 변경, 메시지/에이전트 히스토리 조회
- 도메인 언어: `session`, `history`, `team_for_session`, `backend`
- 핵심 파일:
  - `application/service.py`: 세션 라이프사이클 use case

### Configuration

경로: `backend/domains/configuration`

- 역할: 템플릿, 프롬프트, 모델 override 관리
- 도메인 언어: `template`, `prompt override`, `model override`, `backend`
- 핵심 파일:
  - `application/service.py`: 설정 조회/변경 use case

### Workspace

경로: `backend/domains/workspace`

- 역할: 생성된 작업공간 탐색, 안전한 파일 접근, 실행 옵션 탐지, 서브프로세스 실행
- 도메인 언어: `workspace`, `safe path`, `run option`, `preview`, `command`
- 핵심 파일:
  - `domain/paths.py`: workspace path policy
  - `application/runner.py`: 실행 후보 탐지와 subprocess 실행 정책
  - `application/service.py`: workspace 탐색/읽기/실행 use case

### Infrastructure

경로: `backend/infrastructure`

- 역할: SQLite 영속성처럼 외부 기술 세부사항을 담당
- 핵심 파일:
  - `persistence/sqlite_storage.py`

## 의존 방향

```text
backend/api.py
  -> backend/app_state.py
    -> domains/*/application
      -> domains/*/domain
      -> infrastructure/persistence

backend/orchestrator.py, backend/workspace_runner.py
  -> domains/* 호환 import facade
```

라우트 계층은 HTTP/WebSocket 요청을 DTO로 받고 각 context의 application service에 위임한다. 기존 import 경로 호환을 위해 `backend/orchestrator.py`, `backend/workspace_runner.py`는 남겨져 있지만, 비즈니스 규칙을 직접 갖지 않고 context로 재노출만 한다.

## 기능 보존 포인트

- `backend/api.py`의 공개 API 경로는 유지했다.
- legacy import 경로인 `backend.orchestrator`, `backend.workspace_runner`는 그대로 유지된다.
- 팀 프리셋, 세션, 프롬프트/모델 설정, workspace 실행 흐름은 각각 자기 context에서 테스트된다.

## 검증

- `python -m pytest -q backend/tests`
  - 결과: `128 passed, 1 warning`
- `python -m py_compile backend/api.py backend/app_state.py backend/orchestrator.py backend/workspace_runner.py backend/domains/agent_orchestration/application/orchestrator.py backend/domains/agent_orchestration/domain/parsing.py backend/domains/configuration/application/service.py backend/domains/session_management/application/service.py backend/domains/team_management/application/registry.py backend/domains/workspace/application/service.py backend/domains/workspace/application/runner.py`
  - 결과: 통과
