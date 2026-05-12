#!/bin/bash
# validate-bash.sh — 위험 명령어 차단

INPUT=$(cat)

# jq 미설치 시 안전하게 통과
if ! command -v jq &> /dev/null; then
  echo "경고: jq 미설치. 위험 명령어 검사를 수행할 수 없습니다." >&2
  exit 0
fi

COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // empty')
# 대소문자 정규화
LOWER_CMD=$(echo "$COMMAND" | tr '[:upper:]' '[:lower:]')

# 위험 패턴 목록
DANGEROUS_PATTERNS=(
  "rm -rf"
  "git push --force"
  "git reset --hard"
  "sudo "
  "drop table"
  "truncate table"
  "DROP TABLE"
  "TRUNCATE TABLE"
  "> /dev/null 2>&1 &"
)

for pattern in "${DANGEROUS_PATTERNS[@]}"; do
  LOWER_PATTERN=$(echo "$pattern" | tr '[:upper:]' '[:lower:]')
  if [[ "$LOWER_CMD" == *"$LOWER_PATTERN"* ]]; then
    echo "차단: 위험 명령어 감지 — '$pattern'" >&2
    echo "대안:" >&2
    case "$pattern" in
      "rm -rf") echo "  → 개별 파일 삭제(rm file) 또는 확인 후 삭제(rm -i) 사용" >&2 ;;
      "git push --force") echo "  → git push --force-with-lease 사용 권장" >&2 ;;
      "git reset --hard") echo "  → git stash 또는 git revert 사용 권장" >&2 ;;
      "sudo ") echo "  → 사용자 권한 내에서 실행 가능한 방법 탐색" >&2 ;;
      *) echo "  → 사용자에게 승인 요청 필요" >&2 ;;
    esac
    exit 2
  fi
done

exit 0
