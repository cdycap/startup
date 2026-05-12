from app.schemas.tool_contract import SocialInsuranceRequest, SocialInsuranceResponse


def calculate_social_insurance(
    request: SocialInsuranceRequest,
) -> SocialInsuranceResponse:
    employee_contribution = round(request.gross_salary * request.employee_rate, 2)
    employer_contribution = round(request.gross_salary * request.employer_rate, 2)
    return SocialInsuranceResponse(
        gross_salary=request.gross_salary,
        employee_contribution=employee_contribution,
        employer_contribution=employer_contribution,
        total_contribution=round(employee_contribution + employer_contribution, 2),
        net_salary=round(request.gross_salary - employee_contribution, 2),
        note="실제 법정 요율이 아니라 입력 요율 기준의 계산 결과다. 최신 요율은 별도 검증이 필요하다.",
    )
