from dataclasses import dataclass


@dataclass(frozen=True)
class DocumentReportEvidenceSource:
    id: str
    source_name: str
    source_url: str
    note: str


AGENT_REGISTRY_SOURCE = DocumentReportEvidenceSource(
    id="ev_document_registry",
    source_name="창업지원 AI 에이전트 레지스트리",
    source_url="docs/agent-registry.md",
    note="문서·리포트 생성 매니저의 공식 역할과 서브에이전트 범위",
)

TEAM_BRIEF_SOURCE = DocumentReportEvidenceSource(
    id="ev_team_common_brief",
    source_name="팀 공통 브리프",
    source_url="docs/team-common-brief.md",
    note="에이전트는 문서 구조화와 판단을 담당하고 파일 생성·저장은 도구/API/DB 계층으로 분리",
)

PLAYBOOK_GUIDE_SOURCE = DocumentReportEvidenceSource(
    id="ev_playbook_guide",
    source_name="플레이북 작성 가이드",
    source_url="docs/playbook-guide.md",
    note="업종별 차이는 플레이북의 질문, 체크 기준, 분석 관점으로 반영",
)

SAAS_PLAYBOOK_SOURCE = DocumentReportEvidenceSource(
    id="ev_saas_playbook",
    source_name="SaaS·앱 창업 플레이북",
    source_url="playbooks/saas.md",
    note="IR 또는 지원사업용 사업계획서 뼈대와 SaaS 주요 리스크 기준",
)

EXPERT_REVIEW_SOURCE = DocumentReportEvidenceSource(
    id="ev_document_expert_review",
    source_name="전문가 검토 필요 기준",
    source_url="docs/team-common-brief.md",
    note="법무, 세무, 금융, 인허가, 정책자금 영역은 출처와 전문가 검토 필요 여부를 표시",
)
