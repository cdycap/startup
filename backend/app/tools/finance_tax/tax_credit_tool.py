from app.schemas.tool_contract import TaxCreditRequest, TaxCreditResponse


def calculate_tax_credit(request: TaxCreditRequest) -> TaxCreditResponse:
    estimated = request.investment_amount * request.credit_rate
    if request.credit_cap is not None:
        estimated = min(estimated, request.credit_cap)
        cap_applied = True
    else:
        cap_applied = False
    return TaxCreditResponse(
        investment_amount=request.investment_amount,
        estimated_credit=round(estimated, 2),
        applied_rate=request.credit_rate,
        cap_applied=cap_applied,
        note="세법 기준의 최종 공제가 아니라 입력값 기반 추정치다. 실제 적용 여부는 최신 규정 확인이 필요하다.",
    )
