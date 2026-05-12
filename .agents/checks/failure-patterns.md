# 반복 실패 패턴

> 이 파일은 `/error-learning` 스킬만 수정할 수 있음.
> 직접 수정은 PreToolUse 훅에 의해 차단됨.

## 에스컬레이션 사다리
- 1회차: 이 파일에 기록만
- 2회차: `.agents/rules/coding-rules.md`에 규칙 추가
- 3회차: `scripts/check.sh`에 자동 검사 추가
- 4회차: `settings.json` PreToolUse 훅 제안 (사용자 승인 필요)

## 패턴 기록

## [FP-001] FastAPI 앱 생성 시 CORS 미들웨어 누락
- 최초 발견: 2026-04-12
- 발생 횟수: 1
- Phase: development → code-review에서 발견
- 증상: CLAUDE.md 핵심 원칙 "CORS 설정 누락 금지" 위반
- 근본 원인: FastAPI 앱 작성 시 CORSMiddleware 추가를 잊음
- 예방 규칙: FastAPI 앱 생성 시 반드시 CORSMiddleware를 포함할 것
- 자동 검사: yes
- 검사 명령: `grep -l "FastAPI()" backend/**/*.py | xargs grep -L "CORSMiddleware"`
- 상태: active

## [FP-002] HTTPException 에러 메시지에 서비스 컨텍스트 미포함
- 최초 발견: 2026-04-12
- 발생 횟수: 1
- Phase: development → code-review에서 발견
- 증상: HTTPException detail에 plain text만 사용
- 근본 원인: coding-rules.md의 "에러 메시지에 컨텍스트 포함" 규칙 미반영
- 예방 규칙: HTTPException detail은 `[서비스명] 메시지: {변수}` 형태로 작성
- 자동 검사: yes
- 검사 명령: `grep -n "HTTPException" backend/**/*.py | grep -v "\["`
- 상태: active

## [FP-003] pip과 python 실행 경로 불일치
- 최초 발견: 2026-04-12
- 발생 횟수: 1
- Phase: development (환경 설정)
- 증상: pip install 성공 후 python import 시 ModuleNotFoundError
- 근본 원인: pip이 Python 3.13, python이 3.11을 가리키는 멀티버전 환경
- 예방 규칙: 항상 `python -m pip install` 사용 + 가상환경(.venv) 필수
- 자동 검사: no
- 상태: active (coding-rules.md에 규칙 반영 완료)
