#!/usr/bin/env python
from __future__ import annotations

import argparse
import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.tools.law_open_api_client import (  # noqa: E402
    LawOpenApiClient,
    LawOpenApiClientError,
)
from app.tools.kipris_trademark_client import (  # noqa: E402
    KiprisTrademarkClient,
    KiprisTrademarkClientError,
)
from app.tools.public_data_client import (  # noqa: E402
    PublicDataClient,
    PublicDataClientError,
)


DEFAULT_BUSINESS_NUMBER = "0000000000"
LOCALDATA_SERVICES = (
    ("ecommerce_businesses", "행안부 통신판매업 조회"),
    ("rest_cafes", "행안부 휴게음식점 조회"),
    ("beauty_salons", "행안부 미용업 조회"),
)


@dataclass(frozen=True)
class SmokeResult:
    name: str
    status: str
    detail: str


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run live smoke checks for legal compliance external APIs."
    )
    parser.add_argument(
        "--env-file",
        default=str(ROOT_DIR / ".env"),
        help="Path to .env file. Defaults to project root .env.",
    )
    parser.add_argument(
        "--business-number",
        default=os.getenv("LEGAL_SMOKE_BUSINESS_NUMBER", DEFAULT_BUSINESS_NUMBER),
        help=(
            "10 digit sample business number for NTS status smoke. "
            "Defaults to LEGAL_SMOKE_BUSINESS_NUMBER or 0000000000."
        ),
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="HTTP timeout seconds.",
    )
    parser.add_argument(
        "--include-kipris",
        action="store_true",
        help="Also run KIPRIS trademark API smoke after service application is approved.",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=2,
        help="Retry count per smoke check for transient network failures.",
    )
    args = parser.parse_args()

    _load_env(Path(args.env_file))

    results = [
        _run_check(
            "국가법령정보 법령 검색",
            lambda: _check_law_search(args.timeout),
            retries=args.retries,
        ),
        _run_check(
            "국가법령정보 법령 본문",
            lambda: _check_law_detail(args.timeout),
            retries=args.retries,
        ),
        _run_check(
            "국세청 사업자등록 상태조회",
            lambda: _check_business_status(args.business_number, args.timeout),
            retries=args.retries,
        ),
    ]
    for service_path, label in LOCALDATA_SERVICES:
        results.append(
            _run_check(
                label,
                lambda service_path=service_path: _check_localdata(
                    service_path, args.timeout
                ),
                retries=args.retries,
            )
        )
    if args.include_kipris:
        results.append(
            _run_check(
                "KIPRIS 상표 검색",
                lambda: _check_kipris_trademark("테스트", args.timeout),
                retries=args.retries,
            )
        )

    for result in results:
        print(f"[{result.status}] {result.name}: {result.detail}")

    failed = [result for result in results if result.status == "FAIL"]
    if failed:
        print(f"\n{len(failed)} smoke check(s) failed.")
        return 1
    print("\nAll legal compliance smoke checks passed.")
    return 0


def _run_check(name: str, check: Callable[[], str], *, retries: int) -> SmokeResult:
    last_error = ""
    for attempt in range(max(retries, 0) + 1):
        try:
            detail = check()
        except (
            LawOpenApiClientError,
            PublicDataClientError,
            KiprisTrademarkClientError,
        ) as exc:
            last_error = str(exc)
        except Exception as exc:  # noqa: BLE001
            last_error = f"unexpected error: {exc}"
        else:
            retry_note = f" after {attempt} retry" if attempt == 1 else ""
            retry_note = f" after {attempt} retries" if attempt > 1 else retry_note
            return SmokeResult(name=name, status="PASS", detail=f"{detail}{retry_note}")
        if attempt < retries:
            time.sleep(0.5)
    return SmokeResult(name=name, status="FAIL", detail=last_error)


def _check_law_search(timeout: float) -> str:
    oc = os.getenv("LAW_OPEN_API_OC", "")
    if not oc:
        raise LawOpenApiClientError("LAW_OPEN_API_OC is not configured")
    client = LawOpenApiClient(oc=oc, timeout=timeout)
    result = client.search_laws("상법", display=100)
    exact = next((item for item in result.items if item.law_name == "상법"), None)
    if not exact or not exact.law_id:
        raise LawOpenApiClientError("상법 exact match was not found")
    return (
        f"total_count={result.total_count}, law_id={exact.law_id}, "
        f"ministry={exact.ministry or '-'}"
    )


def _check_law_detail(timeout: float) -> str:
    oc = os.getenv("LAW_OPEN_API_OC", "")
    if not oc:
        raise LawOpenApiClientError("LAW_OPEN_API_OC is not configured")
    client = LawOpenApiClient(oc=oc, timeout=timeout)
    search = client.search_laws("상법", display=100)
    exact = next((item for item in search.items if item.law_name == "상법"), None)
    if not exact or not exact.law_id:
        raise LawOpenApiClientError("상법 exact match was not found")
    detail = client.get_law_detail(exact.law_id)
    if detail.law_name != "상법":
        raise LawOpenApiClientError("상법 detail response did not match")
    return f"law_id={detail.law_id}, article_count={detail.article_count}"


def _check_business_status(business_number: str, timeout: float) -> str:
    service_key = os.getenv("PUBLIC_DATA_SERVICE_KEY", "")
    if not service_key:
        raise PublicDataClientError("PUBLIC_DATA_SERVICE_KEY is not configured")
    normalized = "".join(ch for ch in business_number if ch.isdigit())
    if len(normalized) != 10:
        raise PublicDataClientError("business number must contain 10 digits")
    client = PublicDataClient(service_key=service_key, timeout=timeout)
    result = client.get_business_status([normalized])
    if result.status_code not in {None, "OK"}:
        raise PublicDataClientError("NTS status_code was not OK")
    return f"status_code={result.status_code}, response_count={len(result.businesses)}"


def _check_localdata(service_path: str, timeout: float) -> str:
    service_key = os.getenv("PUBLIC_DATA_SERVICE_KEY", "")
    if not service_key:
        raise PublicDataClientError("PUBLIC_DATA_SERVICE_KEY is not configured")
    client = PublicDataClient(service_key=service_key, timeout=timeout)
    result = client.get_localdata_info(service_path, page_no=1, num_of_rows=1)
    if result.result_code not in {None, "0"}:
        raise PublicDataClientError(
            f"Localdata result_code was not 0: {result.result_code}"
        )
    if result.total_count is None:
        raise PublicDataClientError("Localdata total_count is missing")
    return (
        f"result_code={result.result_code}, result_msg={result.result_msg}, "
        f"total_count={result.total_count}, sample_count={len(result.items)}"
    )


def _check_kipris_trademark(search_string: str, timeout: float) -> str:
    service_key = (
        os.getenv("KIPRIS_TRADEMARK_SERVICE_KEY")
        or os.getenv("PUBLIC_DATA_SERVICE_KEY", "")
    )
    if not service_key:
        raise KiprisTrademarkClientError(
            "KIPRIS_TRADEMARK_SERVICE_KEY or PUBLIC_DATA_SERVICE_KEY is not configured"
        )
    client = KiprisTrademarkClient(service_key=service_key, timeout=timeout)
    result = client.search_word(search_string, num_of_rows=1)
    if result.total_count is None:
        raise KiprisTrademarkClientError("KIPRIS trademark total_count is missing")
    return (
        f"result_code={result.result_code}, result_msg={result.result_msg}, "
        f"total_count={result.total_count}, sample_count={len(result.items)}"
    )


def _load_env(env_file: Path) -> None:
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = _clean_env_value(value.strip())
        if key and key not in os.environ:
            os.environ[key] = value


def _clean_env_value(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


if __name__ == "__main__":
    raise SystemExit(main())
