# 상권·부동산·입지 서브에이전트 요약

기록 시각: 2026-05-07

이 문서는 `trade_area_location` 도메인에 현재 구현된 서브에이전트들의 역할, 주요 입력, 반환 결과를 빠르게 확인하기 위한 요약이다.

모든 서브에이전트는 공통 계약인 `AgentRunResponse` 형식으로 결과를 반환한다.

```text
summary
findings
risks
next_actions
evidence
confidence
handoff
```

## 1. 상권분석 에이전트

파일:
- `trade_area_analysis.py`

공식 ID:
- `trade_area_location_trade_area_analysis`

역할:
- 후보 지역과 업종 기준으로 상권을 종합 진단한다.
- 수요, 경쟁, 접근성·유동, 데이터 출처, 데이터 커버리지, 수익성 예비진단을 정리한다.
- 외부 상권 데이터가 있는지에 따라 신뢰도를 다르게 표시한다.
- 업종별 플레이북 관점, 실데이터 핵심 지표, 지역 정규화, 데이터 품질 경고를 함께 표시한다.

주요 입력:
- `business_type`
- `region`
- `concept`
- `target_customers`
- `competitors`
- `footfall`
- `nearby_facilities`
- `candidate_site`
- `trade_area_data`
- `region_normalization`
- `playbook_context`

대표 findings:
- `종합 진단`
- `상권 범위`
- `업종별 판단 기준`
- `실데이터 핵심 지표`
- `지역 정규화`
- `데이터 품질 경고`
- `수요 신호`
- `경쟁 강도`
- `접근성·유동`
- `데이터 출처 상태`
- `상권 점수표`
- `데이터 커버리지`
- `수익성 예비진단`

handoff:
- 입력 부족 시 `common_ops_onboarding_diagnosis`
- 경쟁·유동 보강 필요 시 `trade_area_location_competition_foot_traffic`
- 상권 판단 후 점포 평가가 필요하면 `trade_area_location_store_evaluation`

고도화 메모:
- 카페, 학원, 뷰티는 기본 플레이북 판단축을 내장해 업종별로 다른 체크 기준을 표시한다.
- `inputs.playbook_context`가 있으면 입력된 플레이북 세부 기준을 우선 사용한다.
- `period`, `same_category_store_count`, `monthly_avg_sales`, `daily_footfall`, `resident_population`, `worker_population` 등 실데이터 핵심 지표를 요약한다.
- 샘플 데이터, 오래된 기준월, 일부 provider 실패, 월세/매출 비율 과다를 리스크로 표시한다.

## 2. 경쟁밀도·유동인구·고객권역 에이전트

파일:
- `competition_foot_traffic.py`

공식 ID:
- `trade_area_location_competition_foot_traffic`

역할:
- 경쟁점 수와 반경별 경쟁밀도를 분석한다.
- 시간대별 유동인구 품질을 판단한다.
- 배후시설, 고객권역, 외부 상권 데이터 유무를 확인한다.

주요 입력:
- `competitors`
- `competitor_counts_by_radius`
- `footfall`
- `nearby_facilities`
- `customer_area`
- `trade_area_data`

대표 findings:
- `반경별 경쟁밀도`
- `시간대별 유동`
- `배후수요 신호`
- `고객권역`
- `조회 데이터 상태`

handoff:
- 경쟁·유동·고객권역·상권 데이터가 충분하면 `trade_area_location_store_evaluation`
- 부족하면 다시 `trade_area_location_trade_area_analysis`

## 3. 입지·점포 평가 에이전트

파일:
- `store_evaluation.py`

공식 ID:
- `trade_area_location_store_evaluation`

역할:
- 후보 점포의 현장 조건을 평가한다.
- 층수, 면적, 전면폭, 가시성, 간판, 동선, 설비, 현장 기록을 확인한다.
- 점포 품질을 `양호`, `보통`, `주의`, `낮은 신뢰도`로 판단한다.

주요 입력:
- `candidate_site`
- `field_notes`

대표 findings:
- `점포 기본 조건`
- `가시성·간판`
- `접근성·동선`
- `공간·설비`
- `현장 기록`

handoff:
- 월세나 권리금 정보가 있으면 `trade_area_location_lease_terms`
- 없으면 `trade_area_location_site_risk_check`

## 4. 임대료·권리금·계약조건 에이전트

파일:
- `lease_terms.py`

공식 ID:
- `trade_area_location_lease_terms`

역할:
- 월세, 보증금, 권리금, 관리비, 계약기간, 원상복구, 갱신조건, 허용용도를 검토한다.
- 고정비 부담과 계약 리스크를 분리한다.
- 법률·재무 검토 필요성을 표시한다.

주요 입력:
- `candidate_site.monthly_rent`
- `candidate_site.deposit`
- `candidate_site.premium`
- `candidate_site.maintenance_fee`
- `candidate_site.lease_term_months`
- `candidate_site.restoration_clause`
- `candidate_site.renewal_terms`
- `candidate_site.permitted_use`

대표 findings:
- `고정비 구조`
- `권리금 회수 리스크`
- `계약 기간`
- `특약·용도 조항`

handoff:
- 고정비 부담이 크면 `finance_tax_bep_analysis`
- 아니면 `trade_area_location_site_risk_check`

## 5. 부동산 리스크·현장체크 에이전트

파일:
- `site_risk_check.py`

공식 ID:
- `trade_area_location_site_risk_check`

역할:
- 계약 전 현장 체크리스트를 정리한다.
- 설비, 동선·가시성, 계약 전 질문, 현장 기록 상태를 확인한다.
- 법무 또는 운영 리스크로 넘길 항목을 판단한다.

주요 입력:
- `candidate_site`
- `field_notes`

대표 findings:
- `현장 기록 상태`
- `설비 확인`
- `동선·가시성 확인`
- `계약 전 질문`

handoff:
- 계약 조항 확인이 필요하면 `legal_compliance_contract_review`
- 설비·운영 동선 리스크가 크면 `operations_it_sop_process`
- 현장 확인이 충분하면 다시 `trade_area_location_trade_area_analysis`

## 보조 helper

파일:
- `relevance.py`

역할:
- 정식 서브에이전트가 아니라 상권분석 호출 필요도를 판단하는 helper다.
- 카페, 학원, 뷰티처럼 입지 의존도가 높은 창업은 상권분석 호출 대상으로 분류한다.
- 순수 SaaS처럼 점포 입지 의존도가 낮은 창업은 상권분석 미호출 대상으로 분류한다.
- 온라인 쇼핑몰이라도 창고, 사무실, 매장 후보지 신호가 있으면 조건부 호출 대상으로 본다.
