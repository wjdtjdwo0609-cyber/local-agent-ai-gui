"""가벼운 in-memory 카운터/게이지 — 외부 의존성 없음, /api/metrics에서 JSON 직렬화."""
from __future__ import annotations

import threading
import time
from collections import defaultdict


class Metrics:
    """스레드 안전 카운터 + 게이지. Prometheus 텍스트 포맷이 아닌 단순 JSON."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._gauges: dict[str, float] = defaultdict(float)
        self._labels: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self.started_at = time.time()

    def incr(self, name: str, value: int = 1, label: str | None = None) -> None:
        with self._lock:
            self._counters[name] += value
            if label is not None:
                self._labels[name][label] += value

    def add(self, name: str, value: float) -> None:
        with self._lock:
            self._counters[name] += int(value)

    def set_gauge(self, name: str, value: float) -> None:
        with self._lock:
            self._gauges[name] = value

    def inc_gauge(self, name: str, delta: float = 1.0) -> None:
        with self._lock:
            self._gauges[name] += delta

    def dec_gauge(self, name: str, delta: float = 1.0) -> None:
        with self._lock:
            self._gauges[name] -= delta

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "uptime_seconds": int(time.time() - self.started_at),
                "counters": dict(self._counters),
                "gauges": dict(self._gauges),
                "labels": {k: dict(v) for k, v in self._labels.items()},
            }
