from .base import LLMClient
from .ollama_client import OllamaClient

__all__ = ["LLMClient", "OllamaClient", "get_client"]


def get_client(backend: str, **kwargs) -> LLMClient:
    """백엔드 이름으로 클라이언트 인스턴스 반환. MLX는 지연 import."""
    if backend == "ollama":
        return OllamaClient(**kwargs)
    if backend == "mlx":
        from .mlx_client import MLXClient
        return MLXClient(**kwargs)
    raise ValueError(f"Unknown backend: {backend}")
