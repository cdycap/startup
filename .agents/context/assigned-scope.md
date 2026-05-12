# 현재 담당 작업 범위

## 목적
이 문서는 현재 세션과 이후 Codex 작업에서 담당 도메인 범위를 혼동하지 않도록 기록한다.
공통 설계 원본은 `docs/`와 `playbooks/`를 따르고, 이 파일은 작업 범위 메모로만 사용한다.

## 담당 도메인
현재 담당 범위는 아래 5개 도메인 매니저다.

1. 인력·조직·노무 매니저
2. 마케팅·브랜드·GTM 매니저
3. 운영·SOP·IT 매니저
4. 성장·스케일업·위기관리 매니저
5. 문서·리포트 생성 매니저

## 담당 서브에이전트

### 인력·조직·노무
- `people_labor_org_jd`
- `people_labor_recruiting_sourcing`
- `people_labor_contract_insurance`
- `people_labor_hr_compliance_classification`

### 마케팅·브랜드·GTM
- `marketing_gtm_strategy`
- `marketing_gtm_brand_identity`
- `marketing_gtm_performance_marketing`
- `marketing_gtm_content_seo`
- `marketing_gtm_growth_crm`

### 운영·SOP·IT
- `operations_it_sop_process`
- `operations_it_inventory_supplier`
- `operations_it_pos_kiosk_cs`

### 성장·스케일업·위기관리
- `growth_risk_kpi_performance`
- `growth_risk_data_dashboard`
- `growth_risk_scale_crisis`

### 문서·리포트 생성
- `document_report_business_plan_application`
- `document_report_ir_pitch_deck`
- `document_report_final_onepager_qa`

## 작업 원칙
- 다른 도메인 매니저 구현은 건드리지 않는다.
- 새 에이전트 ID를 만들지 않는다.
- 기존 58개 레지스트리 안에서만 구현한다.
- 기본 수정 범위는 담당 도메인 매니저 파일, 담당 테스트 파일, 필요한 플레이북 변경으로 제한한다.
- 공통 파일, API 계약, 레지스트리, runner 변경이 필요하면 먼저 사용자에게 알리고 확인받는다.
