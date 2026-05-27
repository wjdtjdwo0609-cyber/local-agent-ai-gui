# Troubleshooting

Local Agent AI GUI는 FastAPI 백엔드, 웹 UI, 로컬/원격 모델 provider를 함께 사용합니다. 문제가 생기면 UI, API, model provider, workspace 실행 권한을 분리해서 봅니다.

## 빠른 점검

```bash
python -m pip install -r requirements.txt
npm install
make test
```

`make`가 없는 환경에서는 README의 백엔드/프론트엔드 실행 명령을 각각 실행해 어느 쪽에서 실패하는지 확인합니다.

## 자주 나는 문제

| 증상 | 확인할 것 | 해결 |
| --- | --- | --- |
| UI가 백엔드에 연결되지 않음 | API URL, 백엔드 포트, CORS | 백엔드 health endpoint를 먼저 열어 보고 프론트엔드 설정을 맞춤 |
| 에이전트 작업이 멈춤 | provider timeout, workspace 권한, 로그 | 작은 prompt로 재현하고 backend log에서 마지막 tool call 확인 |
| 로컬 모델이 느리거나 응답 없음 | 모델 로딩 상태, 메모리, GPU/MLX 설정 | 작은 모델로 교체해 확인하고 `requirements-mlx.txt` 설치 여부 확인 |
| 파일 작업이 실패 | workspace 경로, sandbox/권한, 상대경로 | 절대경로로 재현하고 권한 없는 폴더를 workspace로 쓰지 않음 |
| E2E 테스트 실패 | 브라우저 설치, 포트 충돌 | `npx playwright install` 후 기존 dev server를 종료하고 재실행 |

## 로그 확인

- 파일 로그를 켰다면 `app.log`와 `app.error.log`를 함께 확인합니다.
- API 오류는 request id, endpoint, agent preset, provider 이름을 같이 기록합니다.
- provider key나 토큰은 로그와 이슈에 그대로 붙이지 않습니다.

## 이슈를 남길 때

- OS와 Python/Node 버전
- 실행 명령
- 선택한 team preset
- provider 종류와 모델명
- backend 로그의 첫 오류 stack trace
