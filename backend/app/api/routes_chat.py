from uuid import uuid4

from fastapi import APIRouter

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/sessions")
def create_session(payload: dict) -> dict:
    return {"session_id": f"session_{uuid4().hex[:8]}", **payload}


@router.post("/sessions/{session_id}/messages")
def send_message(session_id: str, payload: dict) -> dict:
    return {
        "session_id": session_id,
        "message_id": f"msg_{uuid4().hex[:8]}",
        "reply": "초기 골격 응답입니다. 오케스트레이터 연결 후 실제 단계별 질문으로 교체합니다.",
        "requested_fields": [],
        "agent_trace_id": f"trace_{uuid4().hex[:8]}",
        "echo": payload,
    }
