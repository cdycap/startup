import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from app.schemas.agent_contract import AgentEvidence, ImpactLevel


PEOPLE_LABOR_SUBAGENT_DIR = (
    Path(__file__).resolve().parents[2] / "agents" / "subagents" / "people_labor"
)
COMPLIANCE_PLAYBOOK_DIR = PEOPLE_LABOR_SUBAGENT_DIR / "playbooks" / "compliance"
WORKER_STATUS_PLAYBOOK = "worker_status_current.json"


class Signal(dict[str, Any]):
    pass


@lru_cache
def load_worker_status_rules() -> dict[str, Any]:
    path = COMPLIANCE_PLAYBOOK_DIR / WORKER_STATUS_PLAYBOOK
    return json.loads(path.read_text(encoding="utf-8"))


def build_worker_like_signals(context: dict[str, Any]) -> list[Signal]:
    return evaluate_signal_rules(context, load_worker_status_rules()["worker_like_signals"])


def build_independence_signals(context: dict[str, Any]) -> list[Signal]:
    return evaluate_signal_rules(context, load_worker_status_rules()["independence_signals"])


def evaluate_signal_rules(
    context: dict[str, Any], signal_rules: list[dict[str, Any]]
) -> list[Signal]:
    signals: list[Signal] = []
    for rule in signal_rules:
        if signal_rule_matches(context, rule):
            signals.append(
                Signal(
                    label=str(rule["label"]),
                    detail=str(rule["detail"]),
                    weight=int(rule["weight"]),
                )
            )
    return signals


def signal_rule_matches(context: dict[str, Any], rule: dict[str, Any]) -> bool:
    value = context.get(str(rule["field"]))
    if "equals" in rule:
        return value is rule["equals"]
    if "contains_any" in rule:
        normalized = str(value or "").lower()
        return any(str(keyword).lower() in normalized for keyword in rule["contains_any"])
    return False


def calculate_risk_score(
    risk_signals: list[Signal], independence_signals: list[Signal]
) -> int:
    risk_score = sum(int(signal["weight"]) for signal in risk_signals)
    independence_score = sum(int(signal["weight"]) for signal in independence_signals)
    return max(0, risk_score - independence_score)


def classify_level(score: int) -> ImpactLevel:
    thresholds = load_worker_status_rules()["level_thresholds"]
    if score >= int(thresholds["high"]):
        return "high"
    if score >= int(thresholds["medium"]):
        return "medium"
    return "low"


def build_contract_reality_detail(context: dict[str, Any]) -> str:
    return (
        f"계약 유형: {context['worker_type']} / "
        f"계약서 명칭: {context['contract_name']} / "
        f"역할: {context['role']} / "
        f"보수 방식: {context['payment_type']} / "
        f"지휘감독 수준: {context['supervision_level']}\n"
        f"{load_worker_status_rules()['contract_reality_message']}"
    )


def build_recommendation_detail(score: int, level: ImpactLevel) -> str:
    recommendation = load_worker_status_rules()["recommendations"][level]
    return f"점수: {score}. {recommendation}"


def format_signals(signals: list[Signal], empty_message: str) -> str:
    if not signals:
        return empty_message
    return " / ".join(
        f"{signal['label']}: {signal['detail']}({signal['weight']}점)"
        for signal in signals
    )


def fetch_official_source_bundle() -> str:
    snippets: list[str] = []
    for source in load_worker_status_rules()["sources"]:
        snippets.append(fetch_official_source_snippet(source))
    return "\n\n".join(snippets)


def fetch_official_source_snippet(source: dict[str, Any]) -> str:
    source_name = str(source["name"])
    source_url = str(source["url"])
    safe_url = quote(source_url, safe=":/?=&")
    fetch_rules = load_worker_status_rules()["fetch"]
    request = Request(
        safe_url,
        headers={
            "User-Agent": "StartupAgent/0.1 official-source-check",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=int(fetch_rules["timeout_seconds"])) as response:
            raw = response.read(300_000)
            charset = response.headers.get_content_charset() or "utf-8"
            text = raw.decode(charset, errors="ignore")
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        return f"[{source_name}]\nURL: {source_url}\n상태: fetch_failed\n오류: {exc}"

    cleaned = clean_html_text(text)
    excerpt = select_relevant_excerpt(
        cleaned,
        tuple(str(keyword) for keyword in source.get("keywords", [])),
    )
    return f"[{source_name}]\nURL: {source_url}\n상태: fetched\n발췌: {excerpt}"


def build_evidence() -> list[AgentEvidence]:
    return [
        AgentEvidence(
            id=str(source["id"]),
            source_name=str(source["source_name"]),
            source_url=str(source["url"]),
            checked_at=str(load_worker_status_rules()["checked_at"]),
            note=str(source["note"]),
        )
        for source in load_worker_status_rules()["sources"]
    ]


def clean_html_text(text: str) -> str:
    without_scripts = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", text)
    without_tags = re.sub(r"(?s)<[^>]+>", " ", without_scripts)
    unescaped = (
        without_tags.replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
    )
    return re.sub(r"\s+", " ", unescaped).strip()


def select_relevant_excerpt(text: str, keywords: tuple[str, ...]) -> str:
    snippet_limit = int(load_worker_status_rules()["fetch"]["snippet_limit"])
    if not text:
        return ""
    windows: list[str] = []
    lowered = text.lower()
    for keyword in keywords:
        index = lowered.find(keyword.lower())
        if index < 0:
            continue
        start = max(0, index - 350)
        end = min(len(text), index + 650)
        window = text[start:end].strip()
        if window and window not in windows:
            windows.append(window)
        if len(" ".join(windows)) >= snippet_limit:
            break
    if not windows:
        return text[:snippet_limit]
    return "\n...\n".join(windows)[:snippet_limit]

