from typing import Any


TRUE_VALUES = {"1", "true", "t", "yes", "y", "on", "예", "네", "사용", "있음"}
FALSE_VALUES = {
    "",
    "0",
    "false",
    "f",
    "no",
    "n",
    "off",
    "아니오",
    "아니요",
    "미사용",
    "없음",
}


def as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in TRUE_VALUES:
            return True
        if normalized in FALSE_VALUES:
            return False
        return default
    if isinstance(value, int | float):
        return value != 0
    return default


def as_float(value: Any, default: float | None = None) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def as_positive_int(value: Any, default: int | None = None) -> int | None:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    if parsed < 1:
        return default
    return parsed


def as_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value).strip() or default


def as_text_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, list | tuple | set):
        return [str(item).strip() for item in value if str(item).strip()]
    return [str(value).strip()] if str(value).strip() else []
