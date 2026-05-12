from fastapi import APIRouter

from app.core.runtime_logs import get_system_logs


router = APIRouter(prefix="/logs", tags=["logs"])


@router.get("")
def list_logs(limit: int = 200) -> dict[str, list[dict]]:
    return {"logs": get_system_logs(limit)}
