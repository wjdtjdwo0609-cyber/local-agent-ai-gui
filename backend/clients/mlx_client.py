"""MLX 비동기 클라이언트 — LRU 모델 캐시(2), 취소 플래그로 생성 스레드 조기 종료."""
import asyncio
import threading
from collections import OrderedDict
from collections.abc import AsyncIterator

MAX_CACHED_MODELS = 2


class MLXClient:
    backend_name = "mlx"

    def __init__(self, max_tokens: int = 4096, max_cached_models: int = MAX_CACHED_MODELS):
        self._models: OrderedDict[str, tuple] = OrderedDict()
        self._load_lock = asyncio.Lock()
        self.max_tokens = max_tokens
        self.max_cached_models = max_cached_models
        self._available, self._reason = self._check_available()

    @staticmethod
    def _check_available() -> tuple[bool, str]:
        try:
            import mlx_lm  # noqa: F401
            return True, "mlx-lm OK"
        except ImportError as e:
            return False, (
                "mlx-lm 미설치. 다음 명령으로 설치하세요:\n"
                "  pip install -r requirements-mlx.txt\n"
                f"(세부: {e})"
            )

    async def _get_model(self, model_name: str):
        async with self._load_lock:
            if model_name in self._models:
                self._models.move_to_end(model_name)
                return self._models[model_name]
            from mlx_lm import load

            loop = asyncio.get_running_loop()
            loaded = await loop.run_in_executor(None, load, model_name)
            # mlx_lm.load는 버전에 따라 2- 또는 3-튜플 반환 가능 → 앞 둘만 사용
            model, tokenizer = loaded[0], loaded[1]
            self._models[model_name] = (model, tokenizer)
            # LRU eviction
            while len(self._models) > self.max_cached_models:
                self._models.popitem(last=False)
            return model, tokenizer

    async def chat_stream(
        self,
        model: str,
        system: str,
        messages: list[dict],
        temperature: float = 0.7,
    ) -> AsyncIterator[tuple[str, dict]]:
        if not self._available:
            raise RuntimeError(self._reason)

        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler

        mlx_model, tokenizer = await self._get_model(model)
        chat = [{"role": "system", "content": system}, *messages]
        prompt = tokenizer.apply_chat_template(
            chat, add_generation_prompt=True, tokenize=False
        )
        tokens_in = len(tokenizer.encode(prompt))
        sampler = make_sampler(temp=temperature)

        loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue()
        sentinel = object()
        stop_flag = threading.Event()

        def produce():
            tokens_out = 0
            try:
                for resp in stream_generate(
                    mlx_model,
                    tokenizer,
                    prompt,
                    max_tokens=self.max_tokens,
                    sampler=sampler,
                ):
                    if stop_flag.is_set():
                        break
                    tokens_out += 1
                    loop.call_soon_threadsafe(queue.put_nowait, ("chunk", resp.text))
            except Exception as e:
                loop.call_soon_threadsafe(queue.put_nowait, ("error", e))
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, ("done", tokens_out))
                loop.call_soon_threadsafe(queue.put_nowait, (sentinel, None))

        task = loop.run_in_executor(None, produce)
        tokens_out_final = 0
        try:
            while True:
                kind, payload = await queue.get()
                if kind is sentinel:
                    break
                if kind == "error":
                    raise payload
                if kind == "chunk":
                    yield payload, {}
                elif kind == "done":
                    tokens_out_final = payload
            yield "", {
                "done": True,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out_final,
            }
        finally:
            # 소비자가 break/cancel/error 시에도 생성 스레드가 루프를 빠져나오도록
            stop_flag.set()
            try:
                await task
            except Exception:
                pass

    async def health_check(self) -> tuple[bool, str]:
        if not self._available:
            return False, self._reason
        import platform

        arch = platform.machine()
        if arch != "arm64":
            return False, f"MLX는 Apple Silicon 전용 (현재: {arch})"
        loaded = len(self._models)
        return (
            True,
            f"MLX OK (로드된 모델 {loaded}/{self.max_cached_models})",
        )

    def loaded_models(self) -> list[str]:
        return list(self._models.keys())

    async def close(self) -> None:
        self._models.clear()
