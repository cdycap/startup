"""대화 흐름 스키마 — Phase 3 Conversational Adaptive Input.

오케스트레이터가 사용자에게 멀티턴으로 부족 정보를 묻기 위한 데이터 모양 정의.
LLM 호출이나 비즈니스 로직 없음 — 순수 스키마.

원칙(2026-05-09):
- 자동 보강 금지: 사용자가 명시 안 한 정보를 시스템이 추측·기본값으로 채우지 않는다.
- 프로그램 응답 페르소나: 20년 경력의 창업지원센터 부장 톤(정중·전문 존댓말).
  본 스키마 자체에는 텍스트가 없지만, 본 스키마를 채우는 generate_question 등에는
  반드시 위 톤이 적용되어야 한다. 로제 페르소나(애교·"오빠")는 호출자(개발자)
  대화에만 적용하며, 본 스키마에 담기는 사용자 노출 텍스트에는 절대 사용 금지.

영역: 총괄. 도메인 매니저·서브에이전트·도메인 도구는 본 모듈을 알 필요 없다.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


# 멀티턴 안전장치: 사용자 답변에도 정보가 부족하면 N라운드에서 자동 종료.
# UI는 "라운드 N/MAX_FOLLOWUP_ROUNDS" 라벨로 진행 상황을 표시한다.
MAX_FOLLOWUP_ROUNDS: int = 5


# 사용자 follow-up 답변 메시지의 5종 의사.
# intent_classifier.classify_intent가 반환하며, LLM 실패 시 보수적 default
# "skip_one"을 사용한다(자동 보강 금지 원칙: "answer"를 임의로 채우지 않음).
UserIntent = Literal[
    "answer",      # 정상 응답 (예: "친구 1명")
    "skip_one",    # 이 항목 모르겠다 / 다음 (예: "그건 모르겠어")
    "skip_all",    # 더 묻지 말고 진행 (예: "그만 묻고 진행해")
    "add_info",    # 추가 정보 자발적 제공 (예: "참고로 동업자도 있어요")
    "unclear",     # 분류 불가 → 호출자가 보수적으로 skip_one로 처리 권장
]


class ConversationTurn(BaseModel):
    """대화 한 회차 — 시스템 질문 1개 + 사용자 답변 1개.

    프런트가 conversation history(`turns`)에 누적 저장하며, 백엔드는 보관
    의무 없음(현 단계). 향후 `storage/projects/<id>/conversation.json`에
    저장하기로 결정될 경우 본 모델을 그대로 직렬화한다.
    """

    round: int
    question: str
    target_field: str = ""
    user_answer: str | None = None
    intent: UserIntent | None = None


class NextTurn(BaseModel):
    """다음에 사용자에게 던질 자연어 질문 1개.

    `conversation_engine.build_next_turn`(Phase 3.2)이 채우고, 오케스트레이터
    응답의 `OrchestrationRunResponse.next_turn` 필드(Phase 3.4에서 결합)에
    그대로 직렬화된다.

    프런트는 모드 A(채팅)에서 본 필드를 시스템 메시지로 렌더링한다(Phase 3.5).
    `is_terminal=True`면 마지막 라운드(자동 종료 직전 안내).
    None 반환은 "더 물을 필요 없음" 또는 "사용자 종료"를 의미하며 본 클래스는
    그 상태를 표현하지 않는다(Optional은 응답 필드 레벨에서 처리).
    """

    question: str
    target_field: str
    round: int
    max_rounds: int = MAX_FOLLOWUP_ROUNDS
    is_terminal: bool = False
