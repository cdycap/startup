from app.agents.subagent_routing_profiles.types import SubagentRoutingProfile


PROFILE_OVERRIDES: dict[str, SubagentRoutingProfile] = {
    "legal_compliance_business_registration": {
        "routing_order": 10,
        "keywords": ["사업자등록", "법인", "개인사업자", "등록", "창업", "개업"],
        "business_types": [
            "cafe",
            "restaurant",
            "beauty",
            "academy",
            "ecommerce",
            "saas",
        ],
        "operation_types": ["offline_store", "takeout", "online", "hybrid"],
        "goals": ["legal_check", "setup"],
        "risk_level": "high",
    },
    "legal_compliance_articles_shareholder_agreement": {
        "routing_order": 20,
        "keywords": ["정관", "주주계약", "지분", "공동창업", "법인"],
        "goals": ["legal_check", "risk_check"],
        "risk_level": "high",
    },
    "legal_compliance_ip_check": {
        "routing_order": 30,
        "keywords": ["상표", "특허", "저작권", "브랜드", "IP"],
        "goals": ["legal_check", "risk_check"],
        "risk_level": "high",
    },
    "legal_compliance_contract_review": {
        "routing_order": 40,
        "keywords": ["계약", "임대차", "계약서", "검토"],
        "goals": ["legal_check", "risk_check"],
        "risk_level": "high",
    },
    "legal_compliance_terms_policy": {
        "routing_order": 50,
        "keywords": ["약관", "정책", "환불", "이용약관", "고지"],
        "operation_types": ["online", "hybrid"],
        "goals": ["legal_check", "setup"],
        "risk_level": "high",
    },
    "legal_compliance_privacy_pipa": {
        "routing_order": 60,
        "keywords": ["개인정보", "PIPA", "회원", "수집", "동의"],
        "operation_types": ["online", "hybrid"],
        "goals": ["legal_check", "risk_check"],
        "risk_level": "high",
    },
    "legal_compliance_permit_check": {
        "routing_order": 70,
        "keywords": ["인허가", "허가", "영업신고", "신고", "식품위생"],
        "business_types": ["cafe", "restaurant", "beauty", "academy", "fitness"],
        "operation_types": ["offline_store", "takeout"],
        "goals": ["legal_check", "risk_check"],
        "risk_level": "high",
        "base_required": True,
    },
}
