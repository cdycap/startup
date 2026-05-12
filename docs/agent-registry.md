# 도메인 매니저와 58개 서브에이전트 레지스트리

## 기본 원칙
- 기본 구현 단위는 12개 도메인 매니저와 58개 서브에이전트다.
- 110개/133개 후보는 이 58개 안의 세부능력, 업종별 플레이북, 후순위 옵션으로 흡수한다.
- 도구/API/DB는 에이전트 수에 포함하지 않는다.

## 도메인 매니저 12개

| No | 도메인 매니저 | 역할 |
|---:|---|---|
| 1 | 공통 운영 매니저 | 온보딩, 세션 메모리, 문서관리, 실행 트래킹, 전문가 연결 |
| 2 | 사업아이템·시장검증 매니저 | 문제, 고객, 시장, 경쟁, MVP, BM, 가격 검증 |
| 3 | 상권·부동산·입지 매니저 | 상권, 점포, 임대료, 권리금, 유동인구, 현장 리스크 |
| 4 | 법무·인허가·컴플라이언스 매니저 | 등록, 계약, 약관, 개인정보, 영업신고, 인허가 |
| 5 | 금융·정책자금·투자 매니저 | 지원사업, 정책자금, 보증, R&D, 투자, 텀시트 |
| 6 | 재무·세무·손익 매니저 | 초기비용, BEP, 현금흐름, 세무·회계 일정 |
| 7 | 인력·조직·노무 매니저 | 조직설계, 채용, 근로계약, 4대보험, 근로자성 |
| 8 | 마케팅·브랜드·GTM 매니저 | 브랜드, 광고, 콘텐츠, SEO, CRM, 출시전략 |
| 9 | 운영·SOP·IT 매니저 | SOP, 발주, 재고, 공급처, POS, 키오스크, CS |
| 10 | 성장·스케일업·위기관리 매니저 | KPI, 데이터, 확장, 자동화, 피벗, 위기 대응 |
| 11 | 문서·리포트 생성 매니저 | 사업계획서, 지원사업 신청서, IR, 원페이지, 최종 리포트 |
| 12 | 검증·출처·품질관리 매니저 | 출처, 최신성, 숫자검산, 누락점검, 리스크 |

## 58개 서브에이전트

### 1. 공통 운영 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 1 | `common_ops_onboarding_diagnosis` | 온보딩 진단 에이전트 | 창업 단계, 업종, 예산, 지역, 목표를 파악하고 필요한 도메인을 추천 |
| 2 | `common_ops_profile_memory` | 회사 프로필·세션 메모리 에이전트 | 대표자, 아이템, 재무가정, 이전 답변, 제출 이력 저장 |
| 3 | `common_ops_document_knowledge_base` | 문서관리·지식베이스 에이전트 | 업로드 문서와 생성 문서를 정리하고 근거 자료와 연결 |
| 4 | `common_ops_execution_tracker` | 실행 트래커 에이전트 | 체크리스트, 마감일, 할 일, 진행률 관리 |
| 5 | `common_ops_expert_escalation` | 전문가 연결·에스컬레이션 에이전트 | 고위험 항목을 전문가 검토 대상으로 분류 |

### 2. 사업아이템·시장검증 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 6 | `market_validation_problem_discovery` | 문제 발굴 에이전트 | 고객 문제와 창업 아이템의 해결 가치를 구조화 |
| 7 | `market_validation_market_research` | 시장조사 에이전트 | 시장 규모, 트렌드, 수요 근거, 성장성 조사 |
| 8 | `market_validation_customer_persona` | 고객 공감·페르소나 에이전트 | 타깃 고객, 구매동기, 고객 여정 정의 |
| 9 | `market_validation_experiment_design` | 가설검증·실험설계 에이전트 | 인터뷰, 설문, 랜딩페이지, 팝업 테스트 설계 |
| 10 | `market_validation_competitive_positioning` | 경쟁·포지셔닝 에이전트 | 경쟁자, 대체재, 차별점, 가격대 분석 |
| 11 | `market_validation_mvp_scope` | MVP·제품범위 에이전트 | 최소 검증 범위와 우선 기능 또는 메뉴·상품 구성 정의 |
| 12 | `market_validation_business_model` | 비즈니스모델 에이전트 | 수익 구조, 고객군, 채널, 비용 구조 정리 |
| 13 | `market_validation_pricing_revenue` | 수익모델·가격 에이전트 | 가격, 객단가, 구독료, 마진, 패키지 구성 설계 |
| 14 | `market_validation_technical_feasibility` | 기술타당성·구현난이도 에이전트 | SaaS, 앱, 키오스크, 자동화, 제조설비 구현 난이도 평가 |

### 3. 상권·부동산·입지 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 15 | `trade_area_location_trade_area_analysis` | 상권분석 에이전트 | 후보 지역의 수요, 경쟁, 접근성, 소비 패턴 분석 |
| 16 | `trade_area_location_store_evaluation` | 입지·점포 평가 에이전트 | 점포 위치, 가시성, 접근성, 면적, 동선, 주차 평가 |
| 17 | `trade_area_location_lease_terms` | 임대료·권리금·계약조건 에이전트 | 임대료 적정성, 권리금, 계약기간, 원상복구 리스크 점검 |
| 18 | `trade_area_location_competition_foot_traffic` | 경쟁밀도·유동인구·고객권역 에이전트 | 경쟁 수, 유동인구, 배후수요, 고객권역 해석 |
| 19 | `trade_area_location_site_risk_check` | 부동산 리스크·현장체크 에이전트 | 현장 방문 체크리스트와 계약 전 확인 질문 생성 |

### 4. 법무·인허가·컴플라이언스 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 20 | `legal_compliance_business_registration` | 사업자등록·법인설립 에이전트 | 개인사업자/법인 선택, 사업자등록, 등기, 기본 서류 안내 |
| 21 | `legal_compliance_articles_shareholder_agreement` | 정관·주주계약 에이전트 | 동업, 지분, 의결권, 투자 전후 주주관계 리스크 점검 |
| 22 | `legal_compliance_ip_check` | IP 체크 에이전트 | 상표, 특허, 디자인, 저작권 선행조사와 출원 우선순위 안내 |
| 23 | `legal_compliance_contract_review` | 계약서 에이전트 | 임대차, 외주, 용역, NDA, 공급계약 위험 조항 점검 |
| 24 | `legal_compliance_terms_policy` | 약관 에이전트 | 이용약관, 환불정책, 서비스 정책 초안과 리스크 표시 |
| 25 | `legal_compliance_privacy_pipa` | 개인정보·PIPA 가드 에이전트 | 개인정보 수집, 보관, 위탁, 동의, 처리방침 점검 |
| 26 | `legal_compliance_permit_check` | 영업신고·인허가 체크 에이전트 | 업종별 영업신고, 허가, 교육, 시설 기준 확인 |

### 5. 금융·정책자금·투자 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 27 | `funding_investment_grant_matching` | 정부지원사업 매칭 에이전트 | K-Startup, BizInfo, 지자체 공고와 사용자 조건 매칭 |
| 28 | `funding_investment_notice_monitoring` | 공고 모니터링·알림 에이전트 | 새 공고와 마감 임박 공고 추적 및 알림 생성 |
| 29 | `funding_investment_policy_loan_guarantee` | 정책자금·보증 Advisor 에이전트 | 소상공인 정책자금, 보증, 융자 가능성 평가 |
| 30 | `funding_investment_rd_grant_navigation` | R&D Grant Navigator 에이전트 | R&D 과제, TIPS, 기술개발 지원사업 적합성 판단 |
| 31 | `funding_investment_local_grant` | Local Grant 에이전트 | 지자체와 지역 기반 지원사업 후보 정리 |
| 32 | `funding_investment_investor_pitch` | 투자자 매칭·피치 에이전트 | VC, AC, 엔젤 후보와 피치 전략 제안 |
| 33 | `funding_investment_valuation_termsheet` | 밸류에이션·텀시트 에이전트 | 기업가치, 지분희석, 투자조건 리스크 해석 |

### 6. 재무·세무·손익 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 34 | `finance_tax_initial_cost` | 초기비용 산정 에이전트 | 인테리어, 보증금, 장비, 재고, 개발비 등 초기비용 구조화 |
| 35 | `finance_tax_bep_analysis` | 손익분기점·BEP 에이전트 | 고정비, 변동비, 객단가, 마진 기준 BEP 해석 |
| 36 | `finance_tax_cashflow_runway` | 현금흐름·런웨이 에이전트 | 자금 소진 시점과 월별 현금흐름 리스크 분석 |
| 37 | `finance_tax_accounting_calendar` | 세무·회계·인증 일정 에이전트 | 부가세, 원천세, 법인세, 인증 가능성, 세무 캘린더 관리 |

### 7. 인력·조직·노무 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 38 | `people_labor_org_jd` | 조직설계·JD 에이전트 | 초기 조직도, 역할, 직무기술서, 채용공고 생성 |
| 39 | `people_labor_recruiting_sourcing` | 채용전략·소싱 에이전트 | 채용 채널, 후보자 메시지, 면접 기준 설계 |
| 40 | `people_labor_contract_insurance` | 근로계약·4대보험 에이전트 | 근로계약, 4대보험, 연차, 임금 항목 점검 |
| 41 | `people_labor_hr_compliance_classification` | HR Compliance·근로자성 에이전트 | 프리랜서/근로자성, 취업규칙, 노무 리스크 점검 |

### 8. 마케팅·브랜드·GTM 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 42 | `marketing_gtm_strategy` | GTM Strategy 에이전트 | B2B/B2C별 시장진입 전략, 채널, 메시지, 출시 순서 설계 |
| 43 | `marketing_gtm_brand_identity` | Brand Identity 에이전트 | 네이밍, 톤앤매너, 브랜드 포지션, 상표 사전점검 |
| 44 | `marketing_gtm_performance_marketing` | Performance Marketing 에이전트 | 광고 캠페인, 예산, 키워드, 전환 목표 설계 |
| 45 | `marketing_gtm_content_seo` | Content & SEO 에이전트 | 콘텐츠 캘린더, 상세페이지, 블로그, 검색 최적화 |
| 46 | `marketing_gtm_growth_crm` | Growth & CRM 에이전트 | 퍼널, 재방문, 리뷰, 쿠폰, 알림톡, 이메일 전략 |

### 9. 운영·SOP·IT 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 47 | `operations_it_sop_process` | 운영 SOP·프로세스 에이전트 | 일일 운영 절차, 오픈/마감, 품질관리, 업무 흐름 정리 |
| 48 | `operations_it_inventory_supplier` | 발주·재고·공급처 에이전트 | 재고 기준, 발주 주기, 공급처 비교, 폐기율 관리 |
| 49 | `operations_it_pos_kiosk_cs` | POS·키오스크·IT도구·CS 에이전트 | POS, 예약, 주문, CS, 리뷰관리 도구 조합 제안 |

### 10. 성장·스케일업·위기관리 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 50 | `growth_risk_kpi_performance` | KPI·성과관리 에이전트 | 북극성 지표, KPI 트리, 월간 점검 지표 설계 |
| 51 | `growth_risk_data_dashboard` | 데이터스택·대시보드 에이전트 | 매출, 고객, 마케팅, 운영 데이터를 대시보드 구조로 정리 |
| 52 | `growth_risk_scale_crisis` | 성장확장·위기관리 에이전트 | 2호점, 글로벌, 자동화, 철수, 피벗, 위기 대응 로드맵 |

### 11. 문서·리포트 생성 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 53 | `document_report_business_plan_application` | 사업계획서·지원사업 신청서 에이전트 | 지원사업 제출용 사업계획서와 항목별 답변 초안 생성 |
| 54 | `document_report_ir_pitch_deck` | IR Deck·Pitch 자료 에이전트 | 투자자용 피치덱 구조, 스토리라인, 예상 Q&A 생성 |
| 55 | `document_report_final_onepager_qa` | 최종 리포트·원페이지·Q&A 에이전트 | 상담 결과를 요약 리포트, 원페이지, 실행 질문으로 정리 |

### 12. 검증·출처·품질관리 매니저 소속
| No | 공식 ID | 서브에이전트 | 역할 |
|---:|---|---|---|
| 56 | `quality_evidence_source_freshness` | 출처검증·최신성 에이전트 | 법령, 공고, 정책자금, 세무 정보의 출처와 확인일 점검 |
| 57 | `quality_evidence_risk_scoring` | 리스크 점수화 에이전트 | 법무, 세무, 자금, 시장, 운영 리스크를 낮음/보통/높음으로 평가 |
| 58 | `quality_evidence_number_gap_challenge` | 숫자검산·누락점검·반박검토 에이전트 | 계산 오류, 빠진 항목, 과도한 낙관 가정 검토 |
