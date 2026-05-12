#!/bin/bash
# protect-files.sh — 보호 파일 쓰기 차단
#
# 보호 정책:
# - AGENTS.md: 훅으로 완전 차단 (어떤 스킬도 직접 수정 불가)
# - .env, .secrets: 훅으로 완전 차단 (비밀 정보 보호)
# - failure-patterns.md: 훅으로 차단하지 않음 (error-learning 스킬이 수정해야 하므로)
#   → 대신 CLAUDE.md + safety-boundary.md + 각 스킬의 규칙으로 "error-learning만 수정" 강제
#
# 참고: Claude Code 훅은 어떤 스킬이 호출했는지 판별할 수 없으므로,
#       failure-patterns.md를 여기서 차단하면 error-learning도 차단됨 (자동교정루프 고장)

INPUT=$(cat)
FILE_PATH=$(echo "$INPUT" | jq -r '.tool_input.file_path // empty')

# jq 미설치 시 안전하게 실패
if [[ -z "$FILE_PATH" ]] && ! command -v jq &> /dev/null; then
  echo "경고: jq 미설치. 보호 파일 검사를 수행할 수 없습니다." >&2
  exit 0
fi

# 완전 차단 대상 (어떤 스킬이든 수정 불가)
HARD_PROTECTED=(
  "AGENTS.md"
  ".env"
  ".secrets"
)

for pattern in "${HARD_PROTECTED[@]}"; do
  # basename 추출하여 정확히 매칭 (오탐 방지)
  BASENAME=$(basename "$FILE_PATH" 2>/dev/null)
  if [[ "$BASENAME" == "$pattern" ]] || [[ "$FILE_PATH" == *"/$pattern"* ]] || [[ "$FILE_PATH" == *"\\$pattern"* ]]; then
    echo "차단: $FILE_PATH 는 보호 파일입니다. ('$pattern' 매칭)" >&2
    echo "AGENTS.md → 직접 수정 금지 (60줄 이하 유지 필수)" >&2
    echo ".env/.secrets → 비밀 정보 보호" >&2
    exit 2
  fi
done

exit 0
