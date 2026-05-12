# 문서 인덱스

## 목적
작업 중 필요한 문서를 빠르게 찾기 위한 문서 지도다. 공통 운영 기준은 `docs/team-common-brief.md`에 모으고, 나머지 문서는 세부 원본 역할만 맡는다.

## 시작 문서
| 파일 | 역할 |
|---|---|
| `AGENTS.md` | Codex 최초 진입 문서 |
| `docs/team-common-brief.md` | 팀 공통 작업 기준과 현재 구현 상태 |
| `docs/document-index.md` | 전체 문서 지도 |

## 앱 설계 원본
| 파일 | 역할 |
|---|---|
| `docs/agent-architecture.md` | 4단 에이전트 구조 |
| `docs/agent-contract.md` | 에이전트 간 JSON 입출력 계약 |
| `docs/agent-registry.md` | 12개 도메인 매니저와 58개 서브에이전트 |
| `docs/api-contract.md` | 백엔드 API 계약 |
| `docs/env-guide.md` | 환경변수 가이드 |
| `docs/playbook-guide.md` | 업종별 플레이북 작성 규칙 |
| `docs/orchestration-routing-standard.html` | 오케스트레이터와 도메인 매니저 라우팅 표준 |
| `docs/operations/domain-developer-file-map.md` | 도메인 개발자별 수정 파일과 충돌 방지 기준 |

## 업종별 플레이북
| 파일 | 역할 |
|---|---|
| `playbooks/cafe.md` | 카페·음식점 플레이북 |
| `playbooks/ecommerce.md` | 온라인 쇼핑몰 플레이북 |
| `playbooks/saas.md` | SaaS·앱 창업 플레이북 |
| `playbooks/academy.md` | 학원·교육 플레이북 |
| `playbooks/beauty.md` | 뷰티·헬스케어 플레이북 |

## 구현 참고 자료
| 파일 | 역할 |
|---|---|
| `docs/operations/sample-agent-run-request.json` | `/api/agents/run` 샘플 요청 |
| `docs/operations/domain-developer-file-map.md` | 여러 명이 도메인별로 개발할 때의 파일 소유 경계 |
| `.env.example` | 환경변수 샘플 |

## Codex 작업 규칙
| 파일 | 역할 |
|---|---|
| `.agents/context/project-overview.md` | 프로젝트 목표와 현재 우선순위 |
| `.agents/context/architecture.md` | Codex 작업용 아키텍처 요약 |
| `.agents/context/domain-glossary.md` | 도메인 용어 정의 |
| `.agents/context/active-decisions.md` | 현재 유효한 설계 결정 |
| `.agents/rules/coding-rules.md` | 코딩 규칙 |
| `.agents/rules/safety-boundary.md` | 안전 경계 |
| `.agents/rules/tool-policy.md` | 도구 사용 정책 |
| `.agents/rules/change-policy.md` | 변경 크기별 정책 |

## 워크플로우
| 파일 | 역할 |
|---|---|
| `.agents/workflows/feature-workflow.md` | 기능 추가 절차 |
| `.agents/workflows/bugfix-workflow.md` | 버그 수정 절차 |
| `.agents/workflows/refactor-workflow.md` | 리팩터링 절차 |
| `.agents/workflows/review-workflow.md` | 리뷰 절차 |
| `.agents/workflows/cleanup-workflow.md` | 정리 절차 |

## 검사와 평가
| 파일 | 역할 |
|---|---|
| `.agents/checks/ci-gates.md` | 검사 게이트 |
| `.agents/checks/definition-of-done.md` | 완료 기준 |
| `.agents/checks/eval-rubric.md` | 평가 기준 |
| `.agents/checks/failure-patterns.md` | 반복 실패 패턴 |

## 아이디어와 프롬프트
| 파일 | 역할 |
|---|---|
| `.agents/ideas/idea-template.md` | 아이디어 작성 템플릿 |
| `.agents/ideas/backlog.md` | 아이디어 백로그 |
| `.agents/prompts/task-template.md` | 작업 요청 템플릿 |
| `.agents/prompts/commit-template.md` | 커밋 메시지 템플릿 |
| `.agents/prompts/roadmap-template.md` | 로드맵 템플릿 |

## 사용 규칙
1. 시작할 때는 `AGENTS.md` → `docs/document-index.md` → `docs/team-common-brief.md` 순서로 확인한다.
2. 코드 작업은 `.agents/*`의 작업 규칙을 따른다.
3. 앱 구조 판단은 `docs/agent-*` 문서를 따른다.
4. 협업 방식, 현재 구현 상태, 도메인 개발 규칙은 `docs/team-common-brief.md`를 따른다.
5. 업종별 차이는 `playbooks/*.md`를 따른다.
