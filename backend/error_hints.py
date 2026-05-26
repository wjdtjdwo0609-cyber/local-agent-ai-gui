"""에러 종류별 복구 힌트. 프런트가 이를 받아 "복구 커맨드 복사" 카드 렌더."""
from __future__ import annotations


def ollama_down_hints() -> list[dict]:
    return [
        {
            "title": "Ollama 서버가 기동되지 않았습니다",
            "description": "새 터미널에서 Ollama를 실행하세요.",
            "command": "ollama serve",
            "category": "shell",
        },
        {
            "title": "Ollama가 설치되지 않았다면",
            "description": "Homebrew로 설치 후 다시 시도하세요.",
            "command": "brew install ollama",
            "category": "shell",
        },
    ]


def ollama_model_missing_hints(model: str) -> list[dict]:
    return [
        {
            "title": f"모델 `{model}`이(가) 로컬에 없습니다",
            "description": "Ollama에서 모델을 내려받으세요. 용량이 클 수 있습니다.",
            "command": f"ollama pull {model}",
            "category": "shell",
        },
        {
            "title": "대안: 가벼운 모델로 임시 교체",
            "description": "설정 → 모델 매핑에서 `gemma4:26b` 같은 작은 모델로 바꿔보세요.",
            "command": "",
            "category": "action",
            "action": "open-settings-models",
        },
    ]


def mlx_missing_hints() -> list[dict]:
    return [
        {
            "title": "mlx-lm이 설치되지 않았습니다",
            "description": "venv에 MLX 의존성을 설치하세요 (Apple Silicon 전용).",
            "command": "./.venv/bin/pip install -r requirements-mlx.txt",
            "category": "shell",
        },
    ]


def mlx_wrong_arch_hints(arch: str) -> list[dict]:
    return [
        {
            "title": f"MLX는 Apple Silicon 전용입니다 (현재: {arch})",
            "description": "Ollama 백엔드로 전환하세요.",
            "command": "",
            "category": "action",
            "action": "switch-to-ollama",
        },
    ]


def disk_low_hints(free_mb: int) -> list[dict]:
    return [
        {
            "title": f"디스크 공간이 부족합니다 (여유 {free_mb}MB)",
            "description": "workspace/ 오래된 세션을 정리하거나 다른 디스크로 이동하세요.",
            "command": "du -sh workspace/*",
            "category": "shell",
        },
    ]


def detect_ollama_error(message: str, model: str = "") -> list[dict]:
    """Ollama 에러 문구에서 힌트 추론."""
    msg = message.lower()
    if "connection" in msg or "connect" in msg or "refused" in msg:
        return ollama_down_hints()
    if "model" in msg and ("not found" in msg or "pull" in msg):
        return ollama_model_missing_hints(model or "MODEL_NAME")
    return ollama_down_hints()  # 보수적으로 서버 기동 가이드
