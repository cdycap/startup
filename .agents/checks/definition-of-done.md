# 완료 기준

작업은 아래를 모두 만족해야 완료로 간주함.

- 요구사항 충족
- 핵심 경로 테스트 통과 (사용자 승인 후 실행)
- 린트/타입체크 통과
- 관련 문서 반영
- 불필요한 파일/코드 증가 없음
- 변경 이유와 영향 요약 가능
- **새 실패 패턴이 발생하지 않음** (또는 발생 시 error-learning 완료)
- **doc-sync 완료** (CLAUDE.md, 로드맵 등 최신 상태)
- **매 Phase 전환 시 정리 프로토콜 실행 완료** (error-learning → garbage-cleanup → doc-sync → memory)
- **코드가 backend/ 또는 frontend/ 하위에만 존재**
- **백엔드 검사와 실행을 루트 `.venv` 가상환경에서 확인**
