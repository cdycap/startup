import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, TypedDict
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.schemas.agent_contract import AgentEvidence, ImpactLevel


PEOPLE_LABOR_SUBAGENT_DIR = (
    Path(__file__).resolve().parents[2] / "agents" / "subagents" / "people_labor"
)
COMPLIANCE_PLAYBOOK_DIR = PEOPLE_LABOR_SUBAGENT_DIR / "playbooks" / "compliance"
DEFAULT_LABOR_RULE_YEAR = 2026


class ReviewResult(TypedDict):
    detail: str
    impact: ImpactLevel


@lru_cache
def load_labor_rules(year: int = DEFAULT_LABOR_RULE_YEAR) -> dict[str, Any]:
    path = COMPLIANCE_PLAYBOOK_DIR / f"labor_contract_{year}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def build_contract_items(context: dict[str, Any]) -> str:
    rules = load_labor_rules()
    return (
        f"근무 형태: {context['employment_type']} / "
        f"계약기간: {context['contract_period']} / "
        f"근무장소: {context['work_location']} / "
        f"업무내용: {context['job_description']} / "
        f"근무일·시간: {context['work_schedule']} / "
        f"주휴일 기준: {context['paid_holiday_rule']} / "
        f"수습기간: {context['probation_period']}\n"
        f"{rules['contract_items_message']}"
    )


def build_wage_review(context: dict[str, Any]) -> ReviewResult:
    rules = load_labor_rules()
    wage_rules = rules["minimum_wage"]
    minimum_hourly_wage = int(wage_rules["hourly"])
    full_time_monthly_hours = int(wage_rules["full_time_monthly_hours"])
    hourly_wage = context["hourly_wage"]
    monthly_wage = context["monthly_wage"]
    weekly_hours = context["weekly_hours"]
    weekly_holiday_likely = weekly_holiday_likely_for(weekly_hours)
    messages: list[str] = []
    impact: ImpactLevel = "medium"

    if hourly_wage:
        if hourly_wage < minimum_hourly_wage:
            impact = "high"
            messages.append(
                f"입력 시급 {hourly_wage:,}원은 {rules['year']}년 최저임금 {minimum_hourly_wage:,}원보다 낮아 즉시 수정 검토가 필요합니다."
            )
        else:
            messages.append(
                f"입력 시급 {hourly_wage:,}원은 {rules['year']}년 최저임금 {minimum_hourly_wage:,}원 이상입니다."
            )
    elif monthly_wage:
        messages.append(
            f"월급 {monthly_wage:,}원이 입력되었습니다. 월급제는 소정근로시간, 주휴시간, 고정수당 포함 여부를 함께 환산해 최저임금 위반 여부를 확인해야 합니다."
        )
    else:
        impact = "high"
        messages.append("시급 또는 월급이 없어 최저임금 준수 여부를 판단할 수 없습니다.")

    if weekly_holiday_likely:
        messages.append(str(rules["weekly_holiday"]["review_message"]))
        if context["wage_includes_weekly_holiday"] is None:
            messages.append(
                "현재 임금에 주휴수당이 포함되어 있는지 알 수 없어 공고/계약서에 별도 표시가 필요합니다."
            )
    elif weekly_hours is not None:
        messages.append(str(rules["weekly_holiday"]["below_threshold_message"]))
    else:
        messages.append("주 소정근로시간이 없어 주휴수당 검토가 불완전합니다.")

    if monthly_wage and is_full_time_like(weekly_hours):
        minimum_monthly = minimum_hourly_wage * full_time_monthly_hours
        if monthly_wage < minimum_monthly:
            impact = "high"
            messages.append(
                f"주 40시간에 가까운 월급제라면 2026년 월 환산 기준 {minimum_monthly:,}원과 비교 검토가 필요합니다."
            )

    return {"detail": " ".join(messages), "impact": impact}


def build_worktime_review(context: dict[str, Any]) -> ReviewResult:
    rules = load_labor_rules()
    daily_hours = context["daily_hours"]
    weekly_hours = context["weekly_hours"]
    break_minutes = context["break_minutes"]
    messages: list[str] = []
    impact: ImpactLevel = "medium"

    if weekly_hours is None:
        impact = "high"
        messages.append("주 소정근로시간이 없어 주휴수당, 4대보험, 초과근로 검토가 어렵습니다.")
    else:
        messages.append(f"주 소정근로시간은 {weekly_hours:g}시간으로 입력되었습니다.")
        if weekly_hours > 40:
            impact = "high"
            messages.append("주 40시간을 초과하는 형태라면 연장근로와 가산수당 검토가 필요합니다.")

    break_rule = select_break_rule(daily_hours, rules)
    if daily_hours is None:
        messages.append("1일 근로시간이 없어 휴게시간 기준을 확정할 수 없습니다.")
    elif break_rule:
        required_break = int(break_rule["required_minutes"])
        daily_hours_min = int(break_rule["daily_hours_min"])
        messages.append(str(break_rule["message"]))
        if break_minutes is not None and break_minutes < required_break:
            impact = "high"
            messages.append(
                f"입력 휴게시간 {break_minutes}분은 {daily_hours_min}시간 이상 근무 기준에 부족할 수 있습니다."
            )
    else:
        messages.append("1일 근로시간이 4시간 미만이면 법정 휴게시간 이슈는 상대적으로 낮습니다.")

    if break_minutes is None and daily_hours is not None and daily_hours >= 4:
        impact = "high"
        messages.append("휴게시간 입력이 없어 계약서에 휴게시간을 반드시 명시해야 합니다.")

    return {"detail": " ".join(messages), "impact": impact}


def select_break_rule(
    daily_hours: float | None, rules: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    if daily_hours is None:
        return None
    rules = rules or load_labor_rules()
    for rule in rules["break_time"]:
        if daily_hours >= float(rule["daily_hours_min"]):
            return rule
    return None


def build_insurance_review(context: dict[str, Any]) -> str:
    insurance_rules = load_labor_rules()["social_insurance"]
    weekly_hours = context["weekly_hours"]
    monthly_hours = weekly_hours * 4.345 if weekly_hours is not None else None
    expected_months = context["expected_months"]
    employee_count = context["employee_count"]
    is_day_worker = context["is_day_worker"]
    regular_threshold = float(insurance_rules["regular_weekly_hours_threshold"])
    likely_regular_worker = weekly_hours is not None and weekly_hours >= regular_threshold
    short_time_worker = weekly_hours is not None and weekly_hours < regular_threshold

    lines = [
        str(insurance_rules["summary"]),
        str(insurance_rules["employer_message"]),
    ]

    if employee_count is not None:
        lines.append(f"입력된 사업장 근로자 수는 {employee_count}명입니다.")

    if likely_regular_worker:
        lines.append(str(insurance_rules["likely_regular_worker_message"]))
    elif short_time_worker:
        lines.append(str(insurance_rules["short_time_worker_message"]))
    else:
        lines.append(str(insurance_rules["unknown_hours_message"]))

    if monthly_hours is not None:
        lines.append(f"단순 환산 월 소정근로시간은 약 {monthly_hours:.1f}시간입니다.")
    if expected_months is not None:
        lines.append(f"예상 계약기간은 약 {expected_months:g}개월입니다.")
    if is_day_worker:
        lines.append(str(insurance_rules["day_worker_message"]))

    lines.append(str(insurance_rules["industrial_accident_message"]))
    lines.append(str(insurance_rules["final_check_message"]))
    return " ".join(lines)


def fetch_official_source_bundle() -> str:
    snippets: list[str] = []
    for source in load_labor_rules()["sources"]:
        snippets.append(fetch_official_source_snippet(source))
    return "\n\n".join(snippets)


def fetch_official_source_snippet(source: dict[str, Any]) -> str:
    source_name = str(source["name"])
    source_url = str(source["url"])
    fetch_rules = load_labor_rules()["fetch"]
    request = Request(
        source_url,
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
            checked_at=str(load_labor_rules()["checked_at"]),
            note=str(source["note"]),
        )
        for source in load_labor_rules()["sources"]
    ]


def weekly_holiday_likely_for(weekly_hours: float | None) -> bool:
    threshold = float(load_labor_rules()["weekly_holiday"]["weekly_hours_threshold"])
    return weekly_hours is not None and weekly_hours >= threshold


def is_full_time_like(weekly_hours: float | None) -> bool:
    return weekly_hours is not None and weekly_hours >= 40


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
    snippet_limit = int(load_labor_rules()["fetch"]["snippet_limit"])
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

