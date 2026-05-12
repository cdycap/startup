# Agent Knowledge Map

작성일: 2026-05-08  
범위: 7~11번 도메인 매니저와 하위 서브에이전트

이 문서는 각 서브에이전트를 단순 프롬프트가 아니라 `LLM + RAG + tools + templates + checklists + risk rules` 실행 단위로 고도화하기 위한 지식 설계표다.

## 적용 원칙

- `RAG`는 공식 기준, 템플릿, 체크리스트, 업종별 playbook, 사례, 평가 루브릭을 검색하는 근거 계층이다.
- `Tools`는 계산, 분류, 점수화, 검산, 구조화처럼 LLM이 직접 계산하면 위험한 작업을 담당한다.
- `Templates`는 공고문, 계약 조건표, SOP, 캠페인 브리프, 문서 목차처럼 반복 산출물의 골격이다.
- `Checklists`는 누락 정보, 실행 전 점검, 전문가 검토 필요 여부를 판단하는 기준이다.
- `Risk Rules`는 단정 금지, 전문가 검토, 최신성 표시, 고위험 분류 같은 안전장치다.
- 초기 MVP에서는 각 서브에이전트당 5~10개 핵심 지식 자료부터 시작한다.

## RAG Metadata 표준안

```json
{
  "doc_id": "people_labor_contract_standard_kr_2026",
  "domain": "people_labor",
  "subagent": "people_labor_contract_insurance",
  "source_type": "official_guideline",
  "authority_level": "official",
  "jurisdiction": "KR",
  "business_types": ["all"],
  "tags": ["근로계약", "4대보험", "임금"],
  "effective_date": "2026-01-01",
  "last_verified_at": "2026-05-08",
  "risk_level": "high",
  "citation_required": true,
  "expert_review_required": true
}
```

권장 필수 메타데이터:

| 필드 | 설명 |
|---|---|
| `domain` | 도메인 매니저 ID |
| `subagent` | 서브에이전트 ID |
| `source_type` | official_guideline, template, checklist, playbook, case, rubric 등 |
| `authority_level` | official, platform, internal, example 등 |
| `business_types` | cafe, ecommerce, saas 등 적용 업종 |
| `tags` | 검색/필터용 주제 태그 |
| `effective_date` | 제도/정책/기준 적용일 |
| `last_verified_at` | 마지막 확인일 |
| `risk_level` | low, medium, high |
| `citation_required` | 출처 표시 필요 여부 |
| `expert_review_required` | 전문가 검토 필요 여부 |

---

# 1. 인력·조직·노무 매니저 (`people_labor`)

## 요약

| 항목 | 내용 |
|---|---|
| 핵심 지식 | 노동 기준, 채용/JD, 근로계약, 4대보험, 근로자성 |
| 기존 tools | `backend/app/tools/people_labor/playbook_loader.py`, `labor_contract_tool.py`, `worker_status_tool.py` |
| 기존 playbooks | `backend/app/agents/subagents/people_labor/playbooks/*.json` |
| 우선 고도화 | 공식 노동 기준 RAG, JD/채용 템플릿, 근로계약 체크리스트 |

## 서브에이전트별 지식 설계

| 서브에이전트 | RAG 자료 | Tools | Templates | Checklists | Risk Rules | 우선순위 |
|---|---|---|---|---|---|---|
| `people_labor_org_jd` 조직설계·JD | 업종별 초기 인력 구성 사례, NCS 직무기술서, 스타트업 초기 역할 분장 사례, 업종별 playbook | playbook loader, 역할/업무 매핑 도구, 인력 구성 시나리오 생성기 | 초기 조직도, 역할정의서, JD 초안, R&R 표 | 대표가 직접 할 일, 첫 채용 역할, 위임 가능 업무, 피크타임/운영시간 확인 | 인원 수 단정 금지, 영업시간/운영방식 없으면 시나리오형 답변, 채용/계약 검토 handoff | P1 |
| `people_labor_recruiting_sourcing` 채용전략·소싱 | 채용공고 예시, 직무별 소싱 채널, 면접 질문 사례, 업종별 채용 문구 | 채용 채널 추천기, 면접 질문 생성기, 평가표 생성기 | 채용공고, 면접 질문지, 후보자 평가표, 채용 조건표 | 역할, 근무형태, 지역/근무방식, 보상 범위, 필수 역량 | 보상/근무조건 미정이면 공고 확정 금지, 차별 표현 금지, 근로계약 검토 handoff | P1 |
| `people_labor_contract_insurance` 근로계약·4대보험 | 고용노동부 표준근로계약서, 단시간/기간제 계약서, 최저임금, 주휴수당, 4대보험 가입 기준 | `labor_contract_tool`, 임금/근로시간 검산기, 4대보험 체크 도구 | 근로조건표, 근로계약 체크리스트, 입사 처리 체크리스트 | 임금, 근무일/시간, 휴게, 계약기간, 업무내용, 근무장소, 4대보험 여부 | 법률 단정 금지, 최신 기준 확인일 표시, high risk면 노무사/공단 확인, 서면명시 누락 경고 | P0 |
| `people_labor_hr_compliance_classification` HR Compliance·근로자성 | 근로자성 판단 기준, 프리랜서/용역/도급 계약 구분 자료, 지휘감독 판례/해설, 사업소득/3.3 관련 자료 | `worker_status_tool`, 근로자성 리스크 점수화 도구 | 프리랜서 계약 전 체크리스트, 업무 실태 질문표, 증빙 정리표 | 지휘감독, 출퇴근, 고정근무, 대체 가능성, 장비/계정, 전속성, 보수 방식 | 계약명보다 실질 우선, high risk면 전문가 검토, 근로자성 단정 금지, 계약서와 실제 운영 불일치 경고 | P0 |

---

# 2. 마케팅·브랜드·GTM 매니저 (`marketing_gtm`)

## 요약

| 항목 | 내용 |
|---|---|
| 핵심 지식 | GTM, 브랜드, 광고, SEO, 콘텐츠, CRM |
| 기존 tools | `backend/app/tools/marketing_gtm/*.py` |
| 기존 playbooks | `backend/app/agents/subagents/marketing_gtm/playbooks/*.json` |
| 우선 고도화 | 플랫폼 공식 가이드, 캠페인 템플릿, 콘텐츠/CRM 플레이북 |

## 서브에이전트별 지식 설계

| 서브에이전트 | RAG 자료 | Tools | Templates | Checklists | Risk Rules | 우선순위 |
|---|---|---|---|---|---|---|
| `marketing_gtm_strategy` GTM Strategy | 업종별 출시전략 playbook, GTM 사례, 판매 채널별 전략, 초기 고객 검증 자료 | `gtm_strategy_tool`, GTM 단계 분류기, 채널 우선순위 도구 | GTM 플랜, 출시 전/후 액션 플랜, 채널 실험표 | 타깃 고객, 판매방식, 핵심 제안, 출시 목표, 예산 | 채널 과다 추천 금지, 타깃 불명확하면 가설형 제안, 성과지표 handoff | P1 |
| `marketing_gtm_brand_identity` Brand Identity | 네이밍/포지셔닝 사례, 브랜드 톤앤매너, 경쟁 브랜드 분석 자료 | `brand_identity_tool`, 포지셔닝 맵 생성기, 메시지 구조화 도구 | 브랜드 컨셉 정의서, 네이밍 후보표, 슬로건/메시지 템플릿 | 타깃 고객, 차별점, 경쟁자, 브랜드 톤, 금지어 | 상표권 가능성 단정 금지, 법무/IP 체크 handoff, 과장 표현 주의 | P1 |
| `marketing_gtm_performance_marketing` Performance Marketing | Google/Meta/Naver/Kakao 광고 가이드, 전환추적 가이드, 업종별 캠페인 구조 | `performance_marketing_tool`, 예산 배분 도구, CAC/ROAS 계산기, UTM builder | 광고 캠페인 브리프, 테스트 설계표, 랜딩페이지 체크리스트 | 광고 채널, 전환 목표, 예산, 객단가, 마진, 추적 이벤트 | 성과 보장 금지, 추적 미설정 시 집행 경고, 개인정보/광고심의 주의 | P1 |
| `marketing_gtm_content_seo` Content & SEO | Google SEO, 네이버 서치어드바이저, 블로그/상세페이지 구조, 콘텐츠 사례 | `content_seo_tool`, 키워드/콘텐츠 캘린더 생성기, SEO 점검 도구 | 콘텐츠 캘린더, SEO 글 구조, 상세페이지/랜딩 구조 | 핵심 키워드, 콘텐츠 채널, 발행 주기, 전환 목표 | 검색 순위 보장 금지, 공식 가이드 우선, 의료/금융 등 민감업종 주의 | P1 |
| `marketing_gtm_growth_crm` Growth & CRM | CRM 메시지 사례, 리뷰/재방문 playbook, 쿠폰/리텐션 사례, 개인정보 동의 자료 | `growth_crm_tool`, CRM 여정 설계기, 메시지 타이밍 도구 | CRM 시나리오, 알림톡/문자/이메일 템플릿, 재방문 쿠폰 플랜 | 고객 세그먼트, 퍼널 단계, CRM 채널, 동의 상태, 개인정보 항목 | 개인정보/수신동의 없으면 발송 금지, 과도한 할인 의존 경고, legal/privacy handoff | P1 |

---

# 3. 운영·SOP·IT 매니저 (`operations_it`)

## 요약

| 항목 | 내용 |
|---|---|
| 핵심 지식 | SOP, 발주/재고/공급처, POS/키오스크/CS |
| 기존 tools | `backend/app/tools/operations_it/*.py` |
| 기존 playbooks | `backend/app/agents/subagents/operations_it/playbooks/*.json` |
| 우선 고도화 | 업종별 SOP, 재고 기준표, CS/환불 템플릿, 도구 비교표 |

## 서브에이전트별 지식 설계

| 서브에이전트 | RAG 자료 | Tools | Templates | Checklists | Risk Rules | 우선순위 |
|---|---|---|---|---|---|---|
| `operations_it_sop_process` 운영 SOP·프로세스 | 업종별 오픈/마감 SOP, 위생/품질 체크 기준, 업무분장 사례 | `sop_process_tool`, 일일 운영표 생성기, 역할 매트릭스 생성기 | 오픈 체크리스트, 마감 체크리스트, 일일 운영표, 예외처리 플로우 | 운영방식, 오픈/마감 업무, 품질 기준, 예외상황, 담당자 | 현장 조건 미정이면 시나리오형, 위생/안전 고위험 항목은 전문가/법무 handoff | P1 |
| `operations_it_inventory_supplier` 발주·재고·공급처 | 재고관리 기준, 안전재고/재주문점 사례, 공급처 비교 기준, 폐기/로스 관리 | `inventory_supplier_tool`, 재주문점 계산기, 공급처 비교표 생성기 | 품목별 재고 기준표, 발주표, 공급처 비교표, 폐기 기록표 | 관리 품목, 발주 주기, 리드타임, 최소재고, 안전재고, 공급처 | 신선재고/폐기 리스크 경고, 단일 공급처 의존 경고, 원가 검토 handoff | P1 |
| `operations_it_pos_kiosk_cs` POS·키오스크·IT도구·CS | POS/키오스크/예약/CS 도구 비교, 환불/리뷰/클레임 대응 사례, 개인정보 처리 기준 | `pos_kiosk_cs_tool`, 도구스택 추천기, CS 응답 템플릿 생성기 | 주문/결제 흐름도, 연동 체크리스트, 환불 정책, 리뷰 응대 템플릿 | 도구 후보, 주문/결제/예약 접점, CS 채널, 환불 기준, 고객 데이터 | 개인정보/결제정보 처리 주의, 도구 가격 단정 금지, privacy/legal handoff | P1 |

---

# 4. 성장·스케일업·위기관리 매니저 (`growth_risk`)

## 요약

| 항목 | 내용 |
|---|---|
| 핵심 지식 | KPI, 데이터 대시보드, 확장, 위기관리, 피벗 |
| 기존 tools | `backend/app/tools/growth_risk/*.py` |
| 기존 playbooks | tools 내부 profile 중심, 향후 `knowledge/growth_risk` 지식팩 필요 |
| 우선 고도화 | KPI 사전, 대시보드 템플릿, 확장/위기 체크리스트 |

## 서브에이전트별 지식 설계

| 서브에이전트 | RAG 자료 | Tools | Templates | Checklists | Risk Rules | 우선순위 |
|---|---|---|---|---|---|---|
| `growth_risk_kpi_performance` KPI·성과관리 | 업종별 KPI 사전, 북극성 지표 예시, KPI tree 사례, 월간 리뷰 playbook | `kpi_tool`, KPI tree builder, 목표/기준값 구조화 도구 | KPI 정의표, 월간 리뷰 템플릿, 지표 담당자 표 | 성장 목표, 북극성 지표, 기준값, 목표값, 담당자, 점검 주기 | 지표 과다 설정 경고, 기준값 없으면 missing info, 재무/마케팅 handoff | P1 |
| `growth_risk_data_dashboard` 데이터스택·대시보드 | 대시보드 예시, 데이터 소스 매핑, 이벤트 수집 가이드, 지표 정의서 | `dashboard_tool`, 대시보드 스키마 생성기, 데이터 소스 매핑 도구 | 대시보드 섹션표, 이벤트 수집 계획, 데이터 담당표 | 데이터 소스, 추적 도구, 고객 이벤트, 매출 데이터, 담당자 | 개인정보/추적 동의 주의, 데이터 없음 단정 금지, POS/CRM handoff | P1 |
| `growth_risk_scale_crisis` 성장확장·위기관리 | 2호점/확장 체크리스트, 위기 신호 사례, 피벗/철수 기준, 자동화 우선순위 | `scale_crisis_tool`, scale readiness score, crisis scenario planner | 확장 로드맵, 위기 대응 플랜, 중단 기준표, 피벗 판단표 | 성장 목표, 확장 대상, 위기 신호, 런웨이, 매출 하락, churn | 현금흐름/단위경제성 없으면 확장 권고 금지, high risk면 finance/expert handoff | P1 |

---

# 5. 문서·리포트 생성 매니저 (`document_report`)

## 요약

| 항목 | 내용 |
|---|---|
| 핵심 지식 | 사업계획서, 지원사업 신청서, IR, 원페이지, 최종 리포트 |
| 기존 tools | `backend/app/tools/document_report/*.py` |
| 기존 playbooks | tools 내부 profile 중심, 향후 양식/루브릭 지식팩 필요 |
| 우선 고도화 | 공식 신청서 양식, 평가 루브릭, 문서 템플릿, 일관성 검증 규칙 |

## 서브에이전트별 지식 설계

| 서브에이전트 | RAG 자료 | Tools | Templates | Checklists | Risk Rules | 우선순위 |
|---|---|---|---|---|---|---|
| `document_report_business_plan_application` 사업계획서·지원사업 신청서 | K-Startup/지원사업 공고, 사업계획서 양식, 평가항목, 제출서류, 작성 예시 | `business_plan_tool`, missing field checker, rubric scorer | 사업계획서 목차, 문항별 답변 초안, 제출서류 체크리스트 | 사업명, 문제, 해결방안, 타깃, 수익모델, 시장근거, 예산 | 허위/과장 금지, 숫자 근거 필요, 제출 전 최신 공고 확인, funding/finance handoff | P0 |
| `document_report_ir_pitch_deck` IR Deck·Pitch 자료 | IR deck 구조, 투자자 Q&A 사례, 자금 사용 계획, traction 설명 사례 | `ir_pitch_tool`, slide outline generator, expected QA generator | IR 목차, 슬라이드별 메시지, 피치 스크립트, 투자자 Q&A | 문제, 솔루션, 시장, traction, 팀, 투자요청, 자금사용 | 투자성과 보장 금지, 재무/시장 규모 검산 필요, 민감 수치 출처 표시 | P1 |
| `document_report_final_onepager_qa` 최종 리포트·원페이지·Q&A | 상담 리포트 샘플, 원페이지 구조, 실행계획표, Q&A 사례, 품질 검수 기준 | `final_report_tool`, onepager generator, consistency checker | 최종 리포트 목차, 원페이지 요약, 실행 Q&A, 다음 액션표 | 상담 요약, 주요 발견, 다음 액션, 미해결 리스크, 고위험 도메인 | 고위험 도메인 누락 금지, 출처/숫자 최신성 확인, quality_evidence handoff | P1 |

---

# 우선 구축할 Knowledge Pack

## 1차 파일럿 후보

| 우선순위 | 서브에이전트 | 이유 |
|---|---|---|
| 1 | `people_labor_contract_insurance` | 공식 자료, 체크리스트, 리스크 룰 효과가 가장 명확하고 고위험 도메인이다. |
| 2 | `document_report_business_plan_application` | 템플릿/루브릭/RAG 효과가 곧바로 사용자 산출물 품질에 반영된다. |
| 3 | `operations_it_sop_process` | 업종별 SOP와 체크리스트를 붙이면 프롬프트 의존도를 크게 줄일 수 있다. |
| 4 | `marketing_gtm_content_seo` | 공식 플랫폼 가이드와 콘텐츠 템플릿을 RAG로 분리하기 좋다. |
| 5 | `growth_risk_kpi_performance` | KPI 사전과 대시보드 schema를 붙이면 반복 품질이 안정된다. |

## 권장 디렉터리 초안

```text
backend/app/knowledge/
├─ people_labor/
│  ├─ official/
│  ├─ templates/
│  ├─ checklists/
│  └─ risk_rules/
├─ marketing_gtm/
│  ├─ official_platform_docs/
│  ├─ playbooks/
│  ├─ templates/
│  └─ examples/
├─ operations_it/
│  ├─ sop/
│  ├─ inventory/
│  ├─ vendor_tools/
│  └─ cs_templates/
├─ growth_risk/
│  ├─ kpi_dictionary/
│  ├─ dashboards/
│  ├─ scaleup_checklists/
│  └─ crisis_playbooks/
└─ document_report/
   ├─ official_forms/
   ├─ report_templates/
   ├─ ir_templates/
   └─ scoring_rubrics/
```

## 다음 구현 단위 제안

1. `people_labor_contract_insurance` 지식팩 생성
2. `backend/app/knowledge/people_labor/contract_insurance/` 아래 JSON/Markdown 자료 5~10개 추가
3. 간단한 knowledge loader 구현
4. `contract_insurance.py`가 playbook + tool + knowledge snippets를 함께 사용하도록 수정
5. 테스트 질문 5개로 회귀 평가
