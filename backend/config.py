"""경로 및 기본 설정."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
WORKSPACE_DIR = BASE_DIR / "workspace"
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "sessions.db"

HOST = "127.0.0.1"
PORT = 8765

MAX_TURNS = 15
MAX_AUTO_FIX = 3

DEFAULT_BACKEND = "ollama"

# 에이전트별 기본 모델 — DB의 model_mapping으로 오버라이드 가능
DEFAULT_MODELS = {
    "ollama": {
        "pm": "gemma4:26b",
        "architect": "gemma4:31b",
        "developer": "deepseek-r1:70b",
        "qa": "gemma4:26b",
    },
    "mlx": {
        "pm": "mlx-community/gemma-4-26b-a4b-it-4bit",
        "architect": "mlx-community/gemma-4-31b-it-4bit",
        "developer": "mlx-community/DeepSeek-R1-Distill-Llama-70B-4bit",
        "qa": "mlx-community/gemma-4-26b-a4b-it-4bit",
    },
}

AGENT_ORDER = ["pm", "architect", "developer", "qa"]
AGENT_DISPLAY = {
    "pm": "PM",
    "architect": "Architect",
    "developer": "Developer",
    "qa": "QA",
}
AGENT_ROLES = {
    "pm": "Project Manager",
    "architect": "System Architect",
    "developer": "Full-Stack Developer",
    "qa": "Quality Assurance",
}


def ensure_dirs() -> None:
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
