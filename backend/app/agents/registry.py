DOMAIN_MANAGERS = [
    {"id": "common_ops", "name": "공통 운영 매니저"},
    {"id": "market_validation", "name": "사업아이템·시장검증 매니저"},
    {"id": "trade_area_location", "name": "상권·부동산·입지 매니저"},
    {"id": "legal_compliance", "name": "법무·인허가·컴플라이언스 매니저"},
    {"id": "funding_investment", "name": "금융·정책자금·투자 매니저"},
    {"id": "finance_tax", "name": "재무·세무·손익 매니저"},
    {"id": "people_labor", "name": "인력·조직·노무 매니저"},
    {"id": "marketing_gtm", "name": "마케팅·브랜드·GTM 매니저"},
    {"id": "operations_it", "name": "운영·SOP·IT 매니저"},
    {"id": "growth_risk", "name": "성장·스케일업·위기관리 매니저"},
    {"id": "document_report", "name": "문서·리포트 생성 매니저"},
    {"id": "quality_evidence", "name": "검증·출처·품질관리 매니저"},
]

_SUBAGENTS_BY_MANAGER = {
    "common_ops": [
        {"id": "common_ops_onboarding_diagnosis", "name": "온보딩 진단"},
        {"id": "common_ops_profile_memory", "name": "회사 프로필·세션 메모리"},
        {"id": "common_ops_document_knowledge_base", "name": "문서관리·지식베이스"},
        {"id": "common_ops_execution_tracker", "name": "실행 트래커"},
        {"id": "common_ops_expert_escalation", "name": "전문가 연결·에스컬레이션"},
    ],
    "market_validation": [
        {"id": "market_validation_problem_discovery", "name": "문제 발굴"},
        {"id": "market_validation_market_research", "name": "시장조사"},
        {"id": "market_validation_customer_persona", "name": "고객 공감·페르소나"},
        {"id": "market_validation_experiment_design", "name": "가설검증·실험설계"},
        {"id": "market_validation_competitive_positioning", "name": "경쟁·포지셔닝"},
        {"id": "market_validation_mvp_scope", "name": "MVP·제품범위"},
        {"id": "market_validation_business_model", "name": "비즈니스모델"},
        {"id": "market_validation_pricing_revenue", "name": "수익모델·가격"},
        {
            "id": "market_validation_technical_feasibility",
            "name": "기술타당성·구현난이도",
        },
    ],
    "trade_area_location": [
        {"id": "trade_area_location_trade_area_analysis", "name": "상권분석"},
        {"id": "trade_area_location_store_evaluation", "name": "입지·점포 평가"},
        {"id": "trade_area_location_lease_terms", "name": "임대료·권리금·계약조건"},
        {
            "id": "trade_area_location_competition_foot_traffic",
            "name": "경쟁밀도·유동인구·고객권역",
        },
        {"id": "trade_area_location_site_risk_check", "name": "부동산 리스크·현장체크"},
    ],
    "legal_compliance": [
        {"id": "legal_compliance_business_registration", "name": "사업자등록·법인설립"},
        {
            "id": "legal_compliance_articles_shareholder_agreement",
            "name": "정관·주주계약",
        },
        {"id": "legal_compliance_ip_check", "name": "IP 체크"},
        {"id": "legal_compliance_contract_review", "name": "계약서"},
        {"id": "legal_compliance_terms_policy", "name": "약관"},
        {"id": "legal_compliance_privacy_pipa", "name": "개인정보·PIPA 가드"},
        {"id": "legal_compliance_permit_check", "name": "영업신고·인허가 체크"},
    ],
    "funding_investment": [
        {"id": "funding_investment_grant_matching", "name": "정부지원사업 매칭"},
        {"id": "funding_investment_notice_monitoring", "name": "공고 모니터링·알림"},
        {
            "id": "funding_investment_policy_loan_guarantee",
            "name": "정책자금·보증 Advisor",
        },
        {"id": "funding_investment_rd_grant_navigation", "name": "R&D Grant Navigator"},
        {"id": "funding_investment_local_grant", "name": "Local Grant"},
        {"id": "funding_investment_investor_pitch", "name": "투자자 매칭·피치"},
        {"id": "funding_investment_valuation_termsheet", "name": "밸류에이션·텀시트"},
    ],
    "finance_tax": [
        {"id": "finance_tax_initial_cost", "name": "초기비용 산정"},
        {"id": "finance_tax_bep_analysis", "name": "손익분기점·BEP"},
        {"id": "finance_tax_cashflow_runway", "name": "현금흐름·런웨이"},
        {"id": "finance_tax_accounting_calendar", "name": "세무·회계·인증 일정"},
        {"id": "finance_tax_deduction_strategy", "name": "세무 최적화·공제 분류"},
    ],
    "people_labor": [
        {"id": "people_labor_org_jd", "name": "조직설계·JD"},
        {"id": "people_labor_recruiting_sourcing", "name": "채용전략·소싱"},
        {"id": "people_labor_contract_insurance", "name": "근로계약·4대보험"},
        {
            "id": "people_labor_hr_compliance_classification",
            "name": "HR Compliance·근로자성",
        },
    ],
    "marketing_gtm": [
        {"id": "marketing_gtm_strategy", "name": "GTM Strategy"},
        {"id": "marketing_gtm_brand_identity", "name": "Brand Identity"},
        {"id": "marketing_gtm_performance_marketing", "name": "Performance Marketing"},
        {"id": "marketing_gtm_content_seo", "name": "Content & SEO"},
        {"id": "marketing_gtm_growth_crm", "name": "Growth & CRM"},
    ],
    "operations_it": [
        {"id": "operations_it_sop_process", "name": "운영 SOP·프로세스"},
        {"id": "operations_it_inventory_supplier", "name": "발주·재고·공급처"},
        {"id": "operations_it_pos_kiosk_cs", "name": "POS·키오스크·IT도구·CS"},
    ],
    "growth_risk": [
        {"id": "growth_risk_kpi_performance", "name": "KPI·성과관리"},
        {"id": "growth_risk_data_dashboard", "name": "데이터스택·대시보드"},
        {"id": "growth_risk_scale_crisis", "name": "성장확장·위기관리"},
    ],
    "document_report": [
        {
            "id": "document_report_business_plan_application",
            "name": "사업계획서·지원사업 신청서",
        },
        {"id": "document_report_ir_pitch_deck", "name": "IR Deck·Pitch 자료"},
        {"id": "document_report_final_onepager_qa", "name": "최종 리포트·원페이지·Q&A"},
    ],
    "quality_evidence": [
        {"id": "quality_evidence_source_freshness", "name": "출처검증·최신성"},
        {"id": "quality_evidence_risk_scoring", "name": "리스크 점수화"},
        {
            "id": "quality_evidence_number_gap_challenge",
            "name": "숫자검산·누락점검·반박검토",
        },
    ],
}

SUBAGENTS = [
    {
        "id": subagent["id"],
        "manager_id": manager_id,
        "name": f"{subagent['name']} 에이전트",
    }
    for manager_id, subagents in _SUBAGENTS_BY_MANAGER.items()
    for subagent in subagents
]
