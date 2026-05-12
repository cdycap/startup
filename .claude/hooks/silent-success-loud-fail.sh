#!/bin/bash
# silent-success-loud-fail.sh — 조용한 성공, 시끄러운 실패
# PostToolUse: Edit|Write 후 Python 파일이면 ruff check 자동 실행
# 성공 시 출력 없음 (컨텍스트 절약), 실패 시 에러만 출력

INPUT=$(cat)

# jq 미설치 시 안전하게 통과
if ! command -v jq &> /dev/null; then
  exit 0
fi

# PostToolUse stdin에서 file_path 추출 (tool_input 또는 tool_result에서)
FILE_PATH=$(echo "$INPUT" | jq -r '.tool_input.file_path // .tool_result.file_path // empty')

# Python 파일이 아니면 조용히 통과
if [[ "$FILE_PATH" != *.py ]]; then
  exit 0
fi

# 파일 존재 확인
if [[ ! -f "$FILE_PATH" ]]; then
  exit 0
fi

# ruff가 설치되어 있으면 검사 실행
if command -v ruff &> /dev/null; then
  RESULT=$(ruff check "$FILE_PATH" 2>&1)
  EXIT_CODE=$?

  if [[ $EXIT_CODE -ne 0 ]]; then
    # 실패만 크게 노출
    echo "[린트 실패] $FILE_PATH" >&2
    echo "$RESULT" >&2
    echo "→ 위 에러를 수정하세요." >&2
  fi
  # 성공은 조용히 (출력 없음)
fi

exit 0
