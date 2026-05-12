#!/usr/bin/env bash
set -e

if [[ -x ".venv/bin/python" ]]; then
  PYTHON=".venv/bin/python"
elif command -v python3.11 &> /dev/null; then
  PYTHON="python3.11"
elif command -v python3 &> /dev/null; then
  PYTHON="python3"
elif [[ -x ".venv/Scripts/python.exe" ]]; then
  PYTHON=".venv/Scripts/python.exe"
else
  PYTHON="python"
fi

# 테스트 디렉터리 자동 탐색 (backend/tests → backend/ → tests/ 순)
find_test_dir() {
  if [[ -d backend/tests ]]; then
    echo "backend/tests"
  elif [[ -d backend ]]; then
    echo "backend"
  elif [[ -d tests ]]; then
    echo "tests"
  else
    echo ""
  fi
}

find_type_targets() {
  TARGETS=()
  if [[ -d backend/app ]]; then
    TARGETS+=("backend/app")
  fi
  if [[ -d backend/tests ]]; then
    TARGETS+=("backend/tests")
  fi
  if [[ ${#TARGETS[@]} -eq 0 && -d backend ]]; then
    TARGETS+=("backend")
  fi
  if [[ ${#TARGETS[@]} -eq 0 && -d tests ]]; then
    TARGETS+=("tests")
  fi
  printf "%s\n" "${TARGETS[@]}"
}

echo "[1/4] format check"
if "$PYTHON" -m ruff --version &> /dev/null; then
  "$PYTHON" -m ruff format --check backend 2>&1 || { echo "format 검사 실패"; exit 1; }
else
  echo "ruff 미설치 — 스킵"
fi

echo "[2/4] lint"
if "$PYTHON" -m ruff --version &> /dev/null; then
  "$PYTHON" -m ruff check backend 2>&1 || { echo "린트 실패"; exit 1; }
else
  echo "ruff 미설치 — 스킵"
fi

echo "[3/4] type check"
if "$PYTHON" -m mypy --version &> /dev/null; then
  mapfile -t TYPE_TARGETS < <(find_type_targets)
  if [[ ${#TYPE_TARGETS[@]} -gt 0 ]]; then
    "$PYTHON" -m mypy "${TYPE_TARGETS[@]}" --ignore-missing-imports 2>&1 || { echo "타입 체크 실패"; exit 1; }
  else
    echo "타입 체크 대상 디렉터리 없음 — 스킵"
  fi
else
  echo "mypy 미설치 — 스킵"
fi

echo "[4/4] quick test"
if "$PYTHON" -m pytest --version &> /dev/null; then
  TEST_DIR=$(find_test_dir)
  if [[ -n "$TEST_DIR" ]]; then
    "$PYTHON" -m pytest -q "$TEST_DIR" 2>&1 || { echo "테스트 실패"; exit 1; }
  else
    echo "테스트 디렉터리 없음 — 스킵"
  fi
else
  echo "pytest 미설치 — 스킵"
fi

echo "모든 검사 통과"
