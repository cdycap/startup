from dataclasses import dataclass


@dataclass(frozen=True)
class GrowthRiskEvidenceSource:
    id: str
    source_name: str
    source_url: str
    note: str


AGENT_REGISTRY_SOURCE = GrowthRiskEvidenceSource(
    id="ev_growth_registry",
    source_name="창업지원 AI 에이전트 레지스트리",
    source_url="docs/agent-registry.md",
    note="성장·스케일업·위기관리 매니저의 공식 역할과 서브에이전트 범위",
)

SAAS_PLAYBOOK_SOURCE = GrowthRiskEvidenceSource(
    id="ev_saas_playbook",
    source_name="SaaS·앱 창업 플레이북",
    source_url="playbooks/saas.md",
    note="SaaS 성장 리스크, 데이터/API, 활성 도메인 매니저 기준",
)

TEAM_BRIEF_SOURCE = GrowthRiskEvidenceSource(
    id="ev_team_common_brief",
    source_name="팀 공통 브리프",
    source_url="docs/team-common-brief.md",
    note="에이전트는 판단과 리스크 정리, 계산·조회·저장은 도구/API/DB 계층에서 처리",
)

EXPERT_REVIEW_SOURCE = GrowthRiskEvidenceSource(
    id="ev_growth_expert_review",
    source_name="성장 의사결정 전문가 검토 기준",
    source_url="docs/team-common-brief.md",
    note="확장, 철수, 피벗처럼 비용과 조직 영향이 큰 결정은 전문가 검토 대상으로 분리",
)
