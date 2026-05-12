import {
  Activity,
  Bot,
  CheckCircle2,
  ChevronDown,
  EyeOff,
  GitBranch,
  ListChecks,
  Loader2,
  MessageSquareText,
  PanelLeftClose,
  PanelRightClose,
  Play,
  RefreshCw,
  SendHorizontal,
  Server,
  SlidersHorizontal,
  TerminalSquare,
  TriangleAlert,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { CSSProperties, PointerEvent as ReactPointerEvent, ReactNode } from "react";

import { apiGet, apiPost, LLMUnavailableApiError } from "./api/client";
import type {
  AgentRegistry,
  AgentRunRequest,
  AgentRunResponse,
  DomainManager,
  ManagerScoreEntry,
  Subagent,
  SynthesisPayload,
  TradeAreaReport,
  TradeAreaMetric,
  AgentArtifacts,
} from "./types/agent";

interface HealthResponse {
  status: string;
  app: string;
  version: string;
}

interface SampleFields {
  business_type: string;
  stage: string;
  region: string;
  budget: number;
  target_customer: string;
  problem: string;
  use_llm: boolean;
}

interface OrchestrationTask {
  manager_id: string;
  agent_id: string;
  objective: string;
}

interface OrchestrationPlan {
  plan_id: string;
  project_id: string | null;
  business_type: string;
  active_playbooks: string[];
  selected_managers: string[];
  selected_manager_ids: string[];
  manager_selection_source?: string;
  manager_selection_notes?: string[];
  candidate_manager_ids?: string[];
  excluded_manager_ids?: string[];
  auto_included_manager_ids?: string[];
  inclusion_reasons?: Record<string, string[]>;
  user_selected_manager_ids?: string[];
  manager_scores?: ManagerScoreEntry[];
  manager_routing?: Record<string, unknown>;
  requires_input?: boolean;
  missing_required_fields?: string[];
  required_input_message?: string;
  tasks: OrchestrationTask[];
}

type OrchestrationMode = "idle" | "planning" | "review" | "executing" | "completed";

type OrchestrationExecutionStatus = "planned" | "running" | "completed" | "skipped" | "failed" | "not_implemented";
// 백엔드 OrchestrationRunStep.execution_status와 1:1 매칭되는 별칭.
type StepExecutionStatus = OrchestrationExecutionStatus;

interface OrchestrationRunLog {
  source: string;
  message: string;
  level: LogLevel;
  category?: LogCategory;
  payload?: unknown;
  duration_ms?: number;
  timestamp?: string;
}

interface SubagentMonitor {
  agent_id: string;
  objective?: string;
  reason?: string;
  implementation_status: Subagent["implementation_status"];
  in_plan: boolean;
  executed: boolean;
  has_artifact: boolean;
  finding_count: number;
  note?: string;
}

interface OrchestrationRunStep {
  order: number;
  manager_id: string;
  objective: string;
  reason: string;
  implementation_status: Subagent["implementation_status"];
  execution_status: OrchestrationExecutionStatus;
  result: AgentRunResponse | null;
  error: string | null;
  subagent_monitors: SubagentMonitor[];
}

interface MissingInput {
  field: string;
  question: string;
  category: string;
  type: "str" | "int" | "bool" | "float" | "list" | "choice";
  options: string[] | null;
  importance: "required" | "recommended" | "optional";
  fallback_value: unknown;
  example: string | null;
  why_needed: string | null;
  confidence_drop_without: number;
  manager_id: string | null;
}

interface MissingInputGroup {
  category: string;
  priority: "required" | "recommended" | "optional";
  fields: MissingInput[];
}

interface ManagerInputGroup {
  manager_id: string;
  manager_name: string;
  fields: MissingInput[];
  required_count: number;
  recommended_count: number;
  optional_count: number;
}

interface AggregatedMissingInputs {
  groups: MissingInputGroup[];
  manager_groups: ManagerInputGroup[];
  total_count: number;
  required_count: number;
  recommended_count: number;
  optional_count: number;
  completion_estimate: number;
}

// Phase 3 Conversational Adaptive Input
type UserIntent = "answer" | "skip_one" | "skip_all" | "add_info" | "unclear";

interface NextTurn {
  question: string;
  target_field: string;
  round: number;
  max_rounds: number;
  is_terminal: boolean;
}

interface OrchestrationRunResponse {
  run_id: string;
  project_id: string | null;
  input_analysis: {
    business_type: string;
    stage: string;
    region: string | null;
    source: string;
  };
  plan: OrchestrationPlan;
  steps: OrchestrationRunStep[];
  logs: OrchestrationRunLog[];
  final_summary: string;
  missing_inputs_aggregate: AggregatedMissingInputs | null;
  next_turn: NextTurn | null;
}

type PaneId = "left" | "center" | "right";
type DrawerId = "logs" | "manual" | null;
type FlowStatus = "idle" | "running" | "completed" | "planned" | "stub" | "blocked" | "failed" | "skipped";
type LogLevel = "info" | "success" | "warning" | "error";
type LogCategory =
  | "system"
  | "input_analyzer"
  | "manager_selection"
  | "manager_input"
  | "manager_output"
  | "subagent_input"
  | "subagent_output"
  | "llm_request"
  | "llm_response"
  | "engine"
  | "console"
  | "manual"
  | "registry"
  | "orchestrator";

interface LogEntry {
  id: string;
  time: string;
  timestampMs: number;
  source: string;
  message: string;
  level: LogLevel;
  category?: LogCategory;
  payload?: unknown;
  durationMs?: number;
  origin?: "run" | "system";
  seq?: number;
}

interface SystemLogResponse {
  logs: Array<{
    seq: number;
    ts: number;
    timestamp: string;
    source: string;
    message: string;
    level: LogLevel;
    category?: LogCategory;
    payload?: unknown;
  }>;
  last_seq: number;
  buffer_size: number;
  buffer_limit: number;
}

const defaultFields: SampleFields = {
  business_type: "cafe",
  stage: "idea",
  region: "서울 마포구",
  budget: 50000000,
  target_customer: "홍대 근처 직장인과 학생",
  problem: "빠르게 살 수 있는 품질 좋은 테이크아웃 커피 선택지가 부족함",
  use_llm: false,
};

const defaultManagerId = "market_validation";
const defaultAgentId = "market_validation_problem_discovery";
// 초기 입력은 비우고, placeholder가 예시를 자연스럽게 보여주게 한다.
const defaultChatMessage = "";

const defaultVisiblePanes: Record<PaneId, boolean> = {
  left: true,
  center: true,
  // 초기엔 상태(우측) 창을 숨겨 대화·흐름이 더 넓게 보이게 한다. 사용자는 헤더의
  // "창 상태"에서 빨간 램프를 클릭해 언제든 켤 수 있다.
  right: false,
};

// 대화 창은 드래그 최대치(560px)와 동일한 너비를 디폴트로 둔다(2026-05-10).
// 사용자가 첫 화면에서 입력 영역을 충분히 확보할 수 있게 한다.
const defaultPaneWidths = { left: 560, right: 360 };

/**
 * 사용자 원본 메시지와 추가 자연어 입력을 합쳐 백엔드로 보낼 message 1건을 만든다.
 *
 * 분석 후 입력창은 비워지지만 originalMessage는 state에 보존돼 다음 라운드에도
 * 같이 흘러간다. input_analyzer가 두 부분을 함께 보고 known dict를 채우므로
 * 사용자가 채팅으로만 보강해도 칩 응답과 동등하게 처리된다.
 */
function composeUserMessage(original: string, additional: string): string {
  const base = (original ?? "").trim();
  const extra = (additional ?? "").trim();
  if (!base) return extra;
  if (!extra) return base;
  return `${base}\n\n[추가 정보] ${extra}`;
}

const paneLabels: Record<PaneId, string> = {
  left: "대화",
  center: "흐름",
  right: "상태",
};

const flowStatusLabels: Record<FlowStatus, string> = {
  idle: "대기",
  running: "실행 중",
  completed: "완료",
  planned: "계획됨",
  stub: "골격",
  blocked: "미구현",
  failed: "실패",
  skipped: "건너뜀",
};

const implementationStatusLabels: Record<Subagent["implementation_status"], string> = {
  implemented: "구현됨",
  stub: "골격만 있음",
  not_implemented: "미구현",
};

function buildRequest(managerId: string, agentId: string, fields: SampleFields): AgentRunRequest {
  return {
    request_id: `req_${managerId}_${agentId}`,
    project_id: "project_001",
    business_type: fields.business_type,
    stage: fields.stage,
    region: fields.region,
    budget: fields.budget,
    active_playbooks: [fields.business_type],
    manager_id: managerId,
    agent_id: agentId,
    inputs: {
      target_customer: fields.target_customer,
      problem: fields.problem,
      business_type: fields.business_type,
      use_llm: fields.use_llm,
    },
    constraints: {
      must_cite_sources: false,
      needs_expert_review: false,
      language: "ko",
    },
  };
}

function makeLog(
  source: string,
  message: string,
  level: LogLevel = "info",
  options: {
    category?: LogCategory;
    payload?: unknown;
    durationMs?: number;
    origin?: "run" | "system";
    seq?: number;
    timestamp?: string;
  } = {},
): LogEntry {
  const date = options.timestamp ? new Date(options.timestamp) : new Date();
  return {
    id: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
    time: date.toLocaleTimeString("ko-KR", { hour12: false }),
    timestampMs: date.getTime(),
    source,
    message,
    level,
    category: options.category,
    payload: options.payload,
    durationMs: options.durationMs,
    origin: options.origin ?? "run",
    seq: options.seq,
  };
}

function mergeLogsByTime(current: LogEntry[], incoming: LogEntry[], limit = 500): LogEntry[] {
  const merged = [...incoming, ...current];
  merged.sort((a, b) => b.timestampMs - a.timestampMs);
  return merged.slice(0, limit);
}

function buildDefaultRequestText() {
  return JSON.stringify(buildRequest(defaultManagerId, defaultAgentId, defaultFields), null, 2);
}

function createInitialLogs() {
  return [makeLog("console", "오케스트레이션 콘솔 준비 완료", "success")];
}

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [registry, setRegistry] = useState<AgentRegistry | null>(null);
  const [selectedManagerId, setSelectedManagerId] = useState(defaultManagerId);
  const [selectedAgentId, setSelectedAgentId] = useState(defaultAgentId);
  const [fields, setFields] = useState<SampleFields>({ ...defaultFields });
  const [requestText, setRequestText] = useState(buildDefaultRequestText);
  const [result, setResult] = useState<AgentRunResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [chatMessage, setChatMessage] = useState(defaultChatMessage);
  // 분석 시점의 사용자 원본 메시지(입력창 비운 뒤에도 보존). 이후 라운드에서
  // 추가 자연어 입력이 들어오면 합쳐서 백엔드에 보낸다.
  const [originalMessage, setOriginalMessage] = useState("");
  // 분석 후 사용자가 추가로 보낸 자연어 메시지 누적 — UI 채팅 history 보존용.
  // 백엔드 호출은 composeUserMessage(originalMessage, chatMessage)로 마지막 입력만 합치고,
  // 본 배열은 채팅창 거품으로 시각 기록을 유지하기 위해 별도 보관한다.
  const [additionalMessages, setAdditionalMessages] = useState<string[]>([]);
  const [plan, setPlan] = useState<OrchestrationPlan | null>(null);
  const [orchestrationSteps, setOrchestrationSteps] = useState<OrchestrationRunStep[]>([]);
  const [missingInputsAggregate, setMissingInputsAggregate] = useState<AggregatedMissingInputs | null>(null);
  // 2026-05-11: 입력 탭의 "공통 사업 정보" 영역에서 분석 결과를 보여주기 위해 별도 보관.
  const [inputAnalysis, setInputAnalysis] = useState<Record<string, unknown> | null>(null);
  const [followupAnswers, setFollowupAnswers] = useState<Record<string, unknown>>({});
  // Phase 3 Conversational Adaptive Input
  // followupMode: "chat"=시스템 메시지(모드 A), "card"=FollowupPanel(모드 B). 기본 chat.
  const [followupMode, setFollowupMode] = useState<"chat" | "card">("chat");
  const [currentNextTurn, setCurrentNextTurn] = useState<NextTurn | null>(null);
  const [conversationRound, setConversationRound] = useState<number>(0);
  const [lastUserIntent, setLastUserIntent] = useState<UserIntent | null>(null);
  // Phase 6 LLM 필수 정책 (2026-05-09):
  // - llmUnavailableMessage: 503 또는 status="llm_unavailable" 수신 시 화면 상단 배너에 노출.
  // - lastFailedAction: 사용자가 "다시 시도" 버튼을 누르면 실행할 마지막 작업 콜백.
  const [llmUnavailableMessage, setLlmUnavailableMessage] = useState<string | null>(null);
  const [lastFailedAction, setLastFailedAction] = useState<(() => Promise<void>) | null>(null);
  const [isOrchestrating, setIsOrchestrating] = useState(false);
  const [orchestrationMode, setOrchestrationMode] = useState<OrchestrationMode>("idle");
  const [selectionDraft, setSelectionDraft] = useState<string[]>([]);
  const [llmProvider, setLlmProvider] = useState<"openai" | "ollama">("openai");
  const [systemLogSeq, setSystemLogSeq] = useState(0);
  const [centerTab, setCenterTab] = useState<"input" | "flow" | "results">("flow");
  const [resultManagerId, setResultManagerId] = useState<string | null>(null);
  const [resultAgentId, setResultAgentId] = useState<string | null>(null);
  const [activeAgentId, setActiveAgentId] = useState<string | null>(null);
  const [openDrawer, setOpenDrawer] = useState<DrawerId>(null);
  const [visiblePanes, setVisiblePanes] = useState<Record<PaneId, boolean>>({ ...defaultVisiblePanes });
  const [paneWidths, setPaneWidths] = useState({ ...defaultPaneWidths });
  const [logs, setLogs] = useState<LogEntry[]>(createInitialLogs);

  const managers = registry?.domain_managers ?? [];
  const allSubagents = registry?.subagents ?? [];
  const subagents = useMemo(
    () => allSubagents.filter((agent) => agent.manager_id === selectedManagerId),
    [allSubagents, selectedManagerId],
  );
  const selectedManager = managers.find((manager) => manager.id === selectedManagerId);
  const selectedAgent = subagents.find((agent) => agent.id === selectedAgentId);
  const statusCounts = useMemo(() => countStatuses(allSubagents), [allSubagents]);
  const visiblePaneIds = (Object.keys(visiblePanes) as PaneId[]).filter((paneId) => visiblePanes[paneId]);

  function appendLog(source: string, message: string, level: LogLevel = "info") {
    setLogs((current) => [makeLog(source, message, level), ...current].slice(0, 200));
  }

  function resetConsoleState() {
    setSelectedManagerId(defaultManagerId);
    setSelectedAgentId(defaultAgentId);
    setFields({ ...defaultFields });
    setRequestText(buildDefaultRequestText());
    setResult(null);
    setError(null);
    setIsLoading(false);
    setChatMessage(defaultChatMessage);
    setOriginalMessage("");
    setAdditionalMessages([]);
    setPlan(null);
    setOrchestrationSteps([]);
    setMissingInputsAggregate(null);
    setInputAnalysis(null);
    setFollowupAnswers({});
    setFollowupMode("chat");
    setCurrentNextTurn(null);
    setConversationRound(0);
    setLastUserIntent(null);
    setLlmUnavailableMessage(null);
    setLastFailedAction(null);
    setIsOrchestrating(false);
    setOrchestrationMode("idle");
    setSelectionDraft([]);
    setLlmProvider("openai");
    setCenterTab("flow");
    setResultManagerId(null);
    setResultAgentId(null);
    setActiveAgentId(null);
    setOpenDrawer(null);
    setVisiblePanes({ ...defaultVisiblePanes });
    setPaneWidths({ ...defaultPaneWidths });
    setLogs([makeLog("console", "콘솔을 초기 상태로 리셋했습니다.", "success")]);
  }

  async function loadOverview() {
    setError(null);
    try {
      const [healthData, registryData] = await Promise.all([
        apiGet<HealthResponse>("/health"),
        apiGet<AgentRegistry>("/agents/registry"),
      ]);
      setHealth(healthData);
      setRegistry(registryData);
      appendLog("registry", `레지스트리 로드 완료: 매니저 ${registryData.domain_managers.length}개, 서브에이전트 ${registryData.subagents.length}개`, "success");
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : "백엔드 연결 상태를 확인할 수 없습니다.";
      setError(message);
      appendLog("registry", message, "error");
    }
  }

  function updateRequest(nextManagerId = selectedManagerId, nextAgentId = selectedAgentId, nextFields = fields) {
    setRequestText(JSON.stringify(buildRequest(nextManagerId, nextAgentId, nextFields), null, 2));
  }

  function changeManager(managerId: string) {
    const nextAgentId = registry?.subagents.find((agent) => agent.manager_id === managerId)?.id ?? "";
    setSelectedManagerId(managerId);
    setSelectedAgentId(nextAgentId);
    updateRequest(managerId, nextAgentId, fields);
    setResult(null);
  }

  function changeAgent(agentId: string) {
    setSelectedAgentId(agentId);
    updateRequest(selectedManagerId, agentId, fields);
    setResult(null);
  }

  function changeField<K extends keyof SampleFields>(key: K, value: SampleFields[K]) {
    const nextFields = { ...fields, [key]: value };
    setFields(nextFields);
    updateRequest(selectedManagerId, selectedAgentId, nextFields);
  }

  async function runAgent() {
    setIsLoading(true);
    setError(null);
    setResult(null);
    try {
      const parsedRequest = JSON.parse(requestText) as AgentRunRequest;
      setActiveAgentId(parsedRequest.agent_id);
      appendLog("manual", `${parsedRequest.agent_id} 실행 요청`, "info");
      const response = await apiPost<AgentRunResponse>("/agents/run", parsedRequest);
      setResult(response);
      appendLog("manual", `${response.agent} 실행 완료`, "success");
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : "에이전트 실행에 실패했습니다.";
      setError(message);
      appendLog("manual", message, "error");
    } finally {
      setIsLoading(false);
      setActiveAgentId(null);
    }
  }

  async function planOrchestration() {
    const trimmed = chatMessage.trim();
    if (!trimmed) {
      setError("창업 질문을 입력해주세요.");
      return;
    }
    setIsOrchestrating(true);
    setError(null);
    setPlan(null);
    setOrchestrationSteps([]);
    setMissingInputsAggregate(null);
    setInputAnalysis(null);
    setFollowupAnswers({});
    setSelectionDraft([]);
    setOrchestrationMode("planning");
    setOriginalMessage(trimmed);
    setAdditionalMessages([]);
    setCurrentNextTurn(null);
    setConversationRound(0);
    setLastUserIntent(null);
    appendLog("orchestrator", "사용자 입력 분석 시작 (실행 보류)", "info");
    try {
      const response = await apiPost<OrchestrationRunResponse>("/agents/orchestration/run", {
        project_id: "project_001",
        message: trimmed,
        context: {
          source: "console",
          use_llm_input_analysis: true,
          use_llm_manager_selection: true,
          llm_provider: llmProvider,
        },
        execute: false,
        conversation_round: 0,
        last_user_intent: null,
      });
      setPlan(response.plan);
      setOrchestrationSteps(response.steps);
      setMissingInputsAggregate(response.missing_inputs_aggregate);
      setInputAnalysis(response.input_analysis as unknown as Record<string, unknown>);
      setCurrentNextTurn(response.next_turn);
      if (response.next_turn) {
        setConversationRound(response.next_turn.round);
      }
      prependRunLogs(response.logs);
      if (response.plan.requires_input) {
        setOrchestrationMode("idle");
        appendLog(
          "orchestrator",
          response.plan.required_input_message ?? "추가 입력이 필요합니다.",
          "warning",
        );
        return;
      }
      setSelectionDraft(response.plan.selected_manager_ids ?? []);
      setOrchestrationMode("review");
      // 분석 후 입력창을 비우고 매니저별 필요 항목을 보여주는 "입력" 탭으로 이동.
      // 2026-05-11: 결과 탭 대신 입력 탭이 기본. 사용자는 매니저별 sub-tab에서
      // 부족분을 채운 뒤 "응답하고 다시 분석"을 누를 수 있다.
      // 부족분이 0이면 흐름 탭 유지(이미 흐름이 활성).
      setChatMessage("");
      if (response.missing_inputs_aggregate && response.missing_inputs_aggregate.total_count > 0) {
        setCenterTab("input");
      }
      appendLog(
        "orchestrator",
        `매니저 선택 후보 ${response.plan.selected_manager_ids.length}개 검토 대기`,
        "success",
      );
    } catch (caught) {
      if (caught instanceof LLMUnavailableApiError) {
        setLlmUnavailableMessage(caught.userMessage);
        setLastFailedAction(() => () => planOrchestration());
        setOrchestrationMode("idle");
        appendLog("orchestrator", caught.userMessage, "warning");
      } else {
        const message = caught instanceof Error ? caught.message : "오케스트레이션 분석에 실패했습니다.";
        setError(message);
        setOrchestrationMode("idle");
        appendLog("orchestrator", message, "error");
      }
    } finally {
      setIsOrchestrating(false);
    }
  }

  async function executeOrchestration() {
    if (selectionDraft.length === 0) {
      setError("실행할 매니저를 1개 이상 선택해주세요.");
      return;
    }
    setIsOrchestrating(true);
    setError(null);
    setOrchestrationMode("executing");
    appendLog(
      "orchestrator",
      `선택한 매니저 ${selectionDraft.length}개로 실행 시작`,
      "info",
    );
    try {
      const composedMessage = composeUserMessage(originalMessage, chatMessage);
      const response = await apiPost<OrchestrationRunResponse>("/agents/orchestration/run", {
        project_id: "project_001",
        message: composedMessage,
        context: {
          source: "console",
          use_llm_input_analysis: true,
          use_llm_manager_selection: true,
          llm_provider: llmProvider,
        },
        execute: true,
        manager_id_overrides: selectionDraft,
        conversation_round: conversationRound,
        last_user_intent: lastUserIntent,
      });
      setPlan(response.plan);
      setOrchestrationSteps(response.steps);
      setMissingInputsAggregate(response.missing_inputs_aggregate);
      setInputAnalysis(response.input_analysis as unknown as Record<string, unknown>);
      setCurrentNextTurn(response.next_turn);
      if (response.next_turn) {
        setConversationRound(response.next_turn.round);
      }
      prependRunLogs(response.logs);
      setOrchestrationMode("completed");
      setCenterTab("results");
      // 추가 자연어 입력은 채팅 history에 보존하고 입력창은 비움.
      const trimmedExtra = chatMessage.trim();
      if (trimmedExtra) {
        setAdditionalMessages((prev) => [...prev, trimmedExtra]);
        setChatMessage("");
      }
      appendLog(
        "orchestrator",
        `오케스트레이션 실행 완료: ${response.final_summary}`,
        "success",
      );
    } catch (caught) {
      if (caught instanceof LLMUnavailableApiError) {
        setLlmUnavailableMessage(caught.userMessage);
        setLastFailedAction(() => () => executeOrchestration());
        setOrchestrationMode("review");
        appendLog("orchestrator", caught.userMessage, "warning");
      } else {
        const message = caught instanceof Error ? caught.message : "오케스트레이션 실행에 실패했습니다.";
        setError(message);
        setOrchestrationMode("review");
        appendLog("orchestrator", message, "error");
      }
    } finally {
      setIsOrchestrating(false);
    }
  }

  function toggleManagerSelection(managerId: string) {
    setSelectionDraft((current) =>
      current.includes(managerId)
        ? current.filter((id) => id !== managerId)
        : [...current, managerId],
    );
  }

  function handleFollowupAnswer(field: string, value: unknown) {
    setFollowupAnswers((prev) => {
      // null 또는 빈 값으로 설정하면 키 자체 제거
      if (value === null || value === undefined || value === "") {
        const next = { ...prev };
        delete next[field];
        return next;
      }
      if (Array.isArray(value) && value.length === 0) {
        const next = { ...prev };
        delete next[field];
        return next;
      }
      return { ...prev, [field]: value };
    });
  }

  // 2026-05-11: 수집 모드 — 매니저 미실행, 부족분만 갱신.
  // 사용자가 답변을 추가하면 백엔드가 카탈로그 + 답변으로 부족분 재계산.
  // 비용 절감(매니저 LLM 호출 X) + 수집과 분석 단계 분리.
  async function refineMissingInputs() {
    const additional = chatMessage.trim();
    if (Object.keys(followupAnswers).length === 0 && !additional) {
      setError(
        "답한 항목이 없습니다. 카드에 답하거나 채팅창에 자연어로 추가 정보를 적어주세요.",
      );
      return;
    }
    setIsOrchestrating(true);
    setError(null);
    appendLog(
      "orchestrator",
      `답변 ${Object.keys(followupAnswers).length}개 반영해 부족분 갱신(매니저 미실행)`,
      "info",
    );
    try {
      const composedMessage = composeUserMessage(originalMessage, chatMessage);
      const response = await apiPost<OrchestrationRunResponse>("/agents/orchestration/run", {
        project_id: "project_001",
        message: composedMessage,
        context: {
          source: "console",
          use_llm_input_analysis: true,
          use_llm_manager_selection: true,
          llm_provider: llmProvider,
          ...followupAnswers,
        },
        execute: false, // ← 매니저 실행 X, 부족분만 갱신
        manager_id_overrides: selectionDraft,
      });
      setPlan(response.plan);
      setOrchestrationSteps(response.steps);
      setMissingInputsAggregate(response.missing_inputs_aggregate);
      setInputAnalysis(response.input_analysis as unknown as Record<string, unknown>);
      prependRunLogs(response.logs);
      if (additional) {
        setAdditionalMessages((prev) => [...prev, additional]);
        setChatMessage("");
      }
      appendLog(
        "orchestrator",
        `부족분 갱신 완료: 잔여 ${response.missing_inputs_aggregate?.total_count ?? 0}개`,
        "success",
      );
    } catch (caught) {
      if (caught instanceof LLMUnavailableApiError) {
        setLlmUnavailableMessage(caught.userMessage);
        setLastFailedAction(() => () => refineMissingInputs());
        appendLog("orchestrator", caught.userMessage, "warning");
      } else {
        const message = caught instanceof Error ? caught.message : "부족분 갱신에 실패했습니다.";
        setError(message);
        appendLog("orchestrator", message, "error");
      }
    } finally {
      setIsOrchestrating(false);
    }
  }

  async function submitFollowupAnswers() {
    const additional = chatMessage.trim();
    if (Object.keys(followupAnswers).length === 0 && !additional) {
      setError(
        "답한 항목이 없습니다. 칩을 클릭하거나 채팅창에 자연어로 추가 정보를 적어주세요. 그냥 결과를 보려면 '그냥 진행'을 누르세요.",
      );
      return;
    }
    setIsOrchestrating(true);
    setError(null);
    setOrchestrationMode("executing");
    const summary = [
      Object.keys(followupAnswers).length > 0
        ? `칩 ${Object.keys(followupAnswers).length}개`
        : null,
      additional ? "채팅 자연어" : null,
    ]
      .filter(Boolean)
      .join(" + ");
    appendLog(
      "orchestrator",
      `추가 응답(${summary}) 반영해 재분석`,
      "info",
    );
    try {
      const composedMessage = composeUserMessage(originalMessage, chatMessage);
      const response = await apiPost<OrchestrationRunResponse>("/agents/orchestration/run", {
        project_id: "project_001",
        message: composedMessage,
        context: {
          source: "console",
          use_llm_input_analysis: true,
          use_llm_manager_selection: true,
          llm_provider: llmProvider,
          ...followupAnswers,
        },
        execute: true,
        manager_id_overrides: selectionDraft,
        conversation_round: conversationRound,
        last_user_intent: lastUserIntent,
      });
      setPlan(response.plan);
      setOrchestrationSteps(response.steps);
      setMissingInputsAggregate(response.missing_inputs_aggregate);
      setInputAnalysis(response.input_analysis as unknown as Record<string, unknown>);
      setCurrentNextTurn(response.next_turn);
      if (response.next_turn) {
        setConversationRound(response.next_turn.round);
      }
      prependRunLogs(response.logs);
      setOrchestrationMode("completed");
      // 추가 자연어 입력은 채팅 history에 보존하고 입력창만 비움.
      if (additional) {
        setAdditionalMessages((prev) => [...prev, additional]);
        setChatMessage("");
      }
      appendLog(
        "orchestrator",
        `추가 응답 반영 완료: ${response.final_summary}`,
        "success",
      );
    } catch (caught) {
      if (caught instanceof LLMUnavailableApiError) {
        setLlmUnavailableMessage(caught.userMessage);
        setLastFailedAction(() => () => submitFollowupAnswers());
        setOrchestrationMode("completed");
        appendLog("orchestrator", caught.userMessage, "warning");
        setIsOrchestrating(false);
        return;
      }
      const message = caught instanceof Error ? caught.message : "재분석에 실패했습니다.";
      setError(message);
      setOrchestrationMode("completed");
      appendLog("orchestrator", message, "error");
    } finally {
      setIsOrchestrating(false);
    }
  }

  function skipFollowup() {
    setMissingInputsAggregate(null);
    setCurrentNextTurn(null);
    appendLog(
      "orchestrator",
      "추가 정보 입력을 건너뛰고 현재 결과로 진행",
      "info",
    );
  }

  // Phase 3 멀티턴 — 사용자가 채팅창에 답변 입력 시 호출.
  // 키워드만 가볍게 매칭해 last_user_intent를 추측(skip_all 키워드면 즉시 종료).
  // 정확한 분류는 백엔드 intent_classifier가 한다.
  function detectClientIntent(message: string): UserIntent {
    const trimmed = message.trim().toLowerCase();
    if (!trimmed) return "unclear";
    const skipAllKeywords = ["그만 묻", "그만하고", "더 묻지", "묻지 말고 진행", "그만 묻고"];
    if (skipAllKeywords.some((kw) => trimmed.includes(kw))) {
      return "skip_all";
    }
    return "answer";
  }

  async function sendConversationAnswer() {
    const trimmed = chatMessage.trim();
    if (!trimmed) {
      setError("답변을 입력해주세요.");
      return;
    }
    const intent = detectClientIntent(trimmed);
    setLastUserIntent(intent);
    setIsOrchestrating(true);
    setError(null);
    setOrchestrationMode("executing");
    appendLog(
      "orchestrator",
      `라운드 ${conversationRound} 답변 전송 (intent=${intent})`,
      "info",
    );
    try {
      const composedMessage = composeUserMessage(originalMessage, chatMessage);
      const response = await apiPost<OrchestrationRunResponse>("/agents/orchestration/run", {
        project_id: "project_001",
        message: composedMessage,
        context: {
          source: "console",
          use_llm_input_analysis: true,
          use_llm_manager_selection: true,
          llm_provider: llmProvider,
        },
        execute: true,
        manager_id_overrides:
          selectionDraft.length > 0 ? selectionDraft : undefined,
        conversation_round: conversationRound,
        last_user_intent: intent,
      });
      setPlan(response.plan);
      setOrchestrationSteps(response.steps);
      setMissingInputsAggregate(response.missing_inputs_aggregate);
      setInputAnalysis(response.input_analysis as unknown as Record<string, unknown>);
      setCurrentNextTurn(response.next_turn);
      if (response.next_turn) {
        setConversationRound(response.next_turn.round);
      }
      prependRunLogs(response.logs);
      setOrchestrationMode("completed");
      setAdditionalMessages((prev) => [...prev, trimmed]);
      setChatMessage("");
      // 멀티턴 종료(next_turn=null) 시 자동 결과 탭 이동.
      if (!response.next_turn) {
        setCenterTab("results");
      }
      appendLog(
        "orchestrator",
        response.next_turn
          ? `다음 라운드 질문 수신 (라운드 ${response.next_turn.round}/${response.next_turn.max_rounds})`
          : "추가 질문 종료. 분석 결과를 정리합니다.",
        "success",
      );
    } catch (caught) {
      if (caught instanceof LLMUnavailableApiError) {
        setLlmUnavailableMessage(caught.userMessage);
        setLastFailedAction(() => () => sendConversationAnswer());
        setOrchestrationMode("completed");
        appendLog("orchestrator", caught.userMessage, "warning");
      } else {
        const message = caught instanceof Error ? caught.message : "답변 전송에 실패했습니다.";
        setError(message);
        setOrchestrationMode("completed");
        appendLog("orchestrator", message, "error");
      }
    } finally {
      setIsOrchestrating(false);
    }
  }

  function skipCurrentTurn() {
    if (!currentNextTurn) return;
    setLastUserIntent("skip_one");
    appendLog("orchestrator", `라운드 ${conversationRound} 항목 건너뜀`, "info");
    // skip_one은 다음 호출에 포함되어 백엔드가 처리. 여기선 표시만.
  }

  function endConversation() {
    setLastUserIntent("skip_all");
    setCurrentNextTurn(null);
    appendLog("orchestrator", "사용자가 추가 질문 종료를 요청했습니다.", "info");
    setCenterTab("results");
  }

  // Phase 6 LLM 필수 정책 — "다시 시도" 버튼 클릭 시 마지막 실패 작업 재실행.
  async function retryLastFailedAction(): Promise<void> {
    if (!lastFailedAction) {
      setLlmUnavailableMessage(null);
      return;
    }
    setLlmUnavailableMessage(null);
    appendLog("orchestrator", "LLM 연결을 다시 시도합니다.", "info");
    await lastFailedAction();
  }

  function dismissLlmUnavailableBanner() {
    setLlmUnavailableMessage(null);
    setLastFailedAction(null);
  }

  function jumpToResults(managerId: string, agentId?: string | null) {
    setCenterTab("results");
    setResultManagerId(managerId);
    if (agentId) {
      setResultAgentId(agentId);
    }
  }

  useEffect(() => {
    if (orchestrationMode !== "completed") return;
    const completedSteps = orchestrationSteps.filter(
      (step) => step.execution_status === "completed",
    );
    if (completedSteps.length === 0) return;
    const firstCompleted = completedSteps[0];
    setResultManagerId((current) => current ?? firstCompleted.manager_id);
    // 2026-05-08 P1에서 OrchestrationRunStep.agent_id 제거됨. 매니저 단위 step만
    // 유지하므로 첫 서브에이전트 모니터의 agent_id를 사용한다(없으면 null 유지).
    const firstSubagentId =
      firstCompleted.subagent_monitors?.[0]?.agent_id ?? null;
    setResultAgentId((current) => current ?? firstSubagentId);
  }, [orchestrationMode, orchestrationSteps]);

  function prependRunLogs(runLogs: OrchestrationRunLog[]) {
    const nextLogs = runLogs.map((log) =>
      makeLog(log.source, log.message, log.level, {
        category: log.category,
        payload: log.payload,
        durationMs: log.duration_ms,
        origin: "run",
        timestamp: log.timestamp,
      }),
    );
    setLogs((current) => mergeLogsByTime(current, nextLogs));
  }

  function togglePane(paneId: PaneId) {
    setVisiblePanes((current) => {
      const next = { ...current, [paneId]: !current[paneId] };
      if (!Object.values(next).some(Boolean)) {
        return { ...next, center: true };
      }
      return next;
    });
  }

  function beginResize(target: "left" | "right", event: ReactPointerEvent<HTMLDivElement>) {
    event.preventDefault();
    const startX = event.clientX;
    const startWidth = paneWidths[target];
    const direction = target === "left" ? 1 : -1;

    function handleMove(moveEvent: PointerEvent) {
      const delta = (moveEvent.clientX - startX) * direction;
      setPaneWidths((current) => ({
        ...current,
        [target]: Math.min(560, Math.max(260, startWidth + delta)),
      }));
    }

    function handleUp() {
      window.removeEventListener("pointermove", handleMove);
      window.removeEventListener("pointerup", handleUp);
    }

    window.addEventListener("pointermove", handleMove);
    window.addEventListener("pointerup", handleUp);
  }

  useEffect(() => {
    void loadOverview();
  }, []);

  useEffect(() => {
    if (openDrawer !== "logs") return;
    let cancelled = false;
    let cursor = systemLogSeq;
    async function pull() {
      try {
        const data = await apiGet<SystemLogResponse>(
          `/logs/system?since=${cursor}&limit=200`,
        );
        if (cancelled) return;
        if (data.logs.length > 0) {
          const newEntries = data.logs.map((log) =>
            makeLog(log.source, log.message, log.level, {
              category: log.category,
              payload: log.payload,
              origin: "system",
              seq: log.seq,
              timestamp: log.timestamp,
            }),
          );
          setLogs((current) => {
            const seen = new Set(
              current
                .filter((entry) => entry.origin === "system" && entry.seq !== undefined)
                .map((entry) => entry.seq),
            );
            const filtered = newEntries.filter(
              (entry) => entry.seq === undefined || !seen.has(entry.seq),
            );
            return mergeLogsByTime(current, filtered);
          });
          cursor = data.last_seq;
          setSystemLogSeq(data.last_seq);
        } else if (data.last_seq !== cursor) {
          cursor = data.last_seq;
          setSystemLogSeq(data.last_seq);
        }
      } catch {
        // 일시적 네트워크 오류는 무시
      }
    }
    void pull();
    const id = window.setInterval(() => {
      void pull();
    }, 1500);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, [openDrawer]);  // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <main className="console-page">
      <div className="console-container">
        {/* 간소화 헤더 — 백엔드 상태 + 실행 로그 + 입력 방식 토글 + 창 상태 */}
        <header className="console-header console-header-compact">
          <div className="header-status-mini" title={health?.status ?? "/api/health"}>
            <span className={`status-dot ${health?.status === "ok" ? "is-ok" : "is-down"}`} />
            <span className="status-mini-label">
              {health ? `${health.app} ${health.version}` : "백엔드 대기"}
            </span>
          </div>
          <button
            className="header-mini-button"
            onClick={() => setOpenDrawer("logs")}
            type="button"
          >
            <TerminalSquare size={14} />
            실행 로그
          </button>
          <HeaderModeToggle
            mode={followupMode}
            onChange={(next) => {
              setFollowupMode(next);
              // 2026-05-11: "항목" 모드 클릭 시 입력 탭으로 자동 이동.
              // 사용자가 매니저별 카드 입력에 바로 접근할 수 있게 한다.
              if (next === "card" && missingInputsAggregate && missingInputsAggregate.total_count > 0) {
                setCenterTab("input");
              }
            }}
          />
          <HiddenPaneRestoreBar visiblePanes={visiblePanes} onRestore={togglePane} />
        </header>

        {llmUnavailableMessage ? (
          <div
            className="llm-unavailable-banner"
            role="alert"
            aria-live="assertive"
          >
            <TriangleAlert size={18} />
            <span className="llm-unavailable-banner-text">
              {llmUnavailableMessage}
            </span>
            <button
              className={`llm-unavailable-retry ${isOrchestrating ? "is-busy" : ""}`}
              disabled={isOrchestrating}
              onClick={() => void retryLastFailedAction()}
              type="button"
            >
              {isOrchestrating ? (
                <>
                  <Loader2 size={14} className="spin-icon" />
                  <span className="busy-label">
                    재시도 중<span className="busy-dots" aria-hidden="true">…</span>
                  </span>
                </>
              ) : (
                "다시 시도"
              )}
            </button>
            <button
              className="llm-unavailable-dismiss"
              onClick={dismissLlmUnavailableBanner}
              type="button"
              aria-label="알림 닫기"
            >
              ✕
            </button>
          </div>
        ) : null}

        {error ? (
          <div className="error-banner">
            <TriangleAlert size={18} />
            <span>{error}</span>
          </div>
        ) : null}

        <section className="orchestration-shell">
          {visiblePaneIds.map((paneId, index) => (
            <PaneFragment
              key={paneId}
              nextPaneId={visiblePaneIds[index + 1]}
              paneId={paneId}
              paneStyle={getPaneStyle(paneId, visiblePanes, paneWidths)}
              onHide={() => togglePane(paneId)}
              onResize={beginResize}
              /* 모드 토글은 메인 헤더로 이동(2026-05-10): 대화창이 닫혀 있어도
                 어디서든 모드 전환이 가능해야 두 모드(대화/항목 입력)가 같은 데이터를
                 공유한다는 멘탈 모델이 자연스러워진다. */
              headerExtra={null}
            >
              {paneId === "left" ? (
                <ChatPane
                  additionalMessages={additionalMessages}
                  chatMessage={chatMessage}
                  currentNextTurn={currentNextTurn}
                  followupMode={followupMode}
                  isOrchestrating={isOrchestrating}
                  orchestrationMode={orchestrationMode}
                  originalMessage={originalMessage}
                  plan={plan}
                  selectionDraft={selectionDraft}
                  onChange={setChatMessage}
                  onConversationSend={() => void sendConversationAnswer()}
                  onEndConversation={endConversation}
                  onExecute={() => void executeOrchestration()}
                  onModeChange={setFollowupMode}
                  onPlan={() => void planOrchestration()}
                  onSkipTurn={skipCurrentTurn}
                />
              ) : null}
              {paneId === "center" ? (
                <CenterPane
                  activeAgentId={activeAgentId}
                  centerTab={centerTab}
                  followupAnswers={followupAnswers}
                  hasAdditionalChatText={chatMessage.trim().length > 0}
                  inclusionReasons={plan?.inclusion_reasons ?? {}}
                  isManualRunning={isLoading}
                  followupMode={followupMode}
                  isOrchestrating={isOrchestrating}
                  managers={managers}
                  managerScores={plan?.manager_scores ?? []}
                  missingInputsAggregate={missingInputsAggregate}
                  inputAnalysis={inputAnalysis}
                  orchestrationMode={orchestrationMode}
                  orchestrationSteps={orchestrationSteps}
                  plan={plan}
                  resultAgentId={resultAgentId}
                  resultManagerId={resultManagerId}
                  selectedAgentId={selectedAgentId}
                  selectedManagerId={selectedManagerId}
                  selectionDraft={selectionDraft}
                  subagents={allSubagents}
                  onCenterTabChange={setCenterTab}
                  onFollowupAnswerChange={handleFollowupAnswer}
                  onFollowupRefine={() => void refineMissingInputs()}
                  onFollowupSkip={skipFollowup}
                  onFollowupSubmit={submitFollowupAnswers}
                  onJumpToResults={jumpToResults}
                  onResultAgentChange={setResultAgentId}
                  onResultManagerChange={(id) => {
                    setResultManagerId(id);
                    setResultAgentId(null);
                  }}
                  onToggleManager={toggleManagerSelection}
                />
              ) : null}
              {paneId === "right" ? (
                <AgentStatusPane
                  activeAgentId={activeAgentId}
                  isManualRunning={isLoading}
                  isOrchestrating={isOrchestrating}
                  managers={managers}
                  orchestrationSteps={orchestrationSteps}
                  plan={plan}
                  selectedAgent={selectedAgent}
                  selectedManager={selectedManager}
                  subagents={allSubagents}
                />
              ) : null}
            </PaneFragment>
          ))}
        </section>

        {openDrawer === "logs" ? (
          <Drawer isWide title="실행 로그" onClose={() => setOpenDrawer(null)}>
            <LogViewer logs={logs} />
          </Drawer>
        ) : null}

        {openDrawer === "manual" ? (
          <Drawer isWide title="수동 에이전트 테스트" onClose={() => setOpenDrawer(null)}>
            <ManualTestPanel
              fields={fields}
              isLoading={isLoading}
              managers={managers}
              requestText={requestText}
              result={result}
              selectedAgent={selectedAgent}
              selectedAgentId={selectedAgentId}
              selectedManager={selectedManager}
              selectedManagerId={selectedManagerId}
              subagents={subagents}
              onAgentChange={changeAgent}
              onFieldChange={changeField}
              onManagerChange={changeManager}
              onRequestTextChange={setRequestText}
              onRun={() => void runAgent()}
            />
          </Drawer>
        ) : null}
      </div>
    </main>
  );
}

function getPaneStyle(
  paneId: PaneId,
  visiblePanes: Record<PaneId, boolean>,
  paneWidths: { left: number; right: number },
): CSSProperties {
  if (paneId === "center") {
    return { flex: "1 1 auto", minWidth: 420 };
  }
  if (paneId === "left") {
    const isOnlyPane = !visiblePanes.center && !visiblePanes.right;
    return { flex: isOnlyPane ? "1 1 auto" : `0 0 ${paneWidths.left}px` };
  }
  const isOnlyPane = !visiblePanes.left && !visiblePanes.center;
  return { flex: isOnlyPane ? "1 1 auto" : `0 0 ${paneWidths.right}px` };
}

function PaneFragment({
  paneId,
  nextPaneId,
  paneStyle,
  children,
  onHide,
  onResize,
  headerExtra,
}: {
  paneId: PaneId;
  nextPaneId?: PaneId;
  paneStyle: CSSProperties;
  children: ReactNode;
  onHide: () => void;
  onResize: (target: "left" | "right", event: ReactPointerEvent<HTMLDivElement>) => void;
  headerExtra?: ReactNode;
}) {
  const resizeTarget = paneId === "left" ? "left" : nextPaneId === "right" ? "right" : "left";
  return (
    <>
      <section className={`console-pane pane-${paneId}`} style={paneStyle}>
        <WindowHeader paneId={paneId} onHide={onHide} extra={headerExtra} />
        {children}
      </section>
      {nextPaneId ? <div className="pane-resizer" onPointerDown={(event) => onResize(resizeTarget, event)} role="separator" /> : null}
    </>
  );
}

function WindowHeader({
  paneId,
  onHide,
  extra,
}: {
  paneId: PaneId;
  onHide: () => void;
  extra?: ReactNode;
}) {
  const icon = {
    left: <MessageSquareText size={17} />,
    center: <GitBranch size={17} />,
    right: <ListChecks size={17} />,
  }[paneId];
  return (
    <div className="window-header">
      <div className="window-title">
        {icon}
        <h2>{paneLabels[paneId]}</h2>
        {extra}
      </div>
      <button className="icon-button" onClick={onHide} title={`${paneLabels[paneId]} 숨기기`} type="button">
        <EyeOff size={16} />
      </button>
    </div>
  );
}

function LLMProviderToggle({
  current,
  disabled,
  onChange,
}: {
  current: "openai" | "ollama";
  disabled: boolean;
  onChange: (next: "openai" | "ollama") => void;
}) {
  const options: Array<{ id: "openai" | "ollama"; label: string }> = [
    { id: "openai", label: "OpenAI" },
    { id: "ollama", label: "Ollama" },
  ];
  return (
    <div className="llm-toggle-group" title="오케스트레이터·서브에이전트가 사용할 LLM provider">
      <span className="llm-toggle-label">LLM</span>
      {options.map((option) => (
        <button
          className={`toggle-button ${current === option.id ? "is-active" : ""}`}
          disabled={disabled}
          key={option.id}
          onClick={() => onChange(option.id)}
          type="button"
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

function PaneToggleGroup({
  visiblePanes,
  onToggle,
}: {
  visiblePanes: Record<PaneId, boolean>;
  onToggle: (paneId: PaneId) => void;
}) {
  return (
    <div className="pane-toggle-group">
      {(Object.keys(paneLabels) as PaneId[]).map((paneId) => (
        <button
          className={`toggle-button ${visiblePanes[paneId] ? "is-active" : ""}`}
          key={paneId}
          onClick={() => onToggle(paneId)}
          type="button"
        >
          {paneId === "left" ? <PanelLeftClose size={15} /> : null}
          {paneId === "center" ? <GitBranch size={15} /> : null}
          {paneId === "right" ? <PanelRightClose size={15} /> : null}
          {paneLabels[paneId]}
        </button>
      ))}
    </div>
  );
}

// 메인 헤더용 컴팩트 입력 방식 토글 — 어디서든 상시 노출.
// 두 모드(대화/항목)는 같은 missing_inputs/answers 데이터를 공유하므로 자유롭게
// 전환 가능하다. 모드 변경은 데이터를 보존하며 UI 표시 방식만 바꾼다.
function HeaderModeToggle({
  mode,
  onChange,
}: {
  mode: "chat" | "card";
  onChange: (mode: "chat" | "card") => void;
}) {
  return (
    <div
      className="header-mode-toggle"
      role="radiogroup"
      aria-label="입력 방식 (대화 / 항목 입력)"
    >
      <span className="header-mode-toggle-label">입력 방식</span>
      <button
        aria-pressed={mode === "chat"}
        className={`header-mode-toggle-button ${mode === "chat" ? "is-active" : ""}`}
        onClick={() => onChange("chat")}
        title="대화로 진행 — 시스템이 한 항목씩 자연어로 묻고 사용자가 답변"
        type="button"
      >
        💬 대화
      </button>
      <button
        aria-pressed={mode === "card"}
        className={`header-mode-toggle-button ${mode === "card" ? "is-active" : ""}`}
        onClick={() => onChange("card")}
        title="항목 입력 — 필요한 정보를 한 번에 카드로 받아 입력 (정확도 향상)"
        type="button"
      >
        📋 항목
      </button>
    </div>
  );
}

// 창 상태 인디케이터 — 항상 3개 패인을 표시. 보이면 초록 램프, 숨겨지면 빨간 램프.
// 클릭으로 토글 가능(숨겨진 건 복원, 보이는 건 숨김).
function HiddenPaneRestoreBar({
  visiblePanes,
  onRestore,
}: {
  visiblePanes: Record<PaneId, boolean>;
  onRestore: (paneId: PaneId) => void;
}) {
  return (
    <div className="pane-status-inline" role="region" aria-label="창 상태">
      <span className="pane-status-label">창 상태</span>
      {(Object.keys(paneLabels) as PaneId[]).map((paneId) => {
        const isVisible = visiblePanes[paneId];
        return (
          <button
            className={`pane-status-button ${isVisible ? "is-visible" : "is-hidden"}`}
            key={paneId}
            onClick={() => onRestore(paneId)}
            title={
              isVisible
                ? `${paneLabels[paneId]} 창 보이는 중 (클릭하면 숨김)`
                : `${paneLabels[paneId]} 창 숨겨짐 (클릭하면 다시 보기)`
            }
            type="button"
          >
            <span
              className={`pane-status-dot ${isVisible ? "is-on" : "is-off"}`}
              aria-hidden="true"
            />
            {paneLabels[paneId]}
          </button>
        );
      })}
    </div>
  );
}

function ChatPane({
  additionalMessages,
  chatMessage,
  currentNextTurn,
  followupMode,
  isOrchestrating,
  orchestrationMode,
  originalMessage,
  plan,
  selectionDraft,
  onChange,
  onConversationSend,
  onEndConversation,
  onExecute,
  onModeChange,
  onPlan,
  onSkipTurn,
}: {
  additionalMessages: string[];
  chatMessage: string;
  currentNextTurn: NextTurn | null;
  followupMode: "chat" | "card";
  isOrchestrating: boolean;
  orchestrationMode: OrchestrationMode;
  originalMessage: string;
  plan: OrchestrationPlan | null;
  selectionDraft: string[];
  onChange: (value: string) => void;
  onConversationSend: () => void;
  onEndConversation: () => void;
  onExecute: () => void;
  onModeChange: (mode: "chat" | "card") => void;
  onPlan: () => void;
  onSkipTurn: () => void;
}) {
  const canExecute = orchestrationMode === "review" && selectionDraft.length > 0;
  const hasOriginal = originalMessage.trim().length > 0;
  const isPostAnalysis =
    orchestrationMode === "review" || orchestrationMode === "completed";
  const planButtonLabel =
    orchestrationMode === "planning"
      ? "분석 중"
      : orchestrationMode === "completed"
        ? "다시 분석"
        : "오케스트레이션 분석";
  const executeButtonLabel =
    orchestrationMode === "executing"
      ? "실행 중"
      : `선택한 ${selectionDraft.length}개 매니저로 실행`;
  const showConversationUI =
    followupMode === "chat" && currentNextTurn !== null;
  const inputPlaceholder = showConversationUI
    ? "정중하게 답변을 입력해주세요. 추가 종료를 원하시면 '그만 묻고 진행해' 라고 입력해 주세요."
    : isPostAnalysis
      ? "추가로 알려주실 정보를 자연어로 적어주세요.\n예) 공동창업자 2명, 보증금 5천만 월세 350만, 멤버십 운영"
      : "예) 서울 마포구 연남동에서 카페를 창업하려고 합니다. 어떤 검증부터 해야 할까요?";
  // 초기 상태(분석 시작 전 + 입력 비어있음): 사용자/콘솔 거품 대신 빈 안내만 노출.
  const isPristine = !hasOriginal && !chatMessage.trim() && !plan;
  // 새 입력 작성 중: 입력창에 텍스트가 있고 분석이 진행 중이 아닐 때.
  // 이전 분석의 history 거품을 가려 새 분석에 집중할 수 있게 한다.
  // 단, 멀티턴 시스템 질문(currentNextTurn)이 있으면 답변 컨텍스트 유지를 위해 history 보존.
  const isComposingNewQuery =
    chatMessage.trim().length > 0 && !isOrchestrating && currentNextTurn === null;
  return (
    <div className="chat-pane">
      <div className="chat-thread">
        {isPristine ? (
          <ChatEmptyState />
        ) : isComposingNewQuery ? (
          <ChatComposingHint hasPriorHistory={hasOriginal || additionalMessages.length > 0} />
        ) : (
          <>
            {hasOriginal ? (
              <MessageBubble role="user" text={originalMessage} />
            ) : null}
            {additionalMessages.map((msg, idx) => (
              <MessageBubble key={`add-${idx}`} role="user" text={`[추가] ${msg}`} />
            ))}
            {showConversationUI && currentNextTurn ? (
              <ConversationBubble turn={currentNextTurn} />
            ) : null}
            {followupMode === "card" && isPostAnalysis ? (
              <MessageBubble
                role="system"
                text="추가 정보가 필요하시면 결과 탭의 카드에서 답하거나, 아래 입력창에 자연어로 적어주세요."
              />
            ) : null}
          </>
        )}
      </div>
      <div className="chat-input-area">
        <textarea
          className="chat-input"
          onChange={(event) => onChange(event.target.value)}
          placeholder={inputPlaceholder}
          value={chatMessage}
        />
        <div className="chat-actions">
          {showConversationUI ? (
            <>
              <button
                className={`primary-button ${isOrchestrating ? "is-busy" : ""}`}
                disabled={isOrchestrating || !chatMessage.trim()}
                onClick={onConversationSend}
                type="button"
              >
                {isOrchestrating ? (
                  <Loader2 size={16} className="spin-icon" />
                ) : (
                  <SendHorizontal size={16} />
                )}
                {isOrchestrating ? (
                  <span className="busy-label">
                    답변 전송 중<span className="busy-dots" aria-hidden="true">…</span>
                  </span>
                ) : (
                  "답변 보내기"
                )}
              </button>
              <button
                className="secondary-button"
                disabled={isOrchestrating}
                onClick={onSkipTurn}
                type="button"
              >
                이 항목 건너뛰기
              </button>
              <button
                className="secondary-button"
                disabled={isOrchestrating}
                onClick={onEndConversation}
                type="button"
              >
                추가 질문 종료
              </button>
            </>
          ) : (
            <>
              <button
                className={`secondary-button ${
                  orchestrationMode === "planning" ? "is-busy" : ""
                }`}
                disabled={isOrchestrating || !chatMessage.trim()}
                onClick={onPlan}
                type="button"
              >
                {orchestrationMode === "planning" ? (
                  <Loader2 size={16} className="spin-icon" />
                ) : (
                  <SendHorizontal size={16} />
                )}
                {orchestrationMode === "planning" ? (
                  <span className="busy-label">
                    분석 중<span className="busy-dots" aria-hidden="true">…</span>
                  </span>
                ) : (
                  planButtonLabel
                )}
              </button>
              <button
                className={`primary-button ${
                  orchestrationMode === "executing" ? "is-busy" : ""
                }`}
                disabled={!canExecute || isOrchestrating}
                onClick={onExecute}
                type="button"
              >
                {orchestrationMode === "executing" ? (
                  <Loader2 size={16} className="spin-icon" />
                ) : (
                  <Play size={16} />
                )}
                {orchestrationMode === "executing" ? (
                  <span className="busy-label">
                    실행 중<span className="busy-dots" aria-hidden="true">…</span>
                  </span>
                ) : (
                  executeButtonLabel
                )}
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

// 새 분석 작성 중 가벼운 안내 — 입력창에 텍스트가 있을 때 history 대신 노출.
function ChatComposingHint({ hasPriorHistory }: { hasPriorHistory: boolean }) {
  return (
    <div className="chat-composing-hint" role="note">
      <p className="chat-composing-title">
        {hasPriorHistory
          ? "새 질문을 작성 중이에요"
          : "내용을 입력해 주세요"}
      </p>
      <p className="chat-composing-hint-text">
        입력을 마치고 <strong>오케스트레이션 분석</strong> 버튼을 눌러주세요.
        {hasPriorHistory ? " 이전 대화는 분석을 시작하면 새로 정리됩니다." : ""}
      </p>
    </div>
  );
}

// 초기 빈 상태 안내 — 분석 시작 전, 사용자 메시지가 한 건도 없을 때만 노출.
// 사용자에게 입력 예시를 친근하게 안내해 첫 입력을 유도한다.
function ChatEmptyState() {
  return (
    <div className="chat-empty-state" role="note">
      <p className="chat-empty-title">아래 입력창에 창업 상황을 자유롭게 적어 주세요.</p>
      <p className="chat-empty-hint">
        구체적으로 적을수록 더 정확한 분석이 가능해요.
      </p>
      <div className="chat-empty-examples">
        <span className="chat-empty-examples-label">예시</span>
        <ul>
          <li>"서울 마포구에서 카페를 창업하려고 합니다. 먼저 어떤 검증을 해야 할까요?"</li>
          <li>"성수동에 베이커리 카페 오픈 예정인데, 상권 분석과 인허가 체크해 주세요."</li>
          <li>"아이디어 단계의 SaaS 창업입니다. 시장 검증부터 시작하고 싶어요."</li>
        </ul>
      </div>
    </div>
  );
}

function FollowupModeToggle({
  mode,
  onChange,
}: {
  mode: "chat" | "card";
  onChange: (mode: "chat" | "card") => void;
}) {
  return (
    <div className="followup-mode-toggle" role="radiogroup" aria-label="추가 정보 입력 방식">
      <button
        aria-pressed={mode === "chat"}
        className={`followup-mode-button ${mode === "chat" ? "is-active" : ""}`}
        onClick={() => onChange("chat")}
        type="button"
        title="시스템이 한 항목씩 자연어로 묻고 사용자가 답변"
      >
        대화로 진행
      </button>
      <button
        aria-pressed={mode === "card"}
        className={`followup-mode-button ${mode === "card" ? "is-active" : ""}`}
        onClick={() => onChange("card")}
        type="button"
        title="필요한 정보를 한 번에 카드로 받아 입력 (정확도 향상)"
      >
        항목 입력 (정확도 향상)
      </button>
    </div>
  );
}

function ConversationBubble({ turn }: { turn: NextTurn }) {
  return (
    <div
      className="chat-system-message"
      role="status"
      aria-live="polite"
    >
      <div className="chat-system-avatar" aria-hidden="true">
        센터
      </div>
      <div className="chat-system-bubble">
        <p>{turn.question}</p>
        <span className="chat-system-round-label">
          라운드 {turn.round}/{turn.max_rounds}
          {turn.is_terminal ? " · 다음 답변 후 자동 종료됩니다" : ""}
        </span>
      </div>
    </div>
  );
}

function MessageBubble({ role, text }: { role: "user" | "system"; text: string }) {
  return (
    <div className={`message-bubble message-${role}`}>
      <span>{role === "user" ? "사용자" : "안내"}</span>
      <p>{text}</p>
    </div>
  );
}

function CenterPane({
  activeAgentId,
  centerTab,
  followupAnswers,
  followupMode,
  hasAdditionalChatText,
  inclusionReasons,
  isManualRunning,
  isOrchestrating,
  managers,
  managerScores,
  missingInputsAggregate,
  inputAnalysis,
  orchestrationMode,
  orchestrationSteps,
  plan,
  resultAgentId,
  resultManagerId,
  selectedAgentId,
  selectedManagerId,
  selectionDraft,
  subagents,
  onCenterTabChange,
  onFollowupAnswerChange,
  onFollowupRefine,
  onFollowupSkip,
  onFollowupSubmit,
  onJumpToResults,
  onResultAgentChange,
  onResultManagerChange,
  onToggleManager,
}: {
  activeAgentId: string | null;
  centerTab: "input" | "flow" | "results";
  followupAnswers: Record<string, unknown>;
  followupMode: "chat" | "card";
  hasAdditionalChatText: boolean;
  inclusionReasons: Record<string, string[]>;
  isManualRunning: boolean;
  isOrchestrating: boolean;
  managers: DomainManager[];
  managerScores: ManagerScoreEntry[];
  missingInputsAggregate: AggregatedMissingInputs | null;
  inputAnalysis: Record<string, unknown> | null;
  orchestrationMode: OrchestrationMode;
  orchestrationSteps: OrchestrationRunStep[];
  plan: OrchestrationPlan | null;
  resultAgentId: string | null;
  resultManagerId: string | null;
  selectedAgentId: string;
  selectedManagerId: string;
  selectionDraft: string[];
  subagents: Subagent[];
  onCenterTabChange: (tab: "input" | "flow" | "results") => void;
  onFollowupAnswerChange: (field: string, value: unknown) => void;
  onFollowupRefine: () => void;
  onFollowupSkip: () => void;
  onFollowupSubmit: () => void;
  onJumpToResults: (managerId: string, agentId?: string | null) => void;
  onResultAgentChange: (agentId: string | null) => void;
  onResultManagerChange: (managerId: string) => void;
  onToggleManager: (managerId: string) => void;
}) {
  const completedCount = orchestrationSteps.filter(
    (step) => step.execution_status === "completed",
  ).length;
  const missingTotal = missingInputsAggregate?.total_count ?? 0;
  return (
    <div className="center-pane">
      <div className="center-tabs">
        <button
          className={`center-tab ${centerTab === "input" ? "is-active" : ""}`}
          onClick={() => onCenterTabChange("input")}
          type="button"
        >
          입력
          {missingTotal > 0 ? (
            <span className="center-tab-badge">{missingTotal}</span>
          ) : null}
        </button>
        <button
          className={`center-tab ${centerTab === "flow" ? "is-active" : ""}`}
          onClick={() => onCenterTabChange("flow")}
          type="button"
        >
          흐름
        </button>
        <button
          className={`center-tab ${centerTab === "results" ? "is-active" : ""}`}
          onClick={() => onCenterTabChange("results")}
          type="button"
        >
          결과
          {completedCount > 0 ? (
            <span className="center-tab-badge">{completedCount}</span>
          ) : null}
        </button>
      </div>
      {centerTab === "input" ? (
        <InputPanel
          aggregate={missingInputsAggregate}
          answers={followupAnswers}
          hasAdditionalText={hasAdditionalChatText}
          isSubmitting={isOrchestrating}
          managers={managers}
          analysis={inputAnalysis}
          onAnswerChange={onFollowupAnswerChange}
          onRefine={onFollowupRefine}
          onSkip={onFollowupSkip}
          onSubmit={onFollowupSubmit}
        />
      ) : centerTab === "flow" ? (
        <FlowPane
          activeAgentId={activeAgentId}
          inclusionReasons={inclusionReasons}
          isManualRunning={isManualRunning}
          isOrchestrating={isOrchestrating}
          managers={managers}
          managerScores={managerScores}
          orchestrationMode={orchestrationMode}
          orchestrationSteps={orchestrationSteps}
          plan={plan}
          selectedAgentId={selectedAgentId}
          selectedManagerId={selectedManagerId}
          selectionDraft={selectionDraft}
          subagents={subagents}
          onJumpToResults={onJumpToResults}
          onToggleManager={onToggleManager}
        />
      ) : (
        <div className="results-with-followup">
          <ResultsPanel
            managers={managers}
            orchestrationSteps={orchestrationSteps}
            resultAgentId={resultAgentId}
            resultManagerId={resultManagerId}
            subagents={subagents}
            onResultAgentChange={onResultAgentChange}
            onResultManagerChange={onResultManagerChange}
          />
        </div>
      )}
    </div>
  );
}

function FlowPane({
  activeAgentId,
  inclusionReasons,
  isManualRunning,
  isOrchestrating,
  managers,
  managerScores,
  orchestrationMode,
  orchestrationSteps,
  plan,
  selectedAgentId,
  selectedManagerId,
  selectionDraft,
  subagents,
  onJumpToResults,
  onToggleManager,
}: {
  activeAgentId: string | null;
  inclusionReasons: Record<string, string[]>;
  isManualRunning: boolean;
  isOrchestrating: boolean;
  managers: DomainManager[];
  managerScores: ManagerScoreEntry[];
  orchestrationMode: OrchestrationMode;
  orchestrationSteps: OrchestrationRunStep[];
  plan: OrchestrationPlan | null;
  selectedAgentId: string;
  selectedManagerId: string;
  selectionDraft: string[];
  subagents: Subagent[];
  onJumpToResults: (managerId: string, agentId?: string | null) => void;
  onToggleManager: (managerId: string) => void;
}) {
  const managerIds = plan?.selected_manager_ids.length ? plan.selected_manager_ids : [selectedManagerId];
  const managerIdSet = new Set(managerIds);
  const tasks = plan?.tasks.length
    ? plan.tasks.filter((task) => managerIdSet.has(task.manager_id))
    : [
        {
          manager_id: selectedManagerId,
          agent_id: selectedAgentId,
          objective: "수동 테스트 대상",
        },
      ];
  const showSelectionPanel =
    plan !== null && !plan.requires_input && managerScores.length > 0 &&
    (orchestrationMode === "review" || orchestrationMode === "completed");
  return (
    <div className="flow-pane">
      {showSelectionPanel ? (
        <ManagerSelectionPanel
          autoIncludedManagerIds={plan?.auto_included_manager_ids ?? []}
          inclusionReasons={inclusionReasons}
          isReadOnly={orchestrationMode === "completed" || isOrchestrating}
          managers={managers}
          managerScores={managerScores}
          selectionDraft={selectionDraft}
          userSelectedManagerIds={plan?.user_selected_manager_ids ?? plan?.selected_manager_ids ?? []}
          onToggleManager={onToggleManager}
        />
      ) : null}
      <div className="flow-stage">
        <FlowNode
          detail={plan ? plan.plan_id : "사용자 입력 대기"}
          icon={<Activity size={20} />}
          status={isOrchestrating ? "running" : plan ? "completed" : "idle"}
          title="오케스트레이터"
        />
      </div>
      <FlowConnector label="manager selection" />
      <div className="flow-grid manager-grid">
        {managerIds.map((managerId) => {
          const managerStep = orchestrationSteps.find(
            (step) => step.manager_id === managerId,
          );
          const monitorTotal = managerStep?.subagent_monitors?.length ?? 0;
          const monitorExecuted =
            managerStep?.subagent_monitors?.filter((m) => m.executed).length ?? 0;
          const flowStatus = managerStep
            ? mapStepFlowStatus(managerStep)
            : isOrchestrating
            ? "idle"
            : plan
            ? "planned"
            : "idle";
          const detail = managerStep
            ? monitorTotal > 0
              ? `서브에이전트 ${monitorExecuted}/${monitorTotal} 실행`
              : managerStep.objective || managerId
            : managerId;
          const clickable = managerStep?.execution_status === "completed";
          return (
            <FlowNode
              detail={detail}
              icon={<Bot size={19} />}
              key={managerId}
              status={flowStatus}
              title={findManagerName(managers, managerId)}
              onClick={clickable ? () => onJumpToResults(managerId) : undefined}
            />
          );
        })}
      </div>
      <FlowConnector label="task dispatch" />
      <div className="flow-grid agent-grid">
        {tasks.map((task) => {
          const subagent = subagents.find((agent) => agent.id === task.agent_id);
          const managerStep = orchestrationSteps.find((item) => item.manager_id === task.manager_id);
          const monitor = managerStep?.subagent_monitors?.find((m) => m.agent_id === task.agent_id);
          const isActive = isManualRunning && activeAgentId === task.agent_id;
          const monitorExecuted = monitor?.executed === true;
          const flowStatus = isActive
            ? "running"
            : managerStep
            ? monitorExecuted
              ? "completed"
              : monitor && monitor.implementation_status !== "implemented"
              ? "skipped"
              : managerStep.execution_status === "completed"
              ? "skipped"
              : mapStepFlowStatus(managerStep)
            : getTaskFlowStatus(subagent);
          const clickable = monitorExecuted;
          return (
            <FlowNode
              detail={task.objective}
              icon={<ChevronDown size={19} />}
              key={`${task.manager_id}-${task.agent_id}`}
              status={flowStatus}
              title={subagent?.name ?? task.agent_id}
              onClick={clickable ? () => onJumpToResults(task.manager_id, task.agent_id) : undefined}
            />
          );
        })}
      </div>
    </div>
  );
}

const SYNTHESIS_VIEW_ID = "__synthesis__";

function ResultsPanel({
  managers,
  orchestrationSteps,
  resultAgentId,
  resultManagerId,
  subagents,
  onResultAgentChange,
  onResultManagerChange,
}: {
  managers: DomainManager[];
  orchestrationSteps: OrchestrationRunStep[];
  resultAgentId: string | null;
  resultManagerId: string | null;
  subagents: Subagent[];
  onResultAgentChange: (agentId: string | null) => void;
  onResultManagerChange: (managerId: string) => void;
}) {
  const synthesisStep = useMemo(
    () =>
      orchestrationSteps.find(
        (step) =>
          step.manager_id === "common_ops" &&
          step.execution_status === "completed" &&
          step.result?.synthesis,
      ) ?? null,
    [orchestrationSteps],
  );
  const synthesisPayload = synthesisStep?.result?.synthesis ?? null;

  const stepsByManager = useMemo(() => {
    const grouped = new Map<string, OrchestrationRunStep[]>();
    for (const step of orchestrationSteps) {
      const list = grouped.get(step.manager_id) ?? [];
      list.push(step);
      grouped.set(step.manager_id, list);
    }
    return grouped;
  }, [orchestrationSteps]);

  const managerEntries = Array.from(stepsByManager.entries()).map(([managerId, steps]) => {
    const total = steps.length;
    const completed = steps.filter((s) => s.execution_status === "completed").length;
    const failed = steps.filter((s) => s.execution_status === "failed").length;
    const skipped = steps.filter((s) => s.execution_status === "skipped").length;
    return {
      managerId,
      managerName: findManagerName(managers, managerId),
      steps,
      total,
      completed,
      failed,
      skipped,
    };
  });

  const isSynthesisView = resultManagerId === SYNTHESIS_VIEW_ID;
  const activeManagerId = isSynthesisView
    ? null
    : resultManagerId ?? (synthesisPayload ? null : managerEntries[0]?.managerId ?? null);
  const activeManagerSteps = activeManagerId ? stepsByManager.get(activeManagerId) ?? [] : [];
  // 매니저 단위 step이므로 매니저당 1개 step. 기본 활성 step = 첫 step (완료 우선).
  const activeStep =
    activeManagerSteps.find((step) => step.execution_status === "completed")
    ?? activeManagerSteps[0]
    ?? null;
  // activeAgentId는 매니저 안 서브에이전트 칩 강조용(필터링/하이라이트 전용).
  const activeAgentId = resultAgentId ?? null;
  const activeMonitors = activeStep?.subagent_monitors ?? [];

  // 종합 보고서가 있으면 첫 진입 시 자동 선택
  const showSynthesis = isSynthesisView || (synthesisPayload && resultManagerId === null);

  if (managerEntries.length === 0) {
    return (
      <div className="results-pane results-empty">
        <p>아직 실행 결과가 없습니다.</p>
        <p className="results-empty-sub">"선택한 매니저로 실행"을 누르면 결과가 여기에 표시됩니다.</p>
      </div>
    );
  }

  return (
    <div className="results-pane">
      <aside className="results-list">
        {synthesisPayload ? (
          <>
            <h3>종합</h3>
            <ul>
              <li>
                <button
                  className={`results-list-item is-synthesis ${showSynthesis ? "is-active" : ""}`}
                  onClick={() => onResultManagerChange(SYNTHESIS_VIEW_ID)}
                  type="button"
                >
                  <span className="results-list-name">📋 종합 보고서</span>
                  <span className="results-list-stats">
                    <span className="stat-synthesis">
                      ✓{synthesisPayload.data_coverage.executed.length}
                      &nbsp;⏸{synthesisPayload.data_coverage.skipped.length}
                    </span>
                  </span>
                </button>
              </li>
            </ul>
          </>
        ) : null}
        <h3>매니저</h3>
        <ul>
          {managerEntries
            .filter((entry) => entry.managerId !== "common_ops")
            .map((entry) => (
              <li key={entry.managerId}>
                <button
                  className={`results-list-item ${activeManagerId === entry.managerId ? "is-active" : ""}`}
                  onClick={() => onResultManagerChange(entry.managerId)}
                  type="button"
                >
                  <span className="results-list-name">{entry.managerName}</span>
                  <span className="results-list-stats">
                    {entry.completed > 0 ? <span className="stat-completed">✓{entry.completed}</span> : null}
                    {entry.failed > 0 ? <span className="stat-failed">✕{entry.failed}</span> : null}
                    {entry.skipped > 0 ? <span className="stat-skipped">⏸{entry.skipped}</span> : null}
                    <span className="stat-total">/ {entry.total}</span>
                  </span>
                </button>
              </li>
            ))}
        </ul>
      </aside>
      <section className="results-detail">
        {showSynthesis && synthesisPayload ? (
          <SynthesisPanel
            payload={synthesisPayload}
            managers={managers}
            onJumpToManager={(managerId) => {
              onResultManagerChange(managerId);
              onResultAgentChange(null);
            }}
          />
        ) : activeManagerId ? (
          <>
            <header className="results-header">
              <h3>{findManagerName(managers, activeManagerId)}</h3>
              <code>{activeManagerId}</code>
            </header>
            {activeMonitors.length > 0 ? (
              <div className="results-agent-chips">
                {activeMonitors.map((monitor) => {
                  const agent = subagents.find((a) => a.id === monitor.agent_id);
                  const monitorStatus: StepExecutionStatus = monitor.executed
                    ? "completed"
                    : monitor.implementation_status === "implemented"
                    ? "skipped"
                    : "not_implemented";
                  const statusLabel = stepStatusLabel(monitorStatus);
                  return (
                    <button
                      className={`results-agent-chip status-${monitorStatus} ${activeAgentId === monitor.agent_id ? "is-active" : ""}`}
                      key={monitor.agent_id}
                      onClick={() =>
                        onResultAgentChange(
                          activeAgentId === monitor.agent_id ? null : monitor.agent_id,
                        )
                      }
                      type="button"
                      title={
                        monitor.note
                        || (monitor.executed
                          ? `결과 finding ${monitor.finding_count}개`
                          : "매니저 plan에 포함됐으나 응답 흔적 없음")
                      }
                    >
                      <span className="chip-status-dot" aria-hidden="true">{statusLabel.icon}</span>
                      {agent?.name ?? monitor.agent_id}
                      {monitor.executed && monitor.finding_count > 0 ? (
                        <span className="chip-count">{monitor.finding_count}</span>
                      ) : null}
                    </button>
                  );
                })}
              </div>
            ) : null}
            {activeStep ? (
              <ResultDetail
                step={activeStep}
                managers={managers}
                subagents={subagents}
                highlightAgentId={activeAgentId}
              />
            ) : (
              <div className="results-empty-detail">매니저 결과가 없습니다.</div>
            )}
          </>
        ) : null}
      </section>
    </div>
  );
}

const SCORECARD_AXIS_DESCRIPTIONS: Record<string, string> = {
  "타당성": "매니저들이 발견한 finding의 영향도 평균. high=1.0 / medium=0.6 / low=0.3. 중요한 발견이 많을수록 높음.",
  "안전성": "1 - 매니저들이 보고한 risk 레벨 평균. 위험이 적게 보고됐을수록 높음.",
  "데이터신뢰도": "매니저별 LLM 응답 confidence.score 평균. 매니저가 자기 응답에 자신 있을수록 높음.",
  "분석완성도": "전체 선택된 매니저 중 실행 완료된 매니저 비율. 더 많은 매니저가 분석에 참여했을수록 높음.",
};

function SynthesisPanel({
  payload,
  managers,
  onJumpToManager,
}: {
  payload: SynthesisPayload;
  managers: DomainManager[];
  onJumpToManager: (managerId: string) => void;
}) {
  const scorecardEntries = Object.entries(payload.scorecard);
  const priorityClass = (priority: string) => {
    const upper = priority.toUpperCase();
    if (upper === "P0") return "priority-p0";
    if (upper === "P1") return "priority-p1";
    return "priority-p2";
  };
  return (
    <div className="synthesis-panel">
      <header className="synthesis-header">
        <span className="synthesis-badge">📋 종합 보고서</span>
        <h2>{payload.diagnosis || "종합 진단 결과"}</h2>
      </header>

      {scorecardEntries.length > 0 ? (
        <section className="synthesis-section">
          <h3>
            📊 Scorecard
            <span
              className="scorecard-help has-tooltip"
              data-tooltip="모든 축은 0~1 사이, 높을수록 좋음. 매니저 응답의 표준 필드(findings/risks/confidence)에서 직접 계산."
            >
              ⓘ
            </span>
          </h3>
          <div className="scorecard-bars">
            {scorecardEntries.map(([label, value]) => {
              const description = SCORECARD_AXIS_DESCRIPTIONS[label] ?? "";
              return (
                <div
                  className="scorecard-row has-tooltip tooltip-wide"
                  data-tooltip={description}
                  key={label}
                >
                  <span className="scorecard-label">{label}</span>
                  <div className="scorecard-track">
                    <div
                      className="scorecard-fill"
                      style={{ width: `${Math.min(Math.max(value, 0), 1) * 100}%` }}
                    />
                  </div>
                  <span className="scorecard-value">{value.toFixed(2)}</span>
                </div>
              );
            })}
          </div>
          <p className="scorecard-help-text">
            💡 모든 축은 0~1 사이. <strong>높을수록 좋음</strong>. 점수에 마우스 올리면 산식 설명이 보입니다.
          </p>
        </section>
      ) : null}

      {payload.manager_tabs.length > 0 ? (
        <section className="synthesis-section">
          <h3>📑 매니저별 요약</h3>
          <div className="manager-tab-grid">
            {payload.manager_tabs.map((tab) => (
              <article className="manager-tab-card" key={tab.manager_id}>
                <header>
                  <button
                    className="manager-tab-name"
                    onClick={() => onJumpToManager(tab.manager_id)}
                    title="이 매니저 상세로 이동"
                    type="button"
                  >
                    {findManagerName(managers, tab.manager_id)}
                  </button>
                  <span className="manager-tab-confidence">
                    신뢰도 {Math.round(tab.confidence * 100)}%
                  </span>
                </header>
                <p className="manager-tab-summary">{tab.summary || "요약 없음"}</p>
                {tab.highlights.length > 0 ? (
                  <ul className="manager-tab-highlights">
                    {tab.highlights.map((highlight, idx) => (
                      <li key={`${tab.manager_id}-h-${idx}`}>
                        <span className={`impact impact-${highlight.impact}`}>
                          {highlight.impact}
                        </span>
                        <strong>{highlight.title}</strong>
                        {highlight.detail ? (
                          <p className="highlight-detail">{highlight.detail}</p>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                ) : null}
              </article>
            ))}
          </div>
        </section>
      ) : null}

      <section className="synthesis-section">
        <h3>📈 Data Coverage</h3>
        <div className="coverage-grid">
          <div className="coverage-cell coverage-executed">
            <span className="coverage-count">{payload.data_coverage.executed.length}</span>
            <span className="coverage-label">실행됨</span>
            <ul>
              {payload.data_coverage.executed.map((id) => (
                <li key={`exec-${id}`}>{findManagerName(managers, id)}</li>
              ))}
            </ul>
          </div>
          <div className="coverage-cell coverage-skipped">
            <span className="coverage-count">{payload.data_coverage.skipped.length}</span>
            <span className="coverage-label">건너뜀</span>
            <ul>
              {payload.data_coverage.skipped.map((id) => (
                <li key={`skip-${id}`}>{findManagerName(managers, id)}</li>
              ))}
            </ul>
          </div>
          <div className="coverage-cell coverage-missing">
            <span className="coverage-count">{payload.data_coverage.not_run.length}</span>
            <span className="coverage-label">미실행</span>
            <ul>
              {payload.data_coverage.not_run.map((id) => (
                <li key={`missing-${id}`}>{findManagerName(managers, id)}</li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {payload.checklist.length > 0 ? (
        <section className="synthesis-section">
          <h3>✅ Checklist</h3>
          <ul className="checklist-list">
            {payload.checklist.map((item, idx) => (
              <li className={`checklist-item ${priorityClass(item.priority)}`} key={`chk-${idx}`}>
                <span className="checklist-priority">{item.priority}</span>
                <div className="checklist-body">
                  <span className="checklist-title">{item.title}</span>
                  <span className="checklist-meta">
                    {findManagerName(managers, item.manager_id)} · {item.owner} · {item.due_hint}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {payload.missing_data.length > 0 ? (
        <section className="synthesis-section">
          <h3>⚠️ Missing Data</h3>
          <ul className="bullet-list missing-data">
            {payload.missing_data.map((item, idx) => (
              <li key={`miss-${idx}`}>{item}</li>
            ))}
          </ul>
        </section>
      ) : null}

      {payload.questions.length > 0 ? (
        <section className="synthesis-section">
          <h3>❓ Questions</h3>
          <ul className="bullet-list questions">
            {payload.questions.map((item, idx) => (
              <li key={`q-${idx}`}>{item}</li>
            ))}
          </ul>
        </section>
      ) : null}

      {payload.assumptions.length > 0 ? (
        <section className="synthesis-section">
          <h3>📐 Assumptions</h3>
          <ul className="bullet-list assumptions">
            {payload.assumptions.map((item, idx) => (
              <li key={`a-${idx}`}>{item}</li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

function stepStatusLabel(status: OrchestrationExecutionStatus): { icon: string; label: string } {
  switch (status) {
    case "completed":
      return { icon: "✓", label: "완료" };
    case "running":
      return { icon: "⟳", label: "실행중" };
    case "failed":
      return { icon: "✕", label: "실패" };
    case "skipped":
      return { icon: "⏸", label: "건너뜀" };
    case "not_implemented":
      return { icon: "·", label: "미구현" };
    default:
      return { icon: "○", label: "대기" };
  }
}

function ResultDetail({
  step,
  managers,
  subagents,
  highlightAgentId,
}: {
  step: OrchestrationRunStep;
  managers: DomainManager[];
  subagents: Subagent[];
  highlightAgentId?: string | null;
}) {
  const manager = managers.find((m) => m.id === step.manager_id);
  const result = step.result;
  const highlightAgent = highlightAgentId
    ? subagents.find((a) => a.id === highlightAgentId)
    : null;
  const highlightName = highlightAgent?.name ?? highlightAgentId;
  return (
    <div className="result-detail-block">
      <div className="result-detail-meta">
        <span className={`result-detail-status status-${step.execution_status}`}>
          {stepStatusLabel(step.execution_status).label}
        </span>
        <span className="result-detail-name">{manager?.name ?? step.manager_id}</span>
        <code>{step.manager_id}</code>
      </div>
      {step.objective ? <p className="result-detail-objective">{step.objective}</p> : null}
      {step.error ? <div className="result-detail-error">실행 실패: {step.error}</div> : null}
      {highlightAgentId ? (
        <div className="result-detail-highlight">
          서브에이전트 <b>{highlightName}</b> 결과만 강조 보기 (매니저 통합 응답에서 prefix로 필터링됨)
        </div>
      ) : null}
      {result ? (
        <AgentResult
          result={
            highlightAgentId
              ? filterResultBySubagent(result, highlightName ?? "")
              : result
          }
        />
      ) : null}
      {!result && step.execution_status === "skipped" ? (
        <div className="results-empty-detail">이 매니저는 미구현 또는 골격 상태로 건너뛴 단계입니다.</div>
      ) : null}
    </div>
  );
}

function filterResultBySubagent(
  result: AgentRunResponse,
  agentName: string,
): AgentRunResponse {
  if (!agentName) return result;
  const prefix = `${agentName}:`;
  const filteredFindings = result.findings
    .filter((f) => (f.title || "").startsWith(prefix))
    .map((f) => ({ ...f, title: (f.title || "").slice(prefix.length).trim() }));
  return {
    ...result,
    findings: filteredFindings,
  };
}

function ManagerSelectionPanel({
  autoIncludedManagerIds,
  inclusionReasons,
  isReadOnly,
  managers,
  managerScores,
  selectionDraft,
  userSelectedManagerIds,
  onToggleManager,
}: {
  autoIncludedManagerIds: string[];
  inclusionReasons: Record<string, string[]>;
  isReadOnly: boolean;
  managers: DomainManager[];
  managerScores: ManagerScoreEntry[];
  selectionDraft: string[];
  userSelectedManagerIds: string[];
  onToggleManager: (managerId: string) => void;
}) {
  const draftSet = new Set(selectionDraft);
  const autoIncludedSet = new Set(autoIncludedManagerIds);
  const userSelectedSet = new Set(userSelectedManagerIds);

  const autoSelectedEntries = managerScores.filter(
    (entry) => userSelectedSet.has(entry.manager_id) && !autoIncludedSet.has(entry.manager_id),
  );
  const autoIncludedEntries = managerScores.filter((entry) =>
    autoIncludedSet.has(entry.manager_id),
  );
  const candidateEntries = managerScores.filter(
    (entry) => entry.status === "candidate" && !userSelectedSet.has(entry.manager_id),
  );
  const excludedEntries = managerScores.filter(
    (entry) => entry.status === "excluded" && !userSelectedSet.has(entry.manager_id),
  );

  return (
    <div className="manager-selection-panel">
      <div className="selection-header">
        <h3>매니저 선택 검토</h3>
        <p>{isReadOnly ? "실행 결과 기준 표시 (읽기 전용)" : "체크박스로 추가/해제하면 실행 매니저가 바뀌어요"}</p>
      </div>

      <SelectionGroup
        accent="auto"
        description="규칙·LLM 점수가 0.75 이상이거나 base/final required인 매니저"
        entries={autoSelectedEntries}
        getReasonText={() => null}
        isReadOnly={isReadOnly}
        managers={managers}
        selectionDraft={draftSet}
        title="🟦 자동 선택"
        onToggleManager={onToggleManager}
      />

      <SelectionGroup
        accent="transitive"
        description="다른 매니저가 의존해서 자동으로 추가됨"
        entries={autoIncludedEntries}
        getReasonText={(managerId) => {
          const downstream = inclusionReasons[managerId];
          if (!downstream || downstream.length === 0) return null;
          const names = downstream.map((id) => findManagerName(managers, id));
          return `${names.join(", ")}이(가) 이 결과를 받아서 일해요`;
        }}
        isReadOnly={isReadOnly}
        managers={managers}
        selectionDraft={draftSet}
        title="🔗 의존성으로 자동 추가됨"
        onToggleManager={onToggleManager}
      />

      <SelectionGroup
        accent="candidate"
        description="점수 0.45~0.74 — 추가하면 실행 매니저에 포함돼요"
        entries={candidateEntries}
        getReasonText={(managerId) => {
          const entry = managerScores.find((item) => item.manager_id === managerId);
          return entry ? `점수 ${entry.score.toFixed(2)}` : null;
        }}
        isReadOnly={isReadOnly}
        managers={managers}
        selectionDraft={draftSet}
        title="🟡 후보 매니저"
        onToggleManager={onToggleManager}
      />

      {excludedEntries.length > 0 ? (
        <details className="excluded-group">
          <summary>⚪ 제외된 매니저 {excludedEntries.length}개 (펼쳐서 강제 추가)</summary>
          <SelectionGroup
            accent="excluded"
            description=""
            entries={excludedEntries}
            getReasonText={(managerId) => {
              const entry = managerScores.find((item) => item.manager_id === managerId);
              return entry ? `점수 ${entry.score.toFixed(2)}` : null;
            }}
            isReadOnly={isReadOnly}
            managers={managers}
            selectionDraft={draftSet}
            title=""
            onToggleManager={onToggleManager}
          />
        </details>
      ) : null}
    </div>
  );
}

function SelectionGroup({
  accent,
  description,
  entries,
  getReasonText,
  isReadOnly,
  managers,
  selectionDraft,
  title,
  onToggleManager,
}: {
  accent: "auto" | "transitive" | "candidate" | "excluded";
  description: string;
  entries: ManagerScoreEntry[];
  getReasonText: (managerId: string) => string | null;
  isReadOnly: boolean;
  managers: DomainManager[];
  selectionDraft: Set<string>;
  title: string;
  onToggleManager: (managerId: string) => void;
}) {
  if (entries.length === 0) {
    return null;
  }
  return (
    <div className={`selection-group selection-${accent}`}>
      {title ? (
        <div className="selection-group-header">
          <span className="selection-group-title">{title}</span>
          <span className="selection-group-count">{entries.length}개</span>
        </div>
      ) : null}
      {description ? <p className="selection-group-desc">{description}</p> : null}
      <ul className="selection-list">
        {entries.map((entry) => {
          const checked = selectionDraft.has(entry.manager_id);
          const reason = getReasonText(entry.manager_id);
          const managerName = findManagerName(managers, entry.manager_id);
          return (
            <li key={entry.manager_id} className={`selection-item ${checked ? "is-checked" : ""}`}>
              <label>
                <input
                  checked={checked}
                  disabled={isReadOnly}
                  onChange={() => onToggleManager(entry.manager_id)}
                  type="checkbox"
                />
                <span className="selection-item-body">
                  <span className="selection-item-name">{managerName}</span>
                  <span className="selection-item-meta">
                    {entry.manager_id}
                    {entry.score !== undefined ? ` · 점수 ${entry.score.toFixed(2)}` : ""}
                  </span>
                  {reason ? <span className="selection-item-reason">{reason}</span> : null}
                </span>
              </label>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function FlowConnector({ label }: { label: string }) {
  return (
    <div className="flow-connector">
      <span>{label}</span>
    </div>
  );
}

function FlowNode({
  title,
  detail,
  status,
  icon,
  onClick,
}: {
  title: string;
  detail: string;
  status: FlowStatus;
  icon: ReactNode;
  onClick?: () => void;
}) {
  const clickable = typeof onClick === "function";
  const Tag: "article" | "button" = clickable ? "button" : "article";
  const className = `flow-node flow-${status} ${clickable ? "is-clickable" : ""}`;
  if (Tag === "button") {
    return (
      <button className={className} onClick={onClick} type="button">
        <div className="flow-node-icon">{icon}</div>
        <div className="flow-node-body">
          <div className="flow-node-header">
            <h3>{title}</h3>
            <span>{flowStatusLabels[status]}</span>
          </div>
          <p>{detail}</p>
        </div>
      </button>
    );
  }
  return (
    <article className={className}>
      <div className="flow-node-icon">{icon}</div>
      <div className="flow-node-body">
        <div className="flow-node-header">
          <h3>{title}</h3>
          <span>{flowStatusLabels[status]}</span>
        </div>
        <p>{detail}</p>
      </div>
    </article>
  );
}

function AgentStatusPane({
  activeAgentId,
  isManualRunning,
  isOrchestrating,
  managers,
  orchestrationSteps,
  plan,
  selectedAgent,
  selectedManager,
  subagents,
}: {
  activeAgentId: string | null;
  isManualRunning: boolean;
  isOrchestrating: boolean;
  managers: DomainManager[];
  orchestrationSteps: OrchestrationRunStep[];
  plan: OrchestrationPlan | null;
  selectedAgent?: Subagent;
  selectedManager?: DomainManager;
  subagents: Subagent[];
}) {
  const managerIds = plan?.selected_manager_ids.length ? plan.selected_manager_ids : selectedManager ? [selectedManager.id] : [];
  const tasks = plan?.tasks.length
    ? plan.tasks
    : selectedAgent
      ? [{ manager_id: selectedAgent.manager_id, agent_id: selectedAgent.id, objective: "수동 테스트 대상" }]
      : [];

  return (
    <div className="agent-status-pane">
      <StatusRow
        detail={plan ? plan.plan_id : "대기"}
        name="오케스트레이터"
        role="orchestrator"
        status={isOrchestrating ? "running" : plan ? "completed" : "idle"}
      />
      {managerIds.map((managerId) => (
        <StatusRow
          detail={managerId}
          key={managerId}
          name={findManagerName(managers, managerId)}
          role="domain_manager"
          status={plan ? "planned" : "idle"}
        />
      ))}
      {tasks.map((task) => {
        const subagent = subagents.find((agent) => agent.id === task.agent_id);
        const managerStep = orchestrationSteps.find((item) => item.manager_id === task.manager_id);
        const monitor = managerStep?.subagent_monitors?.find((m) => m.agent_id === task.agent_id);
        const isActive = isManualRunning && activeAgentId === task.agent_id;
        const monitorExecuted = monitor?.executed === true;
        const flowStatus = isActive
          ? "running"
          : managerStep
          ? monitorExecuted
            ? "completed"
            : monitor && monitor.implementation_status !== "implemented"
            ? "skipped"
            : managerStep.execution_status === "completed"
            ? "skipped"
            : mapStepFlowStatus(managerStep)
          : getTaskFlowStatus(subagent);
        return (
          <StatusRow
            detail={task.agent_id}
            key={`${task.manager_id}-${task.agent_id}`}
            name={subagent?.name ?? task.agent_id}
            role="subagent"
            status={flowStatus}
          />
        );
      })}
    </div>
  );
}

function StatusRow({
  name,
  role,
  status,
  detail,
}: {
  name: string;
  role: string;
  status: FlowStatus;
  detail: string;
}) {
  return (
    <article className={`status-row flow-${status}`}>
      <div>
        <div className="status-row-top">
          <p>{name}</p>
          <span>{flowStatusLabels[status]}</span>
        </div>
        <small>{role}</small>
        <code>{detail}</code>
      </div>
    </article>
  );
}

function ManualTestPanel({
  fields,
  isLoading,
  managers,
  requestText,
  result,
  selectedAgent,
  selectedAgentId,
  selectedManager,
  selectedManagerId,
  subagents,
  onAgentChange,
  onFieldChange,
  onManagerChange,
  onRequestTextChange,
  onRun,
}: {
  fields: SampleFields;
  isLoading: boolean;
  managers: DomainManager[];
  requestText: string;
  result: AgentRunResponse | null;
  selectedAgent?: Subagent;
  selectedAgentId: string;
  selectedManager?: DomainManager;
  selectedManagerId: string;
  subagents: Subagent[];
  onAgentChange: (agentId: string) => void;
  onFieldChange: <K extends keyof SampleFields>(key: K, value: SampleFields[K]) => void;
  onManagerChange: (managerId: string) => void;
  onRequestTextChange: (value: string) => void;
  onRun: () => void;
}) {
  return (
    <div className="manual-test-grid">
      <section className="manual-column">
        <Panel title="에이전트 선택">
          <FieldLabel label="도메인 매니저">
            <select className="input" onChange={(event) => onManagerChange(event.target.value)} value={selectedManagerId}>
              {managers.map((manager) => {
                const status = manager.implementation_status ?? "unknown";
                const isUnavailable = status !== "implemented";
                return (
                  <option
                    key={manager.id}
                    value={manager.id}
                    disabled={isUnavailable}
                  >
                    {manager.name}
                    {status === "not_implemented"
                      ? " (미구현)"
                      : status === "unknown"
                        ? " (알 수 없음)"
                        : ""}
                  </option>
                );
              })}
            </select>
          </FieldLabel>
          <FieldLabel label="서브에이전트">
            <select className="input" onChange={(event) => onAgentChange(event.target.value)} value={selectedAgentId}>
              {subagents.map((agent) => {
                const isUnavailable = agent.implementation_status !== "implemented";
                return (
                  <option
                    key={agent.id}
                    value={agent.id}
                    disabled={isUnavailable}
                  >
                    {agent.id} · {agent.name}
                    {agent.implementation_status === "stub"
                      ? " (골격만)"
                      : agent.implementation_status === "not_implemented"
                        ? " (미구현)"
                        : ""}
                  </option>
                );
              })}
            </select>
          </FieldLabel>
          <div className="selected-agent">
            <p className="selected-agent-name">{selectedManager?.name ?? selectedManagerId}</p>
            <p className="selected-agent-id">{selectedAgent?.id}</p>
            <StatusBadge status={selectedAgent?.implementation_status ?? "not_implemented"} />
          </div>
        </Panel>

        <Panel title="샘플 데이터">
          <TextInput label="업종" onChange={(value) => onFieldChange("business_type", value)} value={fields.business_type} />
          <TextInput label="단계" onChange={(value) => onFieldChange("stage", value)} value={fields.stage} />
          <TextInput label="지역" onChange={(value) => onFieldChange("region", value)} value={fields.region} />
          <TextInput label="예산" onChange={(value) => onFieldChange("budget", Number(value) || 0)} type="number" value={String(fields.budget)} />
          <TextAreaInput label="타깃 고객" onChange={(value) => onFieldChange("target_customer", value)} value={fields.target_customer} />
          <TextAreaInput label="검증할 문제" onChange={(value) => onFieldChange("problem", value)} value={fields.problem} />
          <label className="check-field">
            <input checked={fields.use_llm} onChange={(event) => onFieldChange("use_llm", event.target.checked)} type="checkbox" />
            <span>LLM 분석 사용</span>
          </label>
        </Panel>
      </section>

      <section className="manual-main">
        <Panel
          action={
            <button
              className={`primary-button ${isLoading ? "is-busy" : ""}`}
              disabled={isLoading || !selectedAgentId}
              onClick={onRun}
              type="button"
            >
              {isLoading ? (
                <Loader2 size={16} className="spin-icon" />
              ) : (
                <Play size={16} />
              )}
              {isLoading ? (
                <span className="busy-label">
                  실행 중<span className="busy-dots" aria-hidden="true">…</span>
                </span>
              ) : (
                "실행"
              )}
            </button>
          }
          title="요청 JSON"
        >
          <textarea className="code-editor" onChange={(event) => onRequestTextChange(event.target.value)} spellCheck={false} value={requestText} />
        </Panel>
        <Panel title="실행 결과">{result ? <AgentResult result={result} /> : <EmptyResult />}</Panel>
      </section>
    </div>
  );
}

function countStatuses(subagents: Subagent[]): Record<Subagent["implementation_status"], number> {
  return subagents.reduce(
    (counts, agent) => {
      counts[agent.implementation_status] += 1;
      return counts;
    },
    { implemented: 0, stub: 0, not_implemented: 0 },
  );
}

function getTaskFlowStatus(subagent?: Subagent): FlowStatus {
  if (!subagent) {
    return "blocked";
  }
  if (subagent.implementation_status === "implemented") {
    return "planned";
  }
  if (subagent.implementation_status === "stub") {
    return "stub";
  }
  return "blocked";
}

function mapStepFlowStatus(step: OrchestrationRunStep): FlowStatus {
  if (step.execution_status === "completed") {
    return "completed";
  }
  if (step.execution_status === "running") {
    return "running";
  }
  if (step.execution_status === "failed") {
    return "failed";
  }
  if (step.execution_status === "skipped" || step.execution_status === "not_implemented") {
    return step.implementation_status === "stub" ? "stub" : "blocked";
  }
  return "planned";
}

function findManagerName(managers: DomainManager[], managerId: string) {
  return managers.find((manager) => manager.id === managerId)?.name ?? managerId;
}

function formatManagerSelectionSource(source?: string) {
  if (source === "required_input") {
    return "필수 입력 확인";
  }
  if (source === "llm") {
    return "LLM";
  }
  if (source === "llm_fallback") {
    return "LLM 실패 후 규칙";
  }
  if (source === "rules") {
    return "규칙";
  }
  return "확인 중";
}

function formatPlanMessage(plan: OrchestrationPlan, mode: OrchestrationMode) {
  if (plan.requires_input) {
    return plan.required_input_message ?? "창업 종목과 지역을 먼저 알려주세요.";
  }
  const base = `${plan.business_type} 플레이북 기준으로 ${plan.selected_manager_ids.length}개 매니저와 ${plan.tasks.length}개 작업이 선택되었습니다. 선택 방식: ${formatManagerSelectionSource(plan.manager_selection_source)}`;
  if (mode === "review") {
    return `${base}\n중앙 패널에서 매니저를 검토하고 "선택한 매니저로 실행"을 눌러주세요.`;
  }
  if (mode === "completed") {
    return `${base}\n실행 결과는 우측 상태 패널에 반영되었습니다.`;
  }
  return base;
}

function Panel({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <section className="panel">
      <div className="panel-header">
        <h2>{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

// 입력 탭 메인 패널 — 공통 사업 정보(요약) + 매니저별 sub-tab으로 입력 안내.
// 2026-05-11: 결과 탭에서 FollowupPanel을 분리해 입력 작업에 독립 영역을 제공한다.
// 사용자가 어느 매니저를 위한 입력인지 직관적으로 보고 답하도록 매니저별 분류 제공.
function InputPanel({
  aggregate,
  answers,
  hasAdditionalText,
  isSubmitting,
  managers,
  analysis,
  onAnswerChange,
  onRefine,
  onSkip,
  onSubmit,
}: {
  aggregate: AggregatedMissingInputs | null;
  answers: Record<string, unknown>;
  hasAdditionalText: boolean;
  isSubmitting: boolean;
  managers: DomainManager[];
  analysis: Record<string, unknown> | null;
  onAnswerChange: (field: string, value: unknown) => void;
  onRefine: () => void;
  onSkip: () => void;
  onSubmit: () => void;
}) {
  const [activeManagerId, setActiveManagerId] = useState<string | null>(null);

  // 빈 상태 — 분석 전 또는 부족분 없을 때.
  if (!aggregate || aggregate.total_count === 0) {
    return (
      <div className="input-panel input-panel-empty">
        <div className="input-empty-card">
          <p className="input-empty-title">
            {aggregate
              ? "현재 추가로 필요한 정보가 없습니다."
              : "분석을 시작하면 매니저별로 필요한 정보가 여기에 표시됩니다."}
          </p>
          <p className="input-empty-hint">
            왼쪽 대화창에서 창업 상황을 입력하고 <strong>오케스트레이션 분석</strong>을 눌러주세요.
          </p>
        </div>
      </div>
    );
  }

  const managerGroups = aggregate.manager_groups ?? [];
  const currentManagerId = activeManagerId ?? managerGroups[0]?.manager_id ?? null;
  const currentGroup =
    managerGroups.find((g) => g.manager_id === currentManagerId) ?? managerGroups[0];

  const answeredCount = Object.keys(answers).length;
  const submitDisabled = isSubmitting || (answeredCount === 0 && !hasAdditionalText);
  const submitLabelIdle = `응답하고 다시 분석${
    answeredCount > 0 || hasAdditionalText
      ? ` (${[
          answeredCount > 0 ? `${answeredCount}개 답변` : null,
          hasAdditionalText ? "자연어" : null,
        ]
          .filter(Boolean)
          .join(" + ")})`
      : ""
  }`;

  return (
    <div className="input-panel">
      {/* 공통 사업 정보 요약 — 분석으로 추출된 핵심 필드 노출 */}
      <CommonBusinessSummary analysis={analysis} />

      {/* 매니저별 sub-tab */}
      <div className="input-manager-tabs">
        {managerGroups.map((group) => {
          const isActive = group.manager_id === currentManagerId;
          const isAnswered = group.fields.every((f) =>
            answers[f.field] !== undefined && answers[f.field] !== null && answers[f.field] !== "",
          );
          return (
            <button
              className={`input-manager-tab ${isActive ? "is-active" : ""} ${
                isAnswered ? "is-complete" : ""
              }`}
              key={group.manager_id}
              onClick={() => setActiveManagerId(group.manager_id)}
              type="button"
            >
              <span className="input-manager-tab-name">{group.manager_name}</span>
              <span className="input-manager-tab-count">
                {isAnswered ? "✓" : `${group.fields.length}`}
              </span>
            </button>
          );
        })}
      </div>

      {/* 현재 매니저 카드 */}
      {currentGroup ? (
        <div className="input-manager-content">
          <header className="input-manager-header">
            <h3>{currentGroup.manager_name}</h3>
            <span className="input-manager-meta">
              필수 {currentGroup.required_count} · 추천 {currentGroup.recommended_count} ·
              선택 {currentGroup.optional_count}
            </span>
          </header>
          <ul className="input-manager-fields">
            {currentGroup.fields.map((field) => (
              <FollowupField
                key={field.field}
                field={field}
                value={answers[field.field]}
                onChange={(value) => onAnswerChange(field.field, value)}
              />
            ))}
          </ul>
        </div>
      ) : null}

      {/* 액션 — 3단계 분리:
         1. "그냥 진행": 부족분 무시 + 매니저 미실행 (사용자가 더 안 채울 때)
         2. "답변 더 채우기": 부족분 갱신만 (매니저 미실행) — 수집 라운드 반복
         3. "이만 분석 시작": 모은 답변으로 매니저 실행 + 종합 분석 (최종) */}
      <footer className="input-actions">
        <button
          className="followup-skip"
          disabled={isSubmitting}
          onClick={onSkip}
          type="button"
          title="부족분을 무시하고 분석 결과만 봄. 매니저는 실행하지 않습니다."
        >
          그냥 진행
        </button>
        <button
          className={`secondary-button ${isSubmitting ? "is-busy" : ""}`}
          disabled={submitDisabled}
          onClick={onRefine}
          type="button"
          title="답변 반영해 부족분만 갱신 (매니저 실행 X, 비용 절감). 더 채우고 싶으면 반복하세요."
        >
          {isSubmitting ? (
            <>
              <Loader2 size={14} className="spin-icon" />
              <span className="busy-label">
                갱신 중<span className="busy-dots" aria-hidden="true">…</span>
              </span>
            </>
          ) : (
            "답변 더 채우기"
          )}
        </button>
        <button
          className={`followup-submit ${isSubmitting ? "is-busy" : ""}`}
          disabled={submitDisabled}
          onClick={onSubmit}
          type="button"
          title="모은 답변으로 매니저 실행 + 최종 종합 분석. 매니저 LLM 호출이 시작됩니다."
        >
          {isSubmitting ? (
            <>
              <Loader2 size={14} className="spin-icon" />
              <span className="busy-label">
                분석 중<span className="busy-dots" aria-hidden="true">…</span>
              </span>
            </>
          ) : (
            "이만 분석 시작"
          )}
        </button>
      </footer>
    </div>
  );
}

// 공통 사업 정보 요약 — analysis(StartupInputAnalysis)에서 핵심 필드만 칩으로 노출.
function CommonBusinessSummary({
  analysis,
}: {
  analysis: Record<string, unknown> | null;
}) {
  if (!analysis) {
    return null;
  }
  const keys: Array<[string, string]> = [
    ["business_type", "업종"],
    ["region", "지역"],
    ["stage", "단계"],
    ["operation_type", "운영방식"],
    ["budget", "예산"],
    ["goal", "목표"],
  ];
  const present = keys
    .map(([key, label]) => ({
      key,
      label,
      value: analysis[key] as string | number | null | undefined,
    }))
    .filter((item) => item.value !== null && item.value !== undefined && item.value !== "");
  if (present.length === 0) {
    return null;
  }
  return (
    <div className="common-business-summary">
      <span className="common-business-label">분석된 사업 정보</span>
      <div className="common-business-chips">
        {present.map(({ key, label, value }) => (
          <span className="common-business-chip" key={key}>
            <strong>{label}</strong>
            <span>{String(value)}</span>
          </span>
        ))}
      </div>
    </div>
  );
}

function FollowupPanel({
  aggregate,
  answers,
  hasAdditionalText,
  isSubmitting,
  onAnswerChange,
  onSkip,
  onSubmit,
}: {
  aggregate: AggregatedMissingInputs;
  answers: Record<string, unknown>;
  hasAdditionalText: boolean;
  isSubmitting: boolean;
  onAnswerChange: (field: string, value: unknown) => void;
  onSkip: () => void;
  onSubmit: () => void;
}) {
  const completionPct = Math.round((aggregate.completion_estimate ?? 0) * 100);
  const answeredCount = Object.keys(answers).length;
  const submitDisabled = isSubmitting || (answeredCount === 0 && !hasAdditionalText);
  const submitLabelIdle = `응답하고 다시 분석${
    answeredCount > 0 || hasAdditionalText
      ? ` (${
          [
            answeredCount > 0 ? `칩 ${answeredCount}개` : null,
            hasAdditionalText ? "자연어" : null,
          ]
            .filter(Boolean)
            .join(" + ")
        })`
      : ""
  }`;
  if (aggregate.total_count === 0) {
    return null;
  }
  return (
    <section className="followup-panel">
      <header className="followup-header">
        <div className="followup-title">
          <span className="followup-badge">📋 추가 정보 필요</span>
          <h3>
            {aggregate.total_count}개 항목 — 필수 {aggregate.required_count}개 / 추천{" "}
            {aggregate.recommended_count}개 / 선택 {aggregate.optional_count}개
          </h3>
        </div>
        <div className="followup-completion">
          <div className="followup-progress">
            <div
              className="followup-progress-fill"
              style={{ width: `${completionPct}%` }}
            />
          </div>
          <span className="followup-progress-label">완성도 {completionPct}%</span>
        </div>
      </header>
      <p className="followup-hint">
        💡 답할 항목만 칩으로 클릭하거나, <b>왼쪽 채팅창에 자연어로 더 알려주셔도</b> 됩니다.
        칩과 자연어를 같이 사용해도 OK. 비워두면 매니저가 보수적 가정으로 진행합니다.
      </p>
      <div className="followup-groups">
        {aggregate.groups.map((group, gi) => (
          <FollowupGroup
            key={`fg-${gi}-${group.category}-${group.priority}`}
            group={group}
            answers={answers}
            onAnswerChange={onAnswerChange}
          />
        ))}
      </div>
      <footer className="followup-actions">
        <button
          type="button"
          className="followup-skip"
          onClick={onSkip}
          disabled={isSubmitting}
        >
          그냥 진행
        </button>
        <button
          type="button"
          className={`followup-submit ${isSubmitting ? "is-busy" : ""}`}
          onClick={onSubmit}
          disabled={submitDisabled}
        >
          {isSubmitting ? (
            <>
              <Loader2 size={14} className="spin-icon" />
              <span className="busy-label">
                재분석 중<span className="busy-dots" aria-hidden="true">…</span>
              </span>
            </>
          ) : (
            submitLabelIdle
          )}
        </button>
      </footer>
    </section>
  );
}

function FollowupGroup({
  group,
  answers,
  onAnswerChange,
}: {
  group: MissingInputGroup;
  answers: Record<string, unknown>;
  onAnswerChange: (field: string, value: unknown) => void;
}) {
  const priorityLabel = {
    required: "필수",
    recommended: "추천",
    optional: "선택",
  }[group.priority];
  return (
    <div className={`followup-group followup-group-${group.priority}`}>
      <header className="followup-group-header">
        <span className={`followup-priority followup-priority-${group.priority}`}>
          {priorityLabel}
        </span>
        <span className="followup-category">{group.category}</span>
        <span className="followup-field-count">{group.fields.length}개</span>
      </header>
      <ul className="followup-fields">
        {group.fields.map((field) => (
          <FollowupField
            key={field.field}
            field={field}
            value={answers[field.field]}
            onChange={(v) => onAnswerChange(field.field, v)}
          />
        ))}
      </ul>
    </div>
  );
}

function FollowupField({
  field,
  value,
  onChange,
}: {
  field: MissingInput;
  value: unknown;
  onChange: (value: unknown) => void;
}) {
  return (
    <li className="followup-field">
      <div className="followup-field-question">{field.question}</div>
      <FollowupFieldInput field={field} value={value} onChange={onChange} />
      {field.example ? (
        <div className="followup-example">예: {field.example}</div>
      ) : null}
      {field.why_needed ? (
        <div className="followup-why">💡 {field.why_needed}</div>
      ) : null}
    </li>
  );
}

function FollowupFieldInput({
  field,
  value,
  onChange,
}: {
  field: MissingInput;
  value: unknown;
  onChange: (value: unknown) => void;
}) {
  // choice — 단일 선택 (라디오 칩, 다시 누르면 해제)
  if (field.type === "choice" && field.options && field.options.length > 0) {
    const current = typeof value === "string" ? value : null;
    return (
      <div className="followup-options">
        {field.options.map((opt) => {
          const active = current === opt;
          return (
            <button
              key={opt}
              type="button"
              className={`followup-option-chip ${active ? "is-active" : ""}`}
              onClick={() => onChange(active ? null : opt)}
            >
              {opt}
            </button>
          );
        })}
      </div>
    );
  }

  // list — 다중 선택 (체크박스 칩)
  if (field.type === "list" && field.options && field.options.length > 0) {
    const current = Array.isArray(value) ? (value as string[]) : [];
    const toggle = (opt: string) => {
      const next = current.includes(opt)
        ? current.filter((x) => x !== opt)
        : [...current, opt];
      onChange(next);
    };
    return (
      <div className="followup-options">
        {field.options.map((opt) => {
          const active = current.includes(opt);
          return (
            <button
              key={opt}
              type="button"
              className={`followup-option-chip ${active ? "is-active" : ""}`}
              onClick={() => toggle(opt)}
            >
              {active ? "✓ " : ""}
              {opt}
            </button>
          );
        })}
      </div>
    );
  }

  // bool — 예/아니오
  if (field.type === "bool") {
    const current = typeof value === "boolean" ? value : null;
    return (
      <div className="followup-options">
        {[
          { label: "네", v: true },
          { label: "아니요", v: false },
        ].map((opt) => {
          const active = current === opt.v;
          return (
            <button
              key={opt.label}
              type="button"
              className={`followup-option-chip ${active ? "is-active" : ""}`}
              onClick={() => onChange(active ? null : opt.v)}
            >
              {opt.label}
            </button>
          );
        })}
      </div>
    );
  }

  // int / float — 숫자 입력
  if (field.type === "int" || field.type === "float") {
    return (
      <input
        type="number"
        className="followup-input-text"
        placeholder={field.example ?? "숫자 입력"}
        value={typeof value === "number" ? value : ""}
        onChange={(e) => {
          const raw = e.target.value;
          if (raw === "") {
            onChange(null);
            return;
          }
          const parsed = field.type === "int" ? parseInt(raw, 10) : parseFloat(raw);
          onChange(Number.isFinite(parsed) ? parsed : null);
        }}
      />
    );
  }

  // 기본 — 자유 텍스트
  return (
    <input
      type="text"
      className="followup-input-text"
      placeholder={field.example ?? "직접 입력"}
      value={typeof value === "string" ? value : ""}
      onChange={(e) => onChange(e.target.value)}
    />
  );
}

function FieldLabel({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}

function StatusCard({ icon, label, value, detail }: { icon: ReactNode; label: string; value: string; detail: string }) {
  return (
    <article className="status-card">
      <div>
        <p className="status-label">{label}</p>
        <p className="status-value">{value}</p>
        <p className="status-detail">{detail}</p>
      </div>
      <div className="status-icon">{icon}</div>
    </article>
  );
}

function StatusBadge({ status }: { status: Subagent["implementation_status"] }) {
  return <span className={`status-badge status-${status}`}>{implementationStatusLabels[status]}</span>;
}

function TextInput({
  label,
  value,
  type = "text",
  onChange,
}: {
  label: string;
  value: string;
  type?: string;
  onChange: (value: string) => void;
}) {
  return (
    <FieldLabel label={label}>
      <input className="input" onChange={(event) => onChange(event.target.value)} type={type} value={value} />
    </FieldLabel>
  );
}

function TextAreaInput({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return (
    <FieldLabel label={label}>
      <textarea className="textarea-input" onChange={(event) => onChange(event.target.value)} value={value} />
    </FieldLabel>
  );
}

function EmptyResult() {
  return (
    <div className="empty-result">
      <CheckCircle2 size={38} />
      <p className="empty-title">아직 실행 결과가 없습니다.</p>
      <p className="empty-copy">선택한 에이전트를 실행하면 결과가 여기에 표시됩니다.</p>
    </div>
  );
}

function AgentResult({ result }: { result: AgentRunResponse }) {
  return (
    <div className="result-stack">
      <div className="result-summary">
        <div className="result-heading">
          <span className="result-status">{result.status}</span>
          <span>{result.agent}</span>
        </div>
        <p>{result.summary}</p>
      </div>

      <ResultList
        items={result.findings.map((item) => ({
          title: item.title,
          meta: item.impact,
          detail: item.detail,
        }))}
        title="Findings"
      />
      <ResultList
        items={result.risks.map((item) => ({
          title: `${item.type} / ${item.level}`,
          meta: item.recommended_action,
          detail: item.description,
        }))}
        title="Risks"
      />
      <ResultList
        items={result.next_actions.map((item) => ({
          title: item.title,
          meta: `${item.owner} · ${item.priority} · ${item.due_hint}`,
          detail: "",
        }))}
        title="Next Actions"
      />

      {extractTradeAreaReports(result.artifacts).map((r, i) => (
        <TradeAreaReportPanel key={`tar-${i}`} source={r.source} report={r.report} />
      ))}

      <div className="confidence-box">
        <p className="section-title">Confidence</p>
        <p>
          {Math.round(result.confidence.score * 100)}% · {result.confidence.reason}
        </p>
      </div>

      <pre className="json-output">{JSON.stringify(result, null, 2)}</pre>
    </div>
  );
}

function extractTradeAreaReports(
  artifacts?: AgentArtifacts,
): Array<{ source?: string; report: TradeAreaReport }> {
  if (!artifacts) return [];
  const out: Array<{ source?: string; report: TradeAreaReport }> = [];
  if (artifacts.trade_area_report) {
    out.push({ report: artifacts.trade_area_report });
  }
  const sub = artifacts.subagent_artifacts;
  if (sub && typeof sub === "object") {
    for (const [agentName, payload] of Object.entries(sub)) {
      const report = (payload as { trade_area_report?: TradeAreaReport })?.trade_area_report;
      if (report) {
        out.push({ source: agentName, report });
      }
    }
  }
  return out;
}

function TradeAreaReportPanel({
  source,
  report,
}: {
  source?: string;
  report: TradeAreaReport;
}) {
  const metrics = report.metrics ?? [];
  const filledMetrics = metrics.filter(
    (m) => m.value !== null && m.value !== undefined && !m.missing_reason,
  );
  const missingMetrics = metrics.filter((m) => m.missing_reason);
  const areas = report.areas ?? [];
  const interpretations = report.interpretations ?? [];
  const warnings = report.warnings ?? [];
  const nextActions = report.next_actions ?? [];
  const ctx = report.analysis_context ?? {};

  return (
    <section className="trade-area-report">
      <div className="trade-area-report-head">
        <span className="trade-area-report-badge">상권 리포트</span>
        <h3>{report.title || "상권분석 리포트"}</h3>
        {source ? <span className="trade-area-report-source">{source}</span> : null}
      </div>

      {ctx.region || ctx.business_type || typeof ctx.score === "number" || report.schema_version ? (
        <div className="trade-area-report-context">
          {ctx.region ? (
            <span>
              지역: <b>{String(ctx.region)}</b>
            </span>
          ) : null}
          {ctx.business_type ? (
            <span>
              업종: <b>{String(ctx.business_type)}</b>
            </span>
          ) : null}
          {typeof ctx.score === "number" ? (
            <span>
              점수: <b>{ctx.score}</b>
            </span>
          ) : null}
          {report.schema_version ? (
            <span className="trade-area-schema-tag">{report.schema_version}</span>
          ) : null}
        </div>
      ) : null}

      {areas.length > 0 ? (
        <div className="trade-area-report-section">
          <h4>분석 영역 ({areas.length})</h4>
          <div className="trade-area-areas">
            {areas.map((a) => (
              <div key={a.area_id} className={`trade-area-chip area-level-${a.level}`}>
                <span className="trade-area-chip-label">{a.label}</span>
                {a.name ? <span className="trade-area-chip-name">{a.name}</span> : null}
                {a.confidence ? (
                  <span className={`trade-area-conf conf-${a.confidence}`}>{a.confidence}</span>
                ) : null}
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {filledMetrics.length > 0 ? (
        <div className="trade-area-report-section">
          <h4>확보 지표 ({filledMetrics.length})</h4>
          <MetricTable metrics={filledMetrics} />
        </div>
      ) : null}

      {missingMetrics.length > 0 ? (
        <div className="trade-area-report-section">
          <h4>미확보 지표 ({missingMetrics.length})</h4>
          <MetricTable metrics={missingMetrics} missing />
        </div>
      ) : null}

      {interpretations.length > 0 ? (
        <div className="trade-area-report-section">
          <h4>해석</h4>
          <ul className="bullet-list">
            {interpretations.map((line, i) => (
              <li key={`interp-${i}`}>{line}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {warnings.length > 0 ? (
        <div className="trade-area-report-section trade-area-warnings">
          <h4>⚠️ 데이터 경고</h4>
          <ul className="bullet-list">
            {warnings.map((line, i) => (
              <li key={`warn-${i}`}>{line}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {nextActions.length > 0 ? (
        <div className="trade-area-report-section">
          <h4>리포트 다음 액션</h4>
          <ul className="bullet-list">
            {nextActions.map((line, i) => (
              <li key={`na-${i}`}>{line}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}

function MetricTable({
  metrics,
  missing,
}: {
  metrics: TradeAreaMetric[];
  missing?: boolean;
}) {
  return (
    <div className={`metric-table${missing ? " metric-table-missing" : ""}`}>
      <div className="metric-row metric-row-head">
        <span>지표</span>
        <span>값</span>
        <span>단위</span>
        <span>{missing ? "사유" : "신뢰도"}</span>
      </div>
      {metrics.map((m) => (
        <div className="metric-row" key={m.metric_id}>
          <span className="metric-label" title={m.note || ""}>
            {m.label || m.metric_id}
          </span>
          <span className="metric-value">{formatMetricValue(m.value)}</span>
          <span className="metric-unit">{m.unit || "-"}</span>
          <span className={`metric-conf${missing ? " metric-missing-reason" : ""}`}>
            {missing ? m.missing_reason || "-" : m.confidence || "-"}
          </span>
        </div>
      ))}
    </div>
  );
}

function formatMetricValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "number") return value.toLocaleString();
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return `(${value.length}개)`;
  if (typeof value === "object") return "(상세)";
  return String(value);
}

function ResultList({ title, items }: { title: string; items: Array<{ title: string; meta: string; detail: string }> }) {
  return (
    <div className="result-section">
      <h3>{title}</h3>
      <div className="result-list">
        {items.length > 0 ? (
          items.map((item) => (
            <div className="result-item" key={`${title}-${item.title}-${item.meta}`}>
              <div className="result-item-header">
                <p>{item.title}</p>
                <span>{item.meta}</span>
              </div>
              {item.detail ? <p className="result-detail">{item.detail}</p> : null}
            </div>
          ))
        ) : (
          <p className="empty-line">항목 없음</p>
        )}
      </div>
    </div>
  );
}

function Drawer({
  title,
  isWide = false,
  children,
  onClose,
}: {
  title: string;
  isWide?: boolean;
  children: ReactNode;
  onClose: () => void;
}) {
  return (
    <div className="drawer-backdrop">
      <section className={`drawer ${isWide ? "drawer-wide" : ""}`}>
        <div className="drawer-header">
          <h2>{title}</h2>
          <button className="icon-button" onClick={onClose} title="닫기" type="button">
            <X size={18} />
          </button>
        </div>
        <div className="drawer-body">{children}</div>
      </section>
    </div>
  );
}

type LogFilterId = "all" | "system" | "llm" | "manager" | "subagent" | "error";

const logFilterOptions: Array<{ id: LogFilterId; label: string }> = [
  { id: "all", label: "전체" },
  { id: "llm", label: "LLM" },
  { id: "manager", label: "매니저" },
  { id: "subagent", label: "서브에이전트" },
  { id: "system", label: "시스템" },
  { id: "error", label: "에러만" },
];

function categoryBelongs(category: LogCategory | undefined, filter: LogFilterId): boolean {
  if (filter === "all") return true;
  if (filter === "error") return false;
  if (!category) return filter === "system";
  if (filter === "llm") return category === "llm_request" || category === "llm_response";
  if (filter === "manager")
    return category === "manager_input" || category === "manager_output" || category === "manager_selection";
  if (filter === "subagent") return category === "subagent_input" || category === "subagent_output";
  if (filter === "system") return category === "system" || category === "engine" || category === "input_analyzer";
  return true;
}

function LogViewer({ logs }: { logs: LogEntry[] }) {
  const [filter, setFilter] = useState<LogFilterId>("all");
  const [search, setSearch] = useState("");
  const [autoScroll, setAutoScroll] = useState(true);
  const lowerSearch = search.trim().toLowerCase();

  const filteredLogs = logs.filter((log) => {
    if (filter === "error") {
      if (log.level !== "error") return false;
    } else if (!categoryBelongs(log.category, filter)) {
      return false;
    }
    if (!lowerSearch) return true;
    const haystack = [
      log.source,
      log.message,
      log.category ?? "",
      log.payload ? JSON.stringify(log.payload) : "",
    ]
      .join(" ")
      .toLowerCase();
    return haystack.includes(lowerSearch);
  });

  const counts = useMemo(() => {
    const byCategory = { llm: 0, manager: 0, subagent: 0, system: 0, error: 0 };
    for (const log of logs) {
      if (log.level === "error") byCategory.error += 1;
      if (log.category === "llm_request" || log.category === "llm_response") byCategory.llm += 1;
      else if (
        log.category === "manager_input" ||
        log.category === "manager_output" ||
        log.category === "manager_selection"
      )
        byCategory.manager += 1;
      else if (log.category === "subagent_input" || log.category === "subagent_output")
        byCategory.subagent += 1;
      else byCategory.system += 1;
    }
    return byCategory;
  }, [logs]);

  function exportLogs() {
    const data = JSON.stringify(filteredLogs, null, 2);
    const blob = new Blob([data], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `logs-${new Date().toISOString().replace(/[:.]/g, "-")}.json`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="log-viewer-wrapper">
      <div className="log-toolbar">
        <div className="log-filter-chips">
          {logFilterOptions.map((option) => {
            const count =
              option.id === "all"
                ? logs.length
                : option.id === "llm"
                  ? counts.llm
                  : option.id === "manager"
                    ? counts.manager
                    : option.id === "subagent"
                      ? counts.subagent
                      : option.id === "error"
                        ? counts.error
                        : counts.system;
            return (
              <button
                className={`log-chip ${filter === option.id ? "is-active" : ""}`}
                key={option.id}
                onClick={() => setFilter(option.id)}
                type="button"
              >
                {option.label}
                <span className="log-chip-count">{count}</span>
              </button>
            );
          })}
        </div>
        <div className="log-toolbar-row">
          <input
            className="log-search"
            onChange={(event) => setSearch(event.target.value)}
            placeholder="검색 (source, 메시지, payload)"
            type="text"
            value={search}
          />
          <label className="log-auto-scroll">
            <input
              checked={autoScroll}
              onChange={(event) => setAutoScroll(event.target.checked)}
              type="checkbox"
            />
            자동 스크롤
          </label>
          <button className="secondary-button" onClick={exportLogs} type="button">
            JSON 내보내기
          </button>
        </div>
      </div>
      <div className={`log-viewer ${autoScroll ? "is-auto-scroll" : ""}`}>
        {filteredLogs.length === 0 ? (
          <div className="log-empty">조건에 맞는 로그가 없습니다.</div>
        ) : (
          filteredLogs.map((log) => <LogRow key={log.id} log={log} />)
        )}
      </div>
    </div>
  );
}

function LogRow({ log }: { log: LogEntry }) {
  const [expanded, setExpanded] = useState(false);
  const hasPayload = log.payload !== undefined && log.payload !== null;
  const categoryLabel = log.category ? log.category.replace(/_/g, " ") : null;

  function copyPayload() {
    if (!hasPayload) return;
    void navigator.clipboard.writeText(JSON.stringify(log.payload, null, 2));
  }

  return (
    <article
      className={`log-row log-${log.level} log-cat-${log.category ?? "default"} ${expanded ? "is-expanded" : ""}`}
    >
      <button
        className="log-row-head"
        onClick={hasPayload ? () => setExpanded((value) => !value) : undefined}
        type="button"
        disabled={!hasPayload}
      >
        <time>{log.time}</time>
        {categoryLabel ? <span className="log-cat-tag">{categoryLabel}</span> : null}
        {log.origin === "system" ? <span className="log-origin-tag">SYS</span> : null}
        <strong>{log.source}</strong>
        <span className="log-row-message">{log.message}</span>
        {log.durationMs !== undefined ? (
          <span className="log-duration">{log.durationMs}ms</span>
        ) : null}
        {hasPayload ? (
          <span className="log-expand-icon" aria-hidden="true">
            {expanded ? "▼" : "▶"}
          </span>
        ) : null}
      </button>
      {expanded && hasPayload ? (
        <div className="log-payload-wrapper">
          <div className="log-payload-toolbar">
            <span className="log-payload-title">payload</span>
            <button className="log-payload-action" onClick={copyPayload} type="button">
              복사
            </button>
            <button
              className="log-payload-close"
              onClick={() => setExpanded(false)}
              type="button"
              aria-label="페이로드 접기"
            >
              ✕ 접기
            </button>
          </div>
          <pre className="log-payload">{JSON.stringify(log.payload, null, 2)}</pre>
        </div>
      ) : null}
    </article>
  );
}
