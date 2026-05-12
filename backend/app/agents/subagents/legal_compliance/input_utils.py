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


def as_positive_int(value: Any, default: int = 1) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    if parsed < 1:
        return default
    return parsed
