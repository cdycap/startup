from __future__ import annotations

from app.tools.funding_investment.grant_providers.base import GrantDataProvider
from app.tools.funding_investment.grant_search_models import GrantProgram, GrantSearchQuery


class SampleGrantProvider(GrantDataProvider):
    """Offline sample catalog used until live providers are connected."""

    provider_id = "sample_catalog"

    def fetch(self, query: GrantSearchQuery) -> list[GrantProgram]:
        return load_sample_grant_catalog()


def load_sample_grant_catalog() -> list[GrantProgram]:
    return [
        GrantProgram(
            id="grant_kstartup_pre_founder",
            title="예비창업패키지",
            provider="중소벤처기업부",
            region="전국",
            support_type="사업화",
            target_founder_types=["예비창업자"],
            target_stages=["아이디어", "사업계획 수립 중", "MVP"],
            keywords=["창업", "사업화", "초기", "예비창업자"],
            min_amount=10000000,
            max_amount=100000000,
            deadline_hint="상반기 정기 공고 중심",
            source_name="K-Startup",
            source_url="https://www.k-startup.go.kr/",
            published_at="2026-05-01",
            structured_sections={},
        ),
        GrantProgram(
            id="grant_bizinfo_smallbiz",
            title="소상공인 경영안정 지원사업",
            provider="소상공인시장진흥공단",
            region="전국",
            support_type="보조금",
            target_founder_types=["개인사업자", "법인"],
            target_stages=["사업자등록 완료", "매출 발생", "오픈준비"],
            keywords=["소상공인", "매장", "운영", "경영안정"],
            min_amount=5000000,
            max_amount=50000000,
            deadline_hint="분기별 또는 수시 공고",
            source_name="기업마당",
            source_url="https://www.bizinfo.go.kr/",
            published_at="2026-05-02",
            structured_sections={},
        ),
        GrantProgram(
            id="grant_tips_rnd",
            title="TIPS 연계 R&D 프로그램",
            provider="민간운영사 연계",
            region="전국",
            support_type="R&D",
            target_founder_types=["법인"],
            target_stages=["MVP", "매출 발생", "투자유치 준비"],
            keywords=["R&D", "기술", "SaaS", "딥테크", "TIPS"],
            min_amount=50000000,
            max_amount=500000000,
            deadline_hint="운영사 추천 기반 수시",
            source_name="K-Startup",
            source_url="https://www.k-startup.go.kr/",
            published_at="2026-05-03",
            structured_sections={},
        ),
        GrantProgram(
            id="grant_seoul_local",
            title="서울시 창업도약 지원사업",
            provider="서울시",
            region="서울",
            support_type="사업화",
            target_founder_types=["예비창업자", "개인사업자", "법인"],
            target_stages=["MVP", "사업자등록 완료", "매출 발생"],
            keywords=["서울", "창업", "도약", "사업화"],
            min_amount=10000000,
            max_amount=70000000,
            deadline_hint="연 1~2회",
            source_name="서울시 창업포털",
            source_url="https://www.startup-plus.kr/",
            published_at="2026-04-15",
            structured_sections={},
        ),
        GrantProgram(
            id="grant_gyeonggi_local",
            title="경기도 초기창업 성장지원",
            provider="경기도",
            region="경기",
            support_type="멘토링",
            target_founder_types=["예비창업자", "개인사업자"],
            target_stages=["아이디어", "MVP", "오픈준비"],
            keywords=["경기", "초기창업", "멘토링", "사업화"],
            min_amount=3000000,
            max_amount=30000000,
            deadline_hint="기관별 상이",
            source_name="경기스타트업플랫폼",
            source_url="https://www.gsp.or.kr/",
            published_at="2026-04-20",
            structured_sections={},
        ),
    ]
