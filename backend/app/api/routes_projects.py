from uuid import uuid4

from fastapi import APIRouter

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("")
def create_project(payload: dict) -> dict:
    return {"project_id": f"project_{uuid4().hex[:8]}", **payload}


@router.get("/{project_id}")
def get_project(project_id: str) -> dict:
    return {"project_id": project_id, "status": "stub"}


@router.patch("/{project_id}")
def update_project(project_id: str, payload: dict) -> dict:
    return {"project_id": project_id, **payload}
