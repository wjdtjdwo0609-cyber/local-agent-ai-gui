"""로컬 Agent AI GUI 런처 — uvicorn 기동 + 브라우저 자동 오픈 + 포트 충돌 자동 폴백."""
import argparse
import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from backend.config import HOST, PORT  # noqa: E402


def _is_port_free(host: str, port: int) -> bool:
    """포트 bind 시도해 사용 가능한지 확인."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind((host, port))
    except OSError:
        return False
    finally:
        s.close()
    return True


def _find_free_port(host: str, start: int, max_offset: int = 20) -> int:
    """start 포트가 막혀있으면 +1씩 올려가며 빈 포트 탐색."""
    for offset in range(max_offset):
        candidate = start + offset
        if _is_port_free(host, candidate):
            return candidate
    raise RuntimeError(
        f"{start} ~ {start + max_offset - 1} 범위에서 사용 가능한 포트를 못 찾음"
    )


def _open_browser_when_ready(host: str, port: int) -> None:
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                break
        except OSError:
            time.sleep(0.2)
    webbrowser.open(f"http://{host}:{port}/")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-open", action="store_true", help="브라우저 자동 오픈 안함")
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--host", type=str, default=None)
    parser.add_argument(
        "--strict-port",
        action="store_true",
        help="지정 포트가 막혀있으면 종료 (기본: 자동 폴백)",
    )
    args = parser.parse_args()

    host = args.host or os.environ.get("LOCALAGENT_HOST", HOST)
    desired_port = args.port or int(os.environ.get("LOCALAGENT_PORT", PORT))

    # 포트 자동 폴백 (E2E 모드는 정확한 포트가 필요하므로 strict)
    e2e_mode = os.environ.get("LOCALAGENT_E2E") == "1"
    strict = args.strict_port or e2e_mode

    if _is_port_free(host, desired_port):
        port = desired_port
    elif strict:
        print(
            f"\n❌ 포트 {desired_port} 가 이미 사용 중입니다.\n"
            f"   다른 프로세스가 이 포트를 점유하고 있으니 확인 후 종료해 주세요:\n"
            f"      lsof -i :{desired_port}\n"
            f"   또는 다른 포트로 실행:\n"
            f"      ./.venv/bin/python launcher.py --port 8766\n",
            file=sys.stderr,
        )
        sys.exit(2)
    else:
        try:
            port = _find_free_port(host, desired_port + 1)
            print(
                f"⚠️  포트 {desired_port} 가 사용 중이라 {port} 로 자동 변경합니다."
            )
        except RuntimeError as e:
            print(f"\n❌ {e}", file=sys.stderr)
            sys.exit(2)

    print("=" * 60)
    print("  로컬 Agent AI (GUI)")
    print(f"  주소: http://{host}:{port}/")
    print("  종료: Ctrl+C")
    if e2e_mode:
        print("  ⚙ E2E 모드: FakeLLMClient")
    print("=" * 60)

    if not args.no_open:
        threading.Thread(
            target=_open_browser_when_ready, args=(host, port), daemon=True
        ).start()

    uvicorn.run(
        "backend.api:app",
        host=host,
        port=port,
        log_level="info",
        reload=False,
    )


if __name__ == "__main__":
    main()
