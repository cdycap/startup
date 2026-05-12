const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "/api";

// Phase 6 LLM 필수 정책 (2026-05-09):
// - HTTP 503 응답은 LLM 영구 장애 신호 → LLMUnavailableApiError로 변환.
// - 200 OK 응답이라도 body.status === "llm_unavailable"이면 동일 에러로 변환
//   (오케스트레이션 엔진은 자체 캐치 후 200 + status 필드로 알림).
export class LLMUnavailableApiError extends Error {
  readonly userMessage: string;
  readonly retryAfterSeconds: number;

  constructor(userMessage: string, retryAfterSeconds: number) {
    super(userMessage);
    this.name = "LLMUnavailableApiError";
    this.userMessage = userMessage;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

const DEFAULT_LLM_UNAVAILABLE_MESSAGE =
  "현재 LLM 서버에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.";

async function _interpretResponse<T>(response: Response, method: string, path: string): Promise<T> {
  if (response.status === 503) {
    let userMessage = DEFAULT_LLM_UNAVAILABLE_MESSAGE;
    try {
      const body = await response.json();
      if (typeof body?.message === "string" && body.message.trim()) {
        userMessage = body.message;
      }
    } catch {
      // JSON 파싱 실패해도 기본 메시지 사용.
    }
    const retryAfter = Number(response.headers.get("Retry-After") ?? "5");
    throw new LLMUnavailableApiError(
      userMessage,
      Number.isFinite(retryAfter) ? retryAfter : 5,
    );
  }
  if (!response.ok) {
    throw new Error(`${method} ${path} failed: ${response.status}`);
  }
  const body = (await response.json()) as T & { status?: string; final_summary?: string };
  if (body && (body as { status?: string }).status === "llm_unavailable") {
    const userMessage =
      (body as { final_summary?: string }).final_summary ||
      DEFAULT_LLM_UNAVAILABLE_MESSAGE;
    throw new LLMUnavailableApiError(userMessage, 5);
  }
  return body as T;
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`);
  return _interpretResponse<T>(response, "GET", path);
}

export async function apiPost<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return _interpretResponse<T>(response, "POST", path);
}

