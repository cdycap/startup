#!/usr/bin/env bash
set -e

echo "[quick-test] 빠른 단위 테스트 실행"

if command -v pytest &> /dev/null; then
  pytest -q tests/unit --tb=short 2>&1 || { echo "❌ 단위 테스트 실패"; exit 1; }
  echo "✅ 단위 테스트 통과"
else
  echo "⏭ pytest 미설치 — 스킵"
fi
