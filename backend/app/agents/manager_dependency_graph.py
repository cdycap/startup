"""도메인 매니저 간 실행 의존성 그래프와 wave 계산 유틸.

총괄 영역 파일이다. 도메인 개발자는 이 파일을 직접 수정하지 않는다.
새 의존성 추가는 총괄이 ``MANAGER_DEPENDENCIES``에 한 줄을 추가하는 형태로만 한다.

설계 원칙:
- 의존성이 비어 있으면(=기본값) 모든 매니저가 같은 wave에 묶여 병렬 실행된다.
  즉, 의존성을 등록하지 않은 시점에서는 기존 동작과 100% 동일하다.
- 의존성이 등록되면 ``compute_manager_waves``가 토폴로지 정렬 wave를 반환한다.
  같은 wave 안은 병렬, wave 간은 순차로 실행한다.
- 사이클이 있으면 import 시점에 ``ManagerDependencyError``를 발생시켜 즉시 차단한다.
"""

from __future__ import annotations

from collections import defaultdict, deque

from app.agents.registry import DOMAIN_MANAGERS


__all__ = [
    "ManagerDependencyError",
    "MANAGER_DEPENDENCIES",
    "compute_manager_waves",
    "expand_with_upstream_dependencies",
    "get_upstream_managers",
]


class ManagerDependencyError(ValueError):
    """매니저 의존성 그래프가 잘못된 형식이거나 사이클일 때 발생."""


# 매니저 ID -> 이 매니저보다 먼저 실행되어야 할 매니저 ID 목록.
# 비어 있으면 모든 매니저가 같은 wave (=현재 병렬 동작 유지).
# 새 의존성 추가는 총괄이 한다.
#
# 예시 (참고용 — 실제 활성화 전 팀원 공지 후 추가):
#   "trade_area_location": ["market_validation"],
#   "finance_tax": ["trade_area_location"],
#   "operations_it": ["legal_compliance"],
#   "document_report": [
#       "market_validation",
#       "trade_area_location",
#       "finance_tax",
#   ],
#   "quality_evidence": [
#       "market_validation",
#       "legal_compliance",
#       "finance_tax",
#   ],
MANAGER_DEPENDENCIES: dict[str, list[str]] = {
    # common_ops는 모든 다른 매니저 결과를 받아 종합 분석/리포트 생성을 한다.
    # 토폴로지 정렬이 자동으로 마지막 wave에 배치한다.
    # 여기 등록된 upstream 중 실제 선택된 매니저만 의존성으로 작동한다
    # (compute_manager_waves가 선택되지 않은 upstream은 무시).
    "common_ops": [
        "market_validation",
        "trade_area_location",
        "legal_compliance",
        "funding_investment",
        "finance_tax",
        "people_labor",
        "marketing_gtm",
        "operations_it",
        "growth_risk",
        "document_report",
        "quality_evidence",
    ],
}


_VALID_MANAGER_IDS = frozenset(manager["id"] for manager in DOMAIN_MANAGERS)


def _validate_dependencies(dependencies: dict[str, list[str]]) -> None:
    for downstream, upstreams in dependencies.items():
        if downstream not in _VALID_MANAGER_IDS:
            raise ManagerDependencyError(
                f"[manager_dependency_graph] 알 수 없는 매니저 ID: {downstream}"
            )
        for upstream in upstreams:
            if upstream not in _VALID_MANAGER_IDS:
                raise ManagerDependencyError(
                    f"[manager_dependency_graph] 알 수 없는 upstream ID: {upstream} "
                    f"(downstream={downstream})"
                )
            if upstream == downstream:
                raise ManagerDependencyError(
                    f"[manager_dependency_graph] 자기 자신 의존: {downstream}"
                )


def _detect_cycle(dependencies: dict[str, list[str]]) -> None:
    visited: dict[str, int] = {}  # 0=미방문, 1=탐색중, 2=완료

    def dfs(node: str, path: list[str]) -> None:
        state = visited.get(node, 0)
        if state == 1:
            cycle_start = path.index(node)
            cycle = " -> ".join([*path[cycle_start:], node])
            raise ManagerDependencyError(
                f"[manager_dependency_graph] 사이클 감지: {cycle}"
            )
        if state == 2:
            return
        visited[node] = 1
        for upstream in dependencies.get(node, []):
            dfs(upstream, [*path, node])
        visited[node] = 2

    for manager_id in dependencies.keys():
        dfs(manager_id, [])


_validate_dependencies(MANAGER_DEPENDENCIES)
_detect_cycle(MANAGER_DEPENDENCIES)


def get_upstream_managers(manager_id: str) -> list[str]:
    """주어진 매니저가 직접 의존하는 upstream 매니저 ID 목록을 반환."""
    return list(MANAGER_DEPENDENCIES.get(manager_id, []))


def expand_with_upstream_dependencies(
    selected_manager_ids: list[str],
    dependencies: dict[str, list[str]] | None = None,
) -> tuple[list[str], dict[str, list[str]]]:
    """선택된 매니저의 upstream을 transitive하게 자동 추가.

    의존성이 빈 경우 입력 그대로 반환되어 기존 동작과 동일하다.
    추가된 upstream에는 어떤 downstream 때문에 추가됐는지 추적해
    UI가 사용자에게 이유를 설명할 수 있게 한다.

    Args:
        selected_manager_ids: 자동 선택 또는 사용자가 명시한 매니저 ID 목록.
        dependencies: 의존성 그래프 (None이면 ``MANAGER_DEPENDENCIES`` 사용).

    Returns:
        (expanded_list, inclusion_reasons)
        - ``expanded_list``: 입력 매니저 + 자동 추가된 upstream을 입력 순서를 유지해 합친 목록.
        - ``inclusion_reasons``: ``upstream_id -> [이 upstream을 끌어들인 downstream id 목록]``.
          입력에 이미 있던 매니저는 키로 등장하지 않는다.
    """
    if dependencies is None:
        dependencies = MANAGER_DEPENDENCIES

    original_set = set(selected_manager_ids)
    expanded_order = list(selected_manager_ids)
    expanded_set = set(selected_manager_ids)
    inclusion_reasons: dict[str, list[str]] = {}

    queue = list(selected_manager_ids)
    while queue:
        downstream = queue.pop(0)
        for upstream in dependencies.get(downstream, []):
            if upstream not in _VALID_MANAGER_IDS:
                continue
            if upstream not in expanded_set:
                expanded_order.append(upstream)
                expanded_set.add(upstream)
                queue.append(upstream)
            if upstream in original_set:
                continue
            reasons = inclusion_reasons.setdefault(upstream, [])
            if downstream not in reasons:
                reasons.append(downstream)

    return expanded_order, inclusion_reasons


def compute_manager_waves(
    selected_manager_ids: list[str],
    dependencies: dict[str, list[str]] | None = None,
) -> list[list[str]]:
    """선택된 매니저들을 wave 단위로 묶어 반환.

    같은 wave 안의 매니저는 병렬 실행 가능, wave 간은 순차 실행.

    의존성이 비어 있거나 선택된 매니저 안에 upstream이 없으면
    모두 wave 0에 묶여 현재 병렬 동작과 동일해진다.

    Args:
        selected_manager_ids: 오케스트레이터가 선택한 매니저 ID 목록.
        dependencies: 의존성 그래프 (None이면 기본 ``MANAGER_DEPENDENCIES`` 사용).

    Returns:
        wave별 매니저 ID 목록. 각 wave 내부 순서는 입력 순서를 유지한다.
    """
    if dependencies is None:
        dependencies = MANAGER_DEPENDENCIES

    selected_set = set(selected_manager_ids)
    if not selected_set:
        return []

    # 선택된 매니저로만 한정한 인접 그래프 (upstream 중 선택 안 된 건 무시).
    in_degree: dict[str, int] = {mid: 0 for mid in selected_manager_ids}
    downstream_of: dict[str, list[str]] = defaultdict(list)
    for downstream in selected_manager_ids:
        for upstream in dependencies.get(downstream, []):
            if upstream in selected_set:
                in_degree[downstream] += 1
                downstream_of[upstream].append(downstream)

    waves: list[list[str]] = []
    remaining_order = list(selected_manager_ids)
    queue: deque[str] = deque(mid for mid in remaining_order if in_degree[mid] == 0)
    placed: set[str] = set()

    while queue:
        current_wave = []
        next_queue: deque[str] = deque()
        for mid in remaining_order:
            if mid in queue and mid not in placed:
                current_wave.append(mid)
                placed.add(mid)
        if not current_wave:
            break
        waves.append(current_wave)
        for mid in current_wave:
            for downstream in downstream_of[mid]:
                in_degree[downstream] -= 1
                if in_degree[downstream] == 0 and downstream not in placed:
                    next_queue.append(downstream)
        queue = next_queue

    if len(placed) != len(selected_set):
        unresolved = sorted(selected_set - placed)
        raise ManagerDependencyError(
            f"[manager_dependency_graph] wave 계산 실패: 해소되지 않은 매니저 {unresolved}"
        )

    return waves
