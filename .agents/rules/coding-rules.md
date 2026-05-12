# 코딩 규칙

## 기본 원칙
- 기존 스타일과 구조를 우선 따름
- 함수는 단일 책임을 유지함
- 이름은 축약보다 의미 전달을 우선함
- 매직 넘버/문자열은 상수화함

## 환경 규칙
- Python 3.11 사용 필수
- 백엔드 작업은 루트의 가상환경(`.venv`) 안에서만 실행
- 최초 1회 `python -m venv .venv`로 생성
- Windows PowerShell에서는 `.\\.venv\\Scripts\\Activate.ps1`로 활성화
- 패키지 설치는 항상 `python -m pip install ...` (bare `pip` 금지)
- 백엔드 검사/실행 명령은 활성화된 `.venv`의 `python -m ...` 형태를 우선 사용
- 백엔드 코드는 `backend/` 하위에만, 프론트엔드는 `frontend/` 하위에만 생성
- 프로젝트 루트에 소스코드 파일 생성 금지

## 파이프라인 특화 규칙
- 구현 전 반드시 `.agents/checks/failure-patterns.md` 확인
- 에러 메시지에 서비스/모듈 컨텍스트 포함 (예: `[TODO API] Todo not found: {id}`)
- 새 파일 생성 시 목적을 주석 또는 문서에 남김
- 모든 경로는 포워드 슬래시(/) 사용
- **FastAPI 앱 생성 시 CORSMiddleware 필수 포함**
- **각 Phase 완료 시 error-learning → garbage-cleanup → doc-sync 필수 실행**

## 금지
- 사용되지 않는 유틸 추가 금지
- 추상화만 있고 호출되지 않는 계층 추가 금지
- 동일 기능 중복 구현 금지
- failure-patterns.md 직접 수정 금지 (error-learning 스킬만 가능)
- 테스트 에이전트 단독 실행 금지 (사용자 승인 필수)

## 권장
- 작은 단위로 수정함
- 에러 메시지는 원인 파악 가능하게 작성함
- 경계값과 실패 경로를 우선 테스트함

## 파일 수정 원칙
- 가능하면 기존 파일을 수정함
- 새 파일은 정말 필요할 때만 만듦
- 기능별로 파일을 분리하고 한 파일에 몰아넣지 않음
