import json
import logging
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.config import LLMProfile, get_llm_profile, settings
from app.core.runtime_logs import push_run_log


# stdout(콘솔)에도 LLM 호출 단계별 디테일 로그를 찍어 디버깅을 돕는다.
# 본 logger의 메시지는 install_global_logging_handler에 의해 자동으로
# runtime_logs로도 라우팅되어 프런트 "실행 로그" drawer / 일자별 .log 파일에도 보존된다.
logger = logging.getLogger(__name__)


_PROMPT_PREVIEW_CHARS = 4000
_RESPONSE_PREVIEW_CHARS = 4000


def _mask_api_key(api_key: str | None) -> str:
    """API 키를 안전하게 표시: 길이 + 첫 4자만. 비어있으면 명시적으로 표시."""
    if not api_key:
        return "(empty)"
    return f"len={len(api_key)} prefix={api_key[:4]}..."

# Phase 6 LLM 필수 정책 (2026-05-09 결정):
# - 일시적 장애(5xx, 연결 오류, 타임아웃)는 재시도해 견고성을 높인다.
# - 재시도 모두 실패하면 LLMUnavailableError를 던져 호출자(오케스트레이터)가
#   사용자에게 정중하게 알리고 서비스를 중단할 수 있도록 한다.
# - 본 모듈의 complete()는 동기 함수이므로 time.sleep 사용에 문제 없다.
#   향후 httpx.AsyncClient 등 비동기 전환 시 asyncio.sleep로 교체 필요.
_LLM_MAX_ATTEMPTS: int = 3
_LLM_RETRY_INTERVAL_SECONDS: int = 5


def _truncate(text: str, limit: int) -> dict[str, object]:
    if len(text) <= limit:
        return {"length": len(text), "text": text}
    return {
        "length": len(text),
        "text": text[:limit],
        "truncated": True,
        "preview_chars": limit,
    }


@dataclass(frozen=True)
class LLMResult:
    content: str
    model: str
    provider: str


class LLMClientError(RuntimeError):
    """LLM 호출 실패의 일반 베이스 예외.

    재시도해도 의미 없는 영속 실패(HTTP 4xx, JSON 파싱 실패, 응답 형식 이상)에
    던진다. 호출자는 본 예외를 사용자에게 그대로 노출하지 않는다.
    """


class LLMUnavailableError(LLMClientError):
    """LLM 서버 일시 장애가 재시도 후에도 해소되지 않았을 때 던지는 예외.

    호출자(오케스트레이터)는 본 예외를 캐치해 사용자에게 정중하게 알리고
    서비스 흐름을 중단해야 한다. 자동 fallback 진행 금지.
    """


class _RetriableLLMError(RuntimeError):
    """내부 신호용. 재시도 가능한 일시적 장애를 표현한다 (모듈 외부 노출 X)."""


class LLMClient:
    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        provider: str | None = None,
    ) -> LLMResult:
        profile: LLMProfile = get_llm_profile(provider)
        # ── DEBUG: 사전 검증 단계 디테일 로그 ────────────────────────────────
        # 콘솔과 runtime_logs 둘 다에 찍어 디버깅을 쉽게 한다.
        # API 키는 길이/첫 4자만 노출(`_mask_api_key`)해 누출 방지.
        logger.info(
            "[LLM Client] complete 호출: requested_provider=%r resolved_profile="
            "provider=%s base_url=%s model=%s api_key=%s",
            provider,
            profile.provider,
            profile.base_url or "(empty)",
            profile.model or "(empty)",
            _mask_api_key(profile.api_key),
        )
        if not profile.base_url:
            logger.error(
                "[LLM Client] 사전 검증 실패: base_url 비어있음 (provider=%s, "
                "OPENAI_BASE_URL/OLLAMA_BASE_URL 환경변수 또는 settings 확인 필요)",
                profile.provider,
            )
            raise LLMClientError(
                f"[LLM Client] base_url이 비어 있습니다: provider={profile.provider}"
            )
        if profile.provider == "openai" and not profile.api_key:
            logger.error(
                "[LLM Client] 사전 검증 실패: OPENAI_API_KEY 미설정. "
                "확인 사항: (1) .env 파일이 _PROJECT_ROOT에 있는가, (2) OPENAI_API_KEY=sk-... "
                "줄이 있는가, (3) uvicorn 시작 시 환경변수가 로드됐는가."
            )
            raise LLMClientError(
                "[LLM Client] OPENAI_API_KEY가 설정되어 있지 않습니다."
            )

        url = profile.base_url.rstrip("/") + "/chat/completions"
        headers = {"Content-Type": "application/json"}
        if profile.api_key:
            headers["Authorization"] = f"Bearer {profile.api_key}"

        payload = {
            "model": profile.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
        }

        push_run_log(
            source="llm_client",
            message=f"LLM 요청 시작: provider={profile.provider} model={profile.model}",
            category="llm_request",
            level="info",
            payload={
                "provider": profile.provider,
                "model": profile.model,
                "base_url": profile.base_url,
                "system_prompt": _truncate(system_prompt, _PROMPT_PREVIEW_CHARS),
                "user_prompt": _truncate(user_prompt, _PROMPT_PREVIEW_CHARS),
                "temperature": payload["temperature"],
                "max_attempts": _LLM_MAX_ATTEMPTS,
            },
        )

        last_reason: str | None = None
        for attempt in range(1, _LLM_MAX_ATTEMPTS + 1):
            try:
                return self._call_once(
                    url=url,
                    headers=headers,
                    payload=payload,
                    profile=profile,
                    attempt=attempt,
                )
            except _RetriableLLMError as exc:
                last_reason = str(exc)
                if attempt >= _LLM_MAX_ATTEMPTS:
                    logger.error(
                        "[LLM Client] 재시도 모두 실패: attempts=%d, last_reason=%s",
                        attempt,
                        last_reason,
                    )
                    push_run_log(
                        source="llm_client",
                        message=(
                            f"LLM 재시도 모두 실패: attempts={attempt}, "
                            f"last_reason={last_reason}"
                        ),
                        category="llm_response",
                        level="error",
                        payload={
                            "provider": profile.provider,
                            "attempts": attempt,
                            "last_reason": last_reason,
                        },
                    )
                    raise LLMUnavailableError(
                        f"[LLM Client] LLM 서버 연결 실패: "
                        f"attempts={attempt}, last_reason={last_reason}"
                    ) from exc
                push_run_log(
                    source="llm_client",
                    message=(
                        f"LLM 일시 장애 — 재시도 예약: "
                        f"attempt={attempt}/{_LLM_MAX_ATTEMPTS}, "
                        f"sleep={_LLM_RETRY_INTERVAL_SECONDS}s, reason={last_reason}"
                    ),
                    category="llm_response",
                    level="warning",
                    payload={
                        "provider": profile.provider,
                        "attempt": attempt,
                        "max_attempts": _LLM_MAX_ATTEMPTS,
                        "sleep_seconds": _LLM_RETRY_INTERVAL_SECONDS,
                        "reason": last_reason,
                    },
                )
                time.sleep(_LLM_RETRY_INTERVAL_SECONDS)

        # 루프는 return 또는 raise로 종료되어 여기 도달 X. 안전망.
        raise LLMUnavailableError(
            f"[LLM Client] LLM 호출 실패 (예상 외 종료): last_reason={last_reason}"
        )

    def _call_once(
        self,
        url: str,
        headers: dict[str, str],
        payload: dict,
        profile: LLMProfile,
        attempt: int,
    ) -> LLMResult:
        request = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        # ── DEBUG: HTTP 호출 직전 ────────────────────────────────────────────
        logger.info(
            "[LLM Client] HTTP POST 시도: url=%s model=%s attempt=%d/%d "
            "timeout=%ds payload_size=%d",
            url,
            profile.model,
            attempt,
            _LLM_MAX_ATTEMPTS,
            min(settings.agent_timeout_seconds, 60),
            len(json.dumps(payload)),
        )
        started_at = time.monotonic()
        try:
            with urlopen(
                request, timeout=min(settings.agent_timeout_seconds, 60)
            ) as response:
                data = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            duration_ms = int((time.monotonic() - started_at) * 1000)
            # 응답 body 일부를 읽어 진단에 활용 (OpenAI는 에러 reason JSON 반환).
            error_body = ""
            try:
                error_body = exc.read().decode("utf-8", errors="ignore")[:600]
            except Exception:  # noqa: BLE001 — body 읽기 실패해도 진단 계속.
                error_body = "(error body 읽기 실패)"
            # ── DEBUG: HTTP 에러 디테일 (콘솔 + runtime_logs) ────────────────
            logger.error(
                "[LLM Client] HTTP %d %s (provider=%s, attempt=%d/%d, duration=%dms)\n"
                "  URL: %s\n  Body: %s",
                exc.code,
                exc.reason,
                profile.provider,
                attempt,
                _LLM_MAX_ATTEMPTS,
                duration_ms,
                url,
                error_body,
            )
            push_run_log(
                source="llm_client",
                message=(
                    f"LLM HTTP 오류: {exc.code} {exc.reason} "
                    f"(attempt={attempt}, provider={profile.provider})"
                ),
                category="llm_response",
                level="error",
                duration_ms=duration_ms,
                payload={
                    "provider": profile.provider,
                    "status": exc.code,
                    "reason": str(exc.reason),
                    "url": url,
                    "model": profile.model,
                    "attempt": attempt,
                    "error_body": error_body,
                },
            )
            # 4xx는 재시도해도 의미 없음(API 키 오류·잘못된 요청 등) → 즉시 실패.
            if 400 <= exc.code < 500:
                raise LLMClientError(
                    f"[LLM Client] HTTP {exc.code} from {url} "
                    f"(provider={profile.provider}): {error_body[:200]}"
                ) from exc
            # 5xx는 일시적 서버 장애로 보고 재시도 대상.
            raise _RetriableLLMError(
                f"HTTP {exc.code} from {url}: {error_body[:200]}"
            ) from exc
        except URLError as exc:
            duration_ms = int((time.monotonic() - started_at) * 1000)
            logger.error(
                "[LLM Client] 연결 오류: %s (provider=%s, attempt=%d/%d, "
                "duration=%dms, url=%s)",
                exc.reason,
                profile.provider,
                attempt,
                _LLM_MAX_ATTEMPTS,
                duration_ms,
                url,
            )
            push_run_log(
                source="llm_client",
                message=(
                    f"LLM 연결 오류: {exc.reason} "
                    f"(attempt={attempt}, provider={profile.provider})"
                ),
                category="llm_response",
                level="error",
                duration_ms=duration_ms,
                payload={
                    "provider": profile.provider,
                    "reason": str(exc.reason),
                    "url": url,
                    "attempt": attempt,
                },
            )
            raise _RetriableLLMError(f"URLError: {exc.reason}") from exc
        except TimeoutError as exc:
            duration_ms = int((time.monotonic() - started_at) * 1000)
            logger.error(
                "[LLM Client] 타임아웃 (provider=%s, attempt=%d/%d, "
                "duration=%dms, timeout=%ds)",
                profile.provider,
                attempt,
                _LLM_MAX_ATTEMPTS,
                duration_ms,
                min(settings.agent_timeout_seconds, 60),
            )
            push_run_log(
                source="llm_client",
                message=(
                    f"LLM 타임아웃 (attempt={attempt}, provider={profile.provider})"
                ),
                category="llm_response",
                level="error",
                duration_ms=duration_ms,
                payload={"provider": profile.provider, "attempt": attempt},
            )
            raise _RetriableLLMError(f"Timeout from {url}") from exc
        except json.JSONDecodeError as exc:
            duration_ms = int((time.monotonic() - started_at) * 1000)
            logger.error(
                "[LLM Client] 응답 JSON 파싱 실패 (provider=%s, attempt=%d): %s",
                profile.provider,
                attempt,
                exc,
            )
            push_run_log(
                source="llm_client",
                message=(
                    f"LLM 응답 JSON 파싱 실패 "
                    f"(attempt={attempt}, provider={profile.provider})"
                ),
                category="llm_response",
                level="error",
                duration_ms=duration_ms,
                payload={"provider": profile.provider, "attempt": attempt},
            )
            # JSON 파싱 실패는 응답 형식 이상이므로 재시도 X.
            raise LLMClientError(
                f"[LLM Client] Invalid JSON response (provider={profile.provider})"
            ) from exc

        duration_ms = int((time.monotonic() - started_at) * 1000)
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raw_preview = json.dumps(data, ensure_ascii=False)[:600] if data else "(empty)"
            logger.error(
                "[LLM Client] 응답 형식 이상 (provider=%s, attempt=%d, duration=%dms): %s\n"
                "  raw 응답 앞 600자: %s",
                profile.provider,
                attempt,
                duration_ms,
                exc,
                raw_preview,
            )
            push_run_log(
                source="llm_client",
                message=f"LLM 응답 형식 이상 (provider={profile.provider})",
                category="llm_response",
                level="error",
                duration_ms=duration_ms,
                payload={"provider": profile.provider, "raw": data},
            )
            # 응답 형식 이상도 재시도해도 같은 결과 → 즉시 실패.
            raise LLMClientError(
                f"[LLM Client] Unexpected chat completion response shape "
                f"(provider={profile.provider})"
            ) from exc

        usage = data.get("usage", {}) if isinstance(data, dict) else {}
        push_run_log(
            source="llm_client",
            message=f"LLM 응답 수신: provider={profile.provider} model={profile.model}",
            category="llm_response",
            level="success",
            duration_ms=duration_ms,
            payload={
                "provider": profile.provider,
                "model": profile.model,
                "content": _truncate(content, _RESPONSE_PREVIEW_CHARS),
                "usage": usage,
                "attempt": attempt,
            },
        )

        return LLMResult(content=content, model=profile.model, provider=profile.provider)


llm_client = LLMClient()
