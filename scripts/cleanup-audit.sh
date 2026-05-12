#!/usr/bin/env bash
# cleanup-audit.sh — 죽은 코드 및 정리 대상 탐지

echo "=== 정리 대상 탐지 ==="

echo ""
echo "[1/5] TODO/FIXME/HACK 주석"
grep -rn "TODO\|FIXME\|HACK\|XXX" --include="*.py" --include="*.ts" --include="*.js" . 2>/dev/null || echo "  (발견 없음)"

echo ""
echo "[2/5] 주석 처리된 코드 블록 (연속 3줄 이상)"
grep -rn "^[[:space:]]*#.*=" --include="*.py" . 2>/dev/null | head -20 || echo "  (발견 없음)"

echo ""
echo "[3/5] 빈 파일"
find . -name "*.py" -empty -not -path "./.git/*" -not -path "./.venv/*" 2>/dev/null || echo "  (발견 없음)"

echo ""
echo "[4/5] 미사용 import (ruff 기반)"
if command -v ruff &> /dev/null; then
  ruff check --select F401 . 2>&1 || echo "  (발견 없음)"
else
  echo "  ⏭ ruff 미설치 — 스킵"
fi

echo ""
echo "[5/5] 디버그 잔여물 (print문, console.log)"
grep -rn "print(" --include="*.py" . 2>/dev/null | grep -v "test_\|# debug ok" | head -20 || echo "  (발견 없음)"
grep -rn "console\.log" --include="*.ts" --include="*.js" . 2>/dev/null | head -20 || echo "  (발견 없음)"

echo ""
echo "=== 탐지 완료 ==="
