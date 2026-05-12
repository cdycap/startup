#!/bin/bash
# session-init.sh — 세션 시작 시 필수 도구 설치 확인 및 자동 설치
# SessionStart 훅에서 호출됨. 미설치 도구가 있으면 자동 설치 시도.

MISSING=()

# 1. jq (훅 스크립트 필수)
if ! command -v jq &> /dev/null; then
  MISSING+=("jq")
  echo "[session-init] jq 미설치 감지 — 설치 시도 중..." >&2
  if command -v winget &> /dev/null; then
    winget install jqlang.jq --accept-source-agreements --accept-package-agreements 2>/dev/null
  elif command -v choco &> /dev/null; then
    choco install jq -y 2>/dev/null
  elif command -v apt-get &> /dev/null; then
    sudo apt-get install -y jq 2>/dev/null
  elif command -v brew &> /dev/null; then
    brew install jq 2>/dev/null
  else
    echo "[session-init] ❌ jq 자동 설치 실패. 수동 설치 필요: https://jqlang.github.io/jq/download/" >&2
  fi
fi

# 2. ruff (Python 포맷 + 린트)
if ! command -v ruff &> /dev/null; then
  MISSING+=("ruff")
  echo "[session-init] ruff 미설치 감지 — 설치 시도 중..." >&2
  pip install ruff 2>/dev/null || pip3 install ruff 2>/dev/null || echo "[session-init] ❌ ruff 설치 실패" >&2
fi

# 3. mypy (타입 체크)
if ! command -v mypy &> /dev/null; then
  MISSING+=("mypy")
  echo "[session-init] mypy 미설치 감지 — 설치 시도 중..." >&2
  pip install mypy 2>/dev/null || pip3 install mypy 2>/dev/null || echo "[session-init] ❌ mypy 설치 실패" >&2
fi

# 4. pytest (테스트)
if ! command -v pytest &> /dev/null; then
  MISSING+=("pytest")
  echo "[session-init] pytest 미설치 감지 — 설치 시도 중..." >&2
  pip install pytest 2>/dev/null || pip3 install pytest 2>/dev/null || echo "[session-init] ❌ pytest 설치 실패" >&2
fi

# 결과 보고
if [[ ${#MISSING[@]} -eq 0 ]]; then
  echo "[session-init] ✅ 필수 도구 모두 설치됨 (jq, ruff, mypy, pytest)"
else
  echo "[session-init] ⚠️ 미설치 도구 감지: ${MISSING[*]}" >&2
  echo "[session-init] 자동 설치를 시도했습니다. 실패한 항목은 수동 설치 필요:" >&2
  echo "  winget install jqlang.jq && pip install ruff mypy pytest" >&2
fi

# failure-patterns.md 리마인더
echo "[session-init] 리마인더: .agents/checks/failure-patterns.md를 반드시 확인할 것. 게이트 스킵 금지."
