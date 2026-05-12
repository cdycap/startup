from app.agents.subagent_routing_profiles.types import SubagentRoutingProfile


PROFILE_OVERRIDES: dict[str, SubagentRoutingProfile] = {
    "trade_area_location_trade_area_analysis": {
        "routing_order": 10,
        "keywords": ["상권", "유동인구", "상권분석", "지역", "마포", "홍대"],
        "business_types": ["cafe", "restaurant", "academy", "beauty", "fitness"],
        "operation_types": ["offline_store", "takeout"],
        "goals": ["location_check", "validation"],
        "base_required": True,
    },
    "trade_area_location_store_evaluation": {
        "routing_order": 20,
        "keywords": ["입지", "점포", "후보지", "매장", "평가"],
        "operation_types": ["offline_store", "takeout"],
        "goals": ["location_check"],
    },
    "trade_area_location_lease_terms": {
        "routing_order": 30,
        "keywords": ["임대", "권리금", "보증금", "월세", "계약조건"],
        "operation_types": ["offline_store", "takeout"],
        "goals": ["location_check", "finance_check"],
        "risk_level": "high",
    },
    "trade_area_location_competition_foot_traffic": {
        "routing_order": 40,
        "keywords": ["경쟁", "밀도", "유동인구", "고객권역", "동선"],
        "business_types": ["cafe", "restaurant", "academy", "beauty", "fitness"],
        "operation_types": ["offline_store", "takeout"],
    },
    "trade_area_location_site_risk_check": {
        "routing_order": 50,
        "keywords": ["현장", "리스크", "누수", "소음", "민원", "시설"],
        "operation_types": ["offline_store", "takeout"],
        "risk_level": "high",
    },
}
