"""프로젝트 단위 사용자 컨텍스트 영구 저장.

사용자가 한 번 답한 정보(공동창업자 수, 점포 보증금, 멤버십 운영 여부 등)를
`storage/projects/<project_id>/inputs.json`에 누적 저장한다. 다음 세션 진입 시
자동 로드해 같은 질문을 반복하지 않도록 한다.

원칙(2026-05-09):
- 자동 보강 금지: 사용자가 명시 안 한 정보를 시스템이 추측·기본값으로 채우지 않는다.
  본 저장소는 "사용자가 직접 답하거나 LLM이 사용자 메시지에서 추출한 정보"만 보존한다.
- 사용자 명시 입력 우선: 새 분석에서 사용자가 다른 값을 주면 override(덮어씀).
- 시스템 깃발 제외: use_llm_input_analysis, llm_provider 같은 콘솔 옵션은 저장 X.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings


PROJECT_STORE_DIRNAME = "projects"

# request.context 또는 분석 결과에 섞일 수 있는 콘솔/시스템 옵션·분석 메타.
# 사용자가 명시하거나 LLM이 메시지에서 추출한 사용자 데이터만 저장하기 위해 제외.
_SYSTEM_FLAGS: frozenset[str] = frozenset(
    {
        # 콘솔·시스템 깃발
        "source",
        "use_llm",
        "use_llm_input_analysis",
        "use_llm_manager_selection",
        "use_llm_subagent_selection",
        "llm_provider",
        "auto_enrich_trade_area_data",
        "trade_area_data_provider",
        "trade_area_data_is_real",
        "auto_select_subagents",
        "execute",
        "manager_id_overrides",
        "data_provider_status",
        # input_analyzer 분석 메타 — 사용자 데이터가 아님
        "confidence",
        "missing_fields",
        "notes",
    }
)


def load_project_context(project_id: str | None) -> dict[str, Any]:
    """저장된 inputs.json을 읽어 dict 반환. 없거나 깨졌으면 빈 dict."""
    if not project_id:
        return {}
    path = _inputs_path(project_id)
    if path is None or not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    if not isinstance(raw, dict):
        return {}
    # 메타 키(_로 시작)는 제외하고 사용자 데이터만 반환
    return {key: value for key, value in raw.items() if not str(key).startswith("_")}


def save_project_context(
    project_id: str | None,
    persisted_inputs: dict[str, Any],
) -> Path | None:
    """현재 세션에서 합쳐진 사용자 입력을 저장한다.

    저장 형식: 사용자 데이터 + 메타 필드(`_last_updated`, `_session_count`).
    빈 dict이거나 project_id가 없으면 저장하지 않는다.
    """
    if not project_id or not persisted_inputs:
        return None
    path = _inputs_path(project_id)
    if path is None:
        return None
    # 기존 메타 보존(세션 카운트 증가)
    previous_meta = _read_meta(path)
    payload: dict[str, Any] = {
        **{
            key: value
            for key, value in persisted_inputs.items()
            if not str(key).startswith("_") and key not in _SYSTEM_FLAGS
        },
        "_last_updated": datetime.now(timezone.utc).isoformat(),
        "_session_count": int(previous_meta.get("_session_count", 0)) + 1,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return path
    except OSError:
        return None


def merge_known_with_request(
    saved: dict[str, Any],
    request_context: dict[str, Any],
) -> dict[str, Any]:
    """저장된 컨텍스트(seed)와 현재 세션 request.context를 합친다.

    캐스케이드:
    1. saved의 사용자 데이터를 시작점으로 (system 깃발 제외)
    2. request_context의 값으로 override (사용자가 새로 명시했으면 우선)
    3. system 깃발은 그대로 통과(LLM 옵션 등)

    None/빈값은 override 안 함(저장된 값 보존).
    """
    merged: dict[str, Any] = {}
    # 1. saved 시작점 — 메타·시스템 깃발 제외
    for key, value in saved.items():
        if str(key).startswith("_") or key in _SYSTEM_FLAGS:
            continue
        merged[key] = value
    # 2. request_context로 override
    for key, value in (request_context or {}).items():
        # 시스템 깃발은 그대로 통과 (LLM 토글 등)
        if key in _SYSTEM_FLAGS:
            merged[key] = value
            continue
        # 사용자 데이터 — None/빈값이면 저장된 값 보존
        if value is None or value == "" or value == []:
            continue
        merged[key] = value
    return merged


def build_persisted_inputs(
    analysis_dict: dict[str, Any],
    request_context: dict[str, Any],
    follow_up_answers: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """분석 후 저장할 사용자 입력 합본을 만든다.

    우선순위(낮음 → 높음):
    1. analysis_dict (LLM/규칙 추출 결과 — 낮은 신뢰도 가능)
    2. request_context의 사용자 명시 입력
    3. follow_up_answers (사용자가 칩/자연어로 직접 답한 것)

    None/빈값은 무시. 시스템 깃발과 메타는 제외.
    """
    base: dict[str, Any] = {}
    # 1. analysis 결과 — 메시지 추출 기반
    for key, value in (analysis_dict or {}).items():
        if str(key).startswith("_") or key in _SYSTEM_FLAGS:
            continue
        if value is None or value == "" or value == []:
            continue
        base[key] = value
    # 2. request_context의 사용자 명시 (시스템 깃발 제외)
    for key, value in (request_context or {}).items():
        if str(key).startswith("_") or key in _SYSTEM_FLAGS:
            continue
        if value is None or value == "" or value == []:
            continue
        base[key] = value
    # 3. follow_up_answers — 가장 명확한 사용자 의사
    for key, value in (follow_up_answers or {}).items():
        if str(key).startswith("_") or key in _SYSTEM_FLAGS:
            continue
        if value is None or value == "" or value == []:
            continue
        base[key] = value
    return base


def _inputs_path(project_id: str) -> Path | None:
    safe = _safe_id(project_id)
    if not safe:
        return None
    base_dir = _resolve_base_dir()
    return base_dir / safe / "inputs.json"


def _resolve_base_dir() -> Path:
    """report_storage_path와 같은 부모(`./storage`) 아래 `projects/`."""
    report_path = Path(getattr(settings, "report_storage_path", "./storage/reports"))
    return report_path.parent / PROJECT_STORE_DIRNAME


def _safe_id(project_id: str) -> str:
    """파일시스템 안전한 ID로 변환(영문/숫자/_/-만 허용, 64자 제한)."""
    safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", project_id)
    return safe[:64]


def _read_meta(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {key: value for key, value in raw.items() if str(key).startswith("_")}
