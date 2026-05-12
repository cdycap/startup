import os
from dataclasses import dataclass


@dataclass(frozen=True)
class LegalComplianceSettings:
    public_data_service_key: str = os.getenv("PUBLIC_DATA_SERVICE_KEY", "")
    law_open_api_oc: str = os.getenv("LAW_OPEN_API_OC", "")
    kipris_trademark_service_key: str = os.getenv(
        "KIPRIS_TRADEMARK_SERVICE_KEY",
        os.getenv("PUBLIC_DATA_SERVICE_KEY", ""),
    )


legal_compliance_settings = LegalComplianceSettings()
