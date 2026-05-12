export interface DomainManager {
  id: string;
  name: string;
  implementation_status?: "implemented" | "not_implemented" | "unknown";
}

export interface Subagent {
  id: string;
  manager_id: string;
  name: string;
  implementation_status: "implemented" | "stub" | "not_implemented";
}

export interface AgentRegistry {
  domain_managers: DomainManager[];
  subagents: Subagent[];
}

export interface ManagerScoreEntry {
  manager_id: string;
  manager_name: string;
  status: "auto_selected" | "candidate" | "excluded";
  score: number;
  score_parts?: {
    rule: number;
    profile: number;
    llm: number;
    risk: number;
  };
  matched_signals?: string[];
  risk_level?: string;
  default_priority?: string;
}

export interface AgentRunRequest {
  request_id: string;
  project_id: string;
  business_type: string;
  stage: string;
  region: string;
  budget: number;
  active_playbooks: string[];
  manager_id: string;
  agent_id: string;
  inputs: Record<string, unknown>;
  constraints: {
    must_cite_sources: boolean;
    needs_expert_review: boolean;
    language: string;
  };
}

export interface AgentRunResponse {
  request_id: string;
  agent: string;
  status: string;
  summary: string;
  findings: Array<{
    title: string;
    detail: string;
    impact: string;
    evidence_ids: string[];
  }>;
  risks: Array<{
    type: string;
    level: string;
    description: string;
    recommended_action: string;
  }>;
  next_actions: Array<{
    title: string;
    owner: string;
    due_hint: string;
    priority: string;
  }>;
  evidence: Array<{
    id: string;
    source_name: string;
    source_url: string;
    checked_at: string;
    note: string;
  }>;
  confidence: {
    score: number;
    reason: string;
  };
  handoff: {
    suggested_next_manager: string;
    suggested_next_agent: string;
    reason: string;
  };
  synthesis?: SynthesisPayload | null;
  artifacts?: AgentArtifacts;
}

export interface AgentArtifacts {
  trade_area_report?: TradeAreaReport;
  subagent_artifacts?: Record<string, { trade_area_report?: TradeAreaReport } & Record<string, unknown>>;
  [key: string]: unknown;
}

export interface TradeAreaAnalysisArea {
  area_id: string;
  level: string;
  label: string;
  name?: string;
  sido?: string;
  sigungu?: string;
  admin_dong?: string;
  admin_dong_code?: string;
  legal_dong?: string;
  legal_dong_code?: string;
  seoul_trdar_cd?: string;
  seoul_trdar_name?: string;
  radius_m?: number;
  source?: string;
  confidence?: string;
}

export interface TradeAreaMetric {
  metric_id: string;
  label: string;
  value: unknown;
  unit?: string;
  period?: string;
  area_id?: string;
  area_basis?: string;
  source?: string;
  confidence?: string;
  missing_reason?: string;
  note?: string;
}

export interface TradeAreaReportTable {
  table_id: string;
  title: string;
  metric_ids: string[];
}

export interface TradeAreaReport {
  schema_version?: string;
  title?: string;
  analysis_context?: {
    region?: string;
    business_type?: string;
    score?: number;
    coverage?: Array<{ label: string; status: string }> | unknown;
  };
  areas?: TradeAreaAnalysisArea[];
  metrics?: TradeAreaMetric[];
  tables?: TradeAreaReportTable[];
  interpretations?: string[];
  warnings?: string[];
  next_actions?: string[];
}

export interface SynthesisPayload {
  diagnosis: string;
  scorecard: Record<string, number>;
  manager_tabs: Array<{
    manager_id: string;
    summary: string;
    highlights: Array<{
      title: string;
      impact: string;
      detail: string;
    }>;
    confidence: number;
  }>;
  data_coverage: {
    executed: string[];
    skipped: string[];
    not_run: string[];
  };
  checklist: Array<{
    manager_id: string;
    title: string;
    owner: string;
    priority: string;
    due_hint: string;
  }>;
  questions: string[];
  missing_data: string[];
  assumptions: string[];
}
