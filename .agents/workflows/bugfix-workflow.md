# 버그 수정 워크플로우

## 순서
1. 재현 조건 정리
2. `.agents/checks/failure-patterns.md`에서 유사 패턴 검색
3. 실제 원인과 증상 구분
4. 최소 수정으로 원인 제거
5. 회귀 테스트 추가
6. `scripts/check.sh` 실행
7. `/error-learning`으로 실패 패턴 엔트리 생성
8. 관련 문서/주석 보강

## 금지
- 원인 확인 없이 증상만 덮는 수정
- 재현 불가능한 상태에서 광범위 리팩터링
- failure-patterns.md에 기록하지 않고 넘어가기
