import contextvars
import logging
from collections import deque
from datetime import datetime, timezone
from threading import Lock
from typing import Any


_run_log_collector: contextvars.ContextVar[list[dict[str, Any]] | None] = (
    contextvars.ContextVar("run_log_collector", default=None)
)
_system_logs: deque[dict[str, Any]] = deque(maxlen=500)
_system_logs_lock = Lock()
_logging_installed = False


def attach_run_log_collector(
    collector: list[dict[str, Any]],
) -> contextvars.Token[list[dict[str, Any]] | None]:
    return _run_log_collector.set(collector)


def detach_run_log_collector(
    token: contextvars.Token[list[dict[str, Any]] | None],
) -> None:
    _run_log_collector.reset(token)


def push_run_log(
    source: str,
    message: str,
    level: str = "info",
    category: str | None = None,
    payload: dict[str, Any] | None = None,
    duration_ms: int | None = None,
) -> dict[str, Any]:
    entry = _make_log_entry(source, message, level, category, payload, duration_ms)
    collector = _run_log_collector.get()
    if collector is not None:
        collector.append(entry)
    push_system_log(
        source=source,
        message=message,
        level=level,
        category=category or "run",
        payload=payload,
        duration_ms=duration_ms,
    )
    return entry


def push_system_log(
    source: str,
    message: str,
    level: str = "info",
    category: str | None = None,
    payload: dict[str, Any] | None = None,
    duration_ms: int | None = None,
) -> dict[str, Any]:
    entry = _make_log_entry(source, message, level, category, payload, duration_ms)
    with _system_logs_lock:
        _system_logs.appendleft(entry)
    return entry


def get_system_logs(limit: int = 200) -> list[dict[str, Any]]:
    with _system_logs_lock:
        return list(_system_logs)[:limit]


def install_global_logging_handler() -> None:
    global _logging_installed
    if _logging_installed:
        return
    logging.getLogger("uvicorn.error").addHandler(_RuntimeLogHandler())
    _logging_installed = True


def _make_log_entry(
    source: str,
    message: str,
    level: str,
    category: str | None,
    payload: dict[str, Any] | None,
    duration_ms: int | None,
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "message": message,
        "level": level,
    }
    if category:
        entry["category"] = category
    if payload is not None:
        entry["payload"] = payload
    if duration_ms is not None:
        entry["duration_ms"] = duration_ms
    return entry


class _RuntimeLogHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        if record.name.startswith("uvicorn.access"):
            return
        push_system_log(
            source=record.name,
            message=record.getMessage(),
            level=record.levelname.lower(),
            category="python_logging",
        )
