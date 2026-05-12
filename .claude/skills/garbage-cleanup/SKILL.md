---
name: garbage-cleanup
description: 죽은 코드, 미사용 import, 빈 파일, 중복 구현, 디버그 잔여물을 탐지하고 안전하게 정리. 코드 정리나 클린업 시 사용.
context: fork
agent: cleaner
allowed-tools: Read Glob Grep Edit Bash
argument-hint: "[정리 대상 경로 또는 범위]"
---

# 가비지 정리

정리 대상: $ARGUMENTS

## 프로세스

### 1. 탐지
```bash
bash scripts/cleanup-audit.sh
```
자동으로 5가지 카테고리 탐지:
- TODO/FIXME/HACK 주석
- 주석 처리된 코드 블록
- 빈 파일
- 미사용 import
- 디버그 잔여물 (print, console.log)

### 2. 검증
각 탐지 항목에 대해:
- Grep으로 참조 횟수 확인
- 참조 0건인 항목만 삭제 대상으로 확정
- 참조가 있는 항목은 보류 + 이유 기록

### 3. 정리
- 확정된 항목 삭제
- 삭제 후 `scripts/check.sh` 실행
- 테스트 실패 시 즉시 롤백 (git 레포면 `git checkout`, 아니면 수동 되돌리기)

### 4. 보고
- 삭제한 파일/코드 목록
- 보류한 항목 + 사유
- 새 규칙 후보 (반복 발견 패턴)

## 안전장치
- 프로젝트 외부 파일 삭제 절대 금지
- `.agents/`, `.claude/` 내 파일 삭제 금지
- 참조 1건 이상인 코드 삭제 금지
- 삭제 후 테스트 미실행 시 완료 선언 금지
