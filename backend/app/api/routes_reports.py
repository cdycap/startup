from uuid import uuid4

from fastapi import APIRouter

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("")
def create_report(payload: dict) -> dict:
    report_id = f"report_{uuid4().hex[:8]}"
    return {
        "report_id": report_id,
        "status": "created",
        "download_url": f"/api/reports/{report_id}",
        **payload,
    }


@router.get("/{report_id}")
def get_report(report_id: str) -> dict:
    return {"report_id": report_id, "status": "stub"}
