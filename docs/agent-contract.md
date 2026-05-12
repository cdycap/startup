# 에이전트 간 입출력 계약

## 목적
에이전트 간 통신을 자유 대화문이 아니라 구조화된 JSON으로 고정한다. 이를 통해 결과 병합, UI 표시, 로그 저장, 품질 검증을 안정화한다.

## 공통 요청 형식

```json
{
  "request_id": "uuid",
  "user_id": "user_001",
  "project_id": "startup_001",
  "business_type": "카페",
  "stage": "오픈준비",
  "region": "서울 마포구",
  "budget": 50000000,
  "active_playbooks": ["cafe", "offline_store", "low_budget"],
  "task": {
    "domain": "상권·부동산·입지",
    "manager": "상권·부동산·입지 매니저",
    "agent": "상권분석 에이전트",
    "objective": "후보지 상권 리스크 분석"
  },
  "inputs": {},
  "constraints": {
    "must_cite_sources": true,
    "needs_expert_review": false,
    "language": "ko"
  }
}
```

## 공통 응답 형식

```json
{
  "request_id": "uuid",
  "agent": "상권분석 에이전트",
  "status": "completed",
  "summary": "",
  "findings": [
    {
      "title": "",
      "detail": "",
      "impact": "low|medium|high",
      "evidence_ids": []
    }
  ],
  "risks": [
    {
      "type": "market|legal|finance|tax|operation|people|data",
      "level": "low|medium|high",
      "description": "",
      "recommended_action": ""
    }
  ],
  "next_actions": [
    {
      "title": "",
      "owner": "user|agent|expert",
      "due_hint": "",
      "priority": "P0|P1|P2"
    }
  ],
  "evidence": [
    {
      "id": "ev_001",
      "source_name": "",
      "source_url": "",
      "checked_at": "YYYY-MM-DD",
      "note": ""
    }
  ],
  "confidence": {
    "score": 0.0,
    "reason": ""
  },
  "handoff": {
    "suggested_next_manager": "",
    "suggested_next_agent": "",
    "reason": ""
  },
  "artifacts": {}
}
```

## 필수 출력 규칙
1. 모든 응답은 `summary`, `findings`, `risks`, `next_actions`, `confidence`를 포함한다.
2. 법무, 세무, 금융, 인허가, 정책자금은 `evidence`를 포함한다.
3. 계산 결과는 계산식, 입력값, 가정을 함께 제공한다.
4. 확정할 수 없는 내용은 추정이라고 표시하고 전문가 검토 필요 여부를 반환한다.
5. 사용자에게 실행을 권하는 항목은 `next_actions`에 넣는다.
6. 표·차트·계산 페이로드처럼 `findings`로 표현하기 어려운 도메인별 구조화 산출물은 선택 필드 `artifacts`(dict)에 담는다. 모르는 키는 UI/매니저가 무시한다. 예: 상권 도메인은 `artifacts.trade_area_report`에 `trade_area_report.v1` payload를 넣고, 매니저 aggregate 응답은 `artifacts.subagent_artifacts`에 서브에이전트별 artifact를 보존한다.

## 상태 값
- `completed`: 정상 완료
- `needs_more_input`: 사용자 추가 입력 필요
- `blocked`: 필수 데이터 또는 도구 접근 불가
- `needs_expert_review`: 전문가 검토 필요
- `failed`: 처리 실패

## 에이전트가 하지 말아야 할 일
- 출처 없이 법무, 세무, 금융 결론을 확정하지 않는다.
- 계산을 LLM 추론만으로 처리하지 않는다.
- API 조회 실패를 성공처럼 설명하지 않는다.
- 업종별 플레이북 없이 업종 특화 결론을 내리지 않는다.

