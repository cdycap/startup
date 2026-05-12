# 환경변수 가이드

## 목적
창업지원 AI 앱의 로컬 개발, 개발 서버, 운영 서버에서 사용하는 환경변수 기준을 정의한다. 실제 비밀값은 이 문서나 `.env.example`에 쓰지 않는다.

## 파일 규칙
| 파일 | 역할 | 커밋 여부 |
|---|---|---|
| `.env.example` | 팀 공유용 샘플 | 커밋 |
| `.env` | 개인 로컬 기본값 | 커밋 금지 |
| `.env.local` | 개인 로컬 오버라이드 | 커밋 금지 |
| `.env.development` | 개발 서버 값 | 커밋 금지 |
| `.env.production` | 운영 서버 값 | 커밋 금지 |

## 로컬 가상환경
백엔드 환경변수와 패키지는 프로젝트 루트의 `.venv` 가상환경에서 다룬다.

Linux bash 기준:
```bash
cd /data/startup/project/startup
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
```

가상환경 확인:
```bash
python -c "import sys; print(sys.prefix)"
```

출력 경로가 프로젝트의 `.venv`를 가리켜야 한다. 패키지 설치는 항상 활성화된 가상환경에서 `python -m pip install ...` 형태로 실행한다.

## 기본 앱 설정
| 변수 | 필수 | 설명 | 예시 |
|---|---|---|---|
| `APP_NAME` | 예 | 앱 이름 | `StartupAgent` |
| `APP_ENV` | 예 | 실행 환경 | `development` |
| `APP_DEBUG` | 예 | 디버그 모드 | `true` |
| `APP_HOST` | 예 | 백엔드 바인딩 호스트 | `0.0.0.0` |
| `APP_PORT` | 예 | 백엔드 포트 | `8009` |

## 프론트엔드
| 변수 | 필수 | 설명 | 예시 |
|---|---|---|---|
| `FRONTEND_URL` | 예 | 프론트엔드 URL | `http://localhost:8010` |
| `FRONTEND_URLS` | 선택 | CORS 허용 프론트엔드 URL 목록 | `http://localhost:8010,http://start.main2.softline.co.kr:8010` |
| `VITE_API_BASE_URL` | 예 | 프론트엔드에서 호출할 API base URL | `http://localhost:8009/api` |

## 데이터 저장소
| 변수 | 필수 | 설명 | 예시 |
|---|---|---|---|
| `DATABASE_URL` | 예 | PostgreSQL 연결 문자열 | `postgresql://startup:startup@localhost:5432/startup_agent` |
| `REDIS_URL` | 선택 | 큐/캐시용 Redis | `redis://localhost:6379/0` |

## LLM
| 변수 | 필수 | 설명 | 예시 |
|---|---|---|---|
| `LLM_PROVIDER` | 예 | LLM 제공자 | `ollama`, `openai` |
| `LLM_BASE_URL` | 조건부 | OpenAI 호환 API base URL | `http://ai.softline.co.kr:10909/v1` |
| `LLM_MODEL` | 예 | 기본 LLM 모델 | `gemma4:26b` |
| `LLM_API_KEY` | 조건부 | OpenAI 호환 API 키 | 빈 값 가능 |
| `OPENAI_API_KEY` | 조건부 | OpenAI 사용 시 API 키 | 비밀값 |
| `OPENAI_MODEL` | 조건부 | OpenAI 사용 시 모델 | `gpt-4.1` |
| `OPENAI_EMBEDDING_MODEL` | 조건부 | 임베딩 모델 | `text-embedding-3-large` |

## 에이전트 실행 설정
| 변수 | 필수 | 설명 | 기본값 |
|---|---|---|---|
| `AGENT_MAX_STEPS` | 예 | 한 요청에서 허용할 최대 에이전트 단계 | `12` |
| `AGENT_TIMEOUT_SECONDS` | 예 | 에이전트 실행 제한 시간 | `120` |
| `AGENT_PARALLEL_LIMIT` | 예 | 병렬 실행 제한 | `4` |
| `AGENT_DEFAULT_LANGUAGE` | 예 | 기본 응답 언어 | `ko` |

## 파일 저장소
| 변수 | 필수 | 설명 |
|---|---|---|
| `DOCUMENT_STORAGE_PATH` | 예 | 문서 저장 경로 |
| `REPORT_STORAGE_PATH` | 예 | 리포트 저장 경로 |
| `UPLOAD_STORAGE_PATH` | 예 | 사용자 업로드 저장 경로 |

## 외부 API
| 변수 | 필수 | 설명 |
|---|---|---|
| `KSTARTUP_API_KEY` | 선택 | K-Startup 지원사업 조회 |
| `BIZINFO_API_KEY` | 선택 | 기업마당 공고 조회 |
| `PUBLIC_DATA_API_KEY` | 선택 | 공공데이터포털 API |
| `SEMAS_API_KEY` | 선택 | 소상공인시장진흥공단/상권 데이터 |
| `NTS_API_KEY` | 선택 | 국세청 관련 조회 |
| `GOV24_API_KEY` | 선택 | 정부24/인허가 관련 조회 |
| `KAKAO_MAP_API_KEY` | 선택 | 주소/좌표/지도 |
| `NAVER_SEARCH_CLIENT_ID` | 선택 | 네이버 검색 API |
| `NAVER_SEARCH_CLIENT_SECRET` | 선택 | 네이버 검색 API secret |

## 알림
| 변수 | 필수 | 설명 |
|---|---|---|
| `EMAIL_HOST` | 선택 | 이메일 SMTP 호스트 |
| `EMAIL_PORT` | 선택 | 이메일 SMTP 포트 |
| `EMAIL_USER` | 선택 | 이메일 계정 |
| `EMAIL_PASSWORD` | 선택 | 이메일 비밀번호 |
| `KAKAO_ALIMTALK_API_KEY` | 선택 | 카카오 알림톡 |
| `SMS_API_KEY` | 선택 | 문자 발송 |

## 보안
| 변수 | 필수 | 설명 |
|---|---|---|
| `JWT_SECRET_KEY` | 예 | JWT 서명 키. 운영에서는 반드시 교체 |
| `JWT_ALGORITHM` | 예 | JWT 알고리즘 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 예 | 액세스 토큰 만료 시간 |

## 로깅
| 변수 | 필수 | 설명 |
|---|---|---|
| `LOG_LEVEL` | 예 | 로그 레벨 |
| `LOG_FORMAT` | 예 | 로그 형식. `json` 권장 |

## 주의사항
- `.env.example`에는 실제 API 키, 토큰, 비밀번호를 넣지 않는다.
- 운영 환경의 `JWT_SECRET_KEY`는 `change-me`를 사용하면 안 된다.
- 외부 API 키가 없을 때는 도구가 `blocked` 또는 `needs_more_input` 상태를 반환해야 한다.
