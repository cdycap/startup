#!/usr/bin/env python
from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import httpx


ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.tools.legal_compliance import (  # noqa: E402
    articles_shareholder_tool,
    business_code_tool,
    contract_review_tool,
    ip_check_tool,
    permit_check_tool,
    privacy_compliance_tool,
    terms_policy_tool,
)


ALLOWED_DOMAINS = {
    "copyright.or.kr",
    "data.go.kr",
    "fair.ftc.go.kr",
    "ftc.go.kr",
    "gov.kr",
    "hometax.go.kr",
    "kipris.or.kr",
    "law.go.kr",
    "mods.go.kr",
    "nts.go.kr",
    "pipc.go.kr",
    "privacy.go.kr",
    "startbiz.go.kr",
}


@dataclass(frozen=True)
class SourceRecord:
    context: str
    evidence_id: str
    source_name: str
    source_url: str


@dataclass(frozen=True)
class CheckResult:
    status: str
    source: SourceRecord
    detail: str


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate legal compliance evidence source URLs."
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Also perform live HTTP checks. Default validates URL shape and domain only.",
    )
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return non-zero on WARN as well as FAIL.",
    )
    args = parser.parse_args()

    sources = _dedupe_sources(_collect_sources())
    results = [_static_check(source) for source in sources]
    if args.live:
        results = [
            _live_check(result.source, args.timeout)
            if result.status == "PASS"
            else result
            for result in results
        ]

    for result in sorted(results, key=lambda item: (item.status, item.source.source_url)):
        print(
            f"[{result.status}] {result.source.context} "
            f"{result.source.evidence_id}: {result.source.source_url} - {result.detail}"
        )

    counts = {
        status: sum(1 for result in results if result.status == status)
        for status in ("PASS", "WARN", "FAIL")
    }
    print(
        "\nsource checks: "
        f"{counts['PASS']} pass, {counts['WARN']} warn, {counts['FAIL']} fail"
    )
    if counts["FAIL"] or (args.strict and counts["WARN"]):
        return 1
    return 0


def _collect_sources() -> list[SourceRecord]:
    sources: list[SourceRecord] = []
    for business_type in ["cafe", "academy", "beauty", "ecommerce", "saas", "general"]:
        sources.extend(
            _from_sources(
                f"permit:{business_type}",
                permit_check_tool.get_permit_profile(business_type).evidence_sources,
            )
        )
    sources.extend(_from_sources("permit:expert", [permit_check_tool.expert_review_source()]))
    for service_path in ["ecommerce_businesses", "rest_cafes", "beauty_salons"]:
        sources.extend(
            _from_sources(
                f"permit:localdata:{service_path}",
                [permit_check_tool.localdata_permit_source(service_path)],
            )
        )

    sources.extend(
        _from_sources(
            "business_registration:solo",
            business_code_tool.get_business_registration_profile(
                "ecommerce",
                founder_count=1,
                has_investors=False,
                needs_limited_liability=False,
            ).evidence_sources,
        )
    )
    sources.extend(
        _from_sources(
            "business_registration:corporation",
            [
                business_code_tool.business_status_evidence_source(),
                business_code_tool.corporation_evidence_source(),
                business_code_tool.corporation_caution_evidence_source(),
            ],
        )
    )

    sources.extend(
        _from_sources(
            "privacy:high_risk",
            privacy_compliance_tool.get_privacy_compliance_profile(
                data_items=["이름", "건강정보"],
                uses_processors=True,
                stores_sensitive=True,
                serves_children=True,
                uses_marketing_consent=True,
            ).evidence_sources,
        )
    )

    sources.extend(
        _from_sources(
            "terms:ecommerce_subscription",
            terms_policy_tool.get_terms_policy_profile(
                service_type="ecommerce",
                refund_policy="7일 이내",
                subscription_enabled=True,
                delivery_required=True,
                marketplace_enabled=True,
                digital_content=True,
            ).evidence_sources,
        )
    )
    sources.extend(
        _from_sources("terms:expert", [terms_policy_tool.expert_review_source()])
    )

    for contract_type in ["임대차", "외주", "NDA", "일반"]:
        sources.extend(
            _from_sources(
                f"contract:{contract_type}",
                contract_review_tool.get_contract_review_profile(
                    contract_type=contract_type,
                    has_contract_text=False,
                    missing_clauses=["해지"],
                    deposit_or_fee="보증금",
                ).evidence_sources,
            )
        )
    sources.extend(
        _from_sources("contract:expert", [contract_review_tool.expert_review_source()])
    )

    sources.extend(
        _from_sources(
            "ip:high_risk",
            ip_check_tool.get_ip_check_profile(
                has_logo=True,
                technology_claim=True,
                uses_external_content=True,
                outsourced_creative=True,
            ).evidence_sources,
        )
    )
    sources.extend(
        _from_sources(
            "ip:api",
            [ip_check_tool.expert_review_source(), ip_check_tool.kipris_trademark_api_source()],
        )
    )

    sources.extend(
        _from_sources(
            "articles:high_risk",
            articles_shareholder_tool.get_articles_shareholder_profile(
                equity_split=None,
                has_investors=True,
                vesting_needed=True,
                decision_rule_exists=False,
                founder_exit_clause_exists=False,
                stock_option_plan=True,
            ).evidence_sources,
        )
    )
    sources.extend(
        _from_sources(
            "articles:expert",
            [articles_shareholder_tool.expert_review_source()],
        )
    )
    return sources


def _from_sources(context: str, sources: Iterable[object]) -> list[SourceRecord]:
    return [
        SourceRecord(
            context=context,
            evidence_id=str(getattr(source, "id")),
            source_name=str(getattr(source, "source_name")),
            source_url=str(getattr(source, "source_url")),
        )
        for source in sources
    ]


def _dedupe_sources(sources: Iterable[SourceRecord]) -> list[SourceRecord]:
    deduped: dict[tuple[str, str], SourceRecord] = {}
    for source in sources:
        key = (source.evidence_id, source.source_url)
        deduped.setdefault(key, source)
    return list(deduped.values())


def _static_check(source: SourceRecord) -> CheckResult:
    parsed = urlparse(source.source_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return CheckResult("FAIL", source, "invalid URL")
    domain = parsed.netloc.lower().split(":")[0]
    if not any(domain == allowed or domain.endswith(f".{allowed}") for allowed in ALLOWED_DOMAINS):
        return CheckResult("FAIL", source, f"domain not allowed: {domain}")
    return CheckResult("PASS", source, f"domain={domain}")


def _live_check(source: SourceRecord, timeout: float) -> CheckResult:
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            response = client.get(source.source_url)
    except httpx.TimeoutException:
        return _fallback_live_check(source, timeout, "request timed out")
    except httpx.HTTPError as exc:
        return _fallback_live_check(
            source,
            timeout,
            f"request failed: {exc.__class__.__name__}",
        )

    if response.status_code < 400:
        return CheckResult("PASS", source, f"HTTP {response.status_code}")
    if response.status_code in {401, 403, 405, 429}:
        return CheckResult(
            "WARN",
            source,
            f"HTTP {response.status_code}; site may block automated checks",
        )
    return CheckResult("FAIL", source, f"HTTP {response.status_code}")


def _fallback_live_check(
    source: SourceRecord,
    timeout: float,
    original_detail: str,
) -> CheckResult:
    try:
        with httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            verify=False,
            headers={"User-Agent": "Mozilla/5.0 legal-compliance-source-check"},
        ) as client:
            response = client.get(source.source_url)
    except httpx.HTTPError:
        return CheckResult("WARN", source, original_detail)

    if response.status_code < 400:
        return CheckResult(
            "WARN",
            source,
            f"{original_detail}; fallback HTTP {response.status_code} with browser User-Agent/TLS verification disabled",
        )
    return CheckResult(
        "WARN",
        source,
        f"{original_detail}; fallback HTTP {response.status_code}",
    )


if __name__ == "__main__":
    raise SystemExit(main())
