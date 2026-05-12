from app.agents.subagents.people_labor.contract_insurance import (
    AGENT_MANIFEST as contract_insurance_manifest,
    run as run_contract_insurance,
)
from app.agents.subagents.people_labor.hr_compliance_classification import (
    AGENT_MANIFEST as hr_compliance_classification_manifest,
    run as run_hr_compliance_classification,
)
from app.agents.subagents.people_labor.org_jd import (
    AGENT_MANIFEST as org_jd_manifest,
    run as run_org_jd,
)
from app.agents.subagents.people_labor.recruiting_sourcing import (
    AGENT_MANIFEST as recruiting_sourcing_manifest,
    run as run_recruiting_sourcing,
)

__all__ = [
    "contract_insurance_manifest",
    "hr_compliance_classification_manifest",
    "org_jd_manifest",
    "recruiting_sourcing_manifest",
    "run_contract_insurance",
    "run_hr_compliance_classification",
    "run_org_jd",
    "run_recruiting_sourcing",
]
