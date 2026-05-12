from fastapi import APIRouter, HTTPException

from app.playbooks.loader import list_playbooks, load_playbook

router = APIRouter(prefix="/playbooks", tags=["playbooks"])


@router.get("")
def get_playbooks(manager_id: str | None = None) -> dict:
    return {"playbooks": list_playbooks(manager_id=manager_id)}


@router.get("/{business_type}")
def get_playbook(business_type: str, manager_id: str | None = None) -> dict:
    content = load_playbook(business_type, manager_id=manager_id)
    if content is None:
        raise HTTPException(
            status_code=404,
            detail=f"[Playbooks API] Playbook not found: {business_type}",
        )
    return {"id": business_type, "content": content}
