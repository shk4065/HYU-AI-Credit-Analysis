
from analysis_modules.financial_analysis import analyze_financials

# 실제 기업이 아닌 가상 기업 데이터
financial_data = {
    "company_name": "가상테크",
    "currency": "KRW",
    "unit": "원",
    "financials": [
        {
            "year": 2024,
            "revenue": 10000000,
            "operating_profit": 1000000,
            "total_liabilities": 12000000,
            "total_equity": 10000000,
            "current_assets": 15000000,
            "current_liabilities": 10000000
        },
        {
            "year": 2025,
            "revenue": 12000000,
            "operating_profit": 1800000,
            "total_liabilities": 15000000,
            "total_equity": 10000000,
            "current_assets": 18000000,
            "current_liabilities": 12000000
        }
    ]
}

result = analyze_financials(financial_data)

print("기업명:", result["company_name"])
print("분석 상태:", result["status"])
print("재무비율:", result["indicators"])
print("오류:", result["errors"])

# 예상 계산값과 실제 결과가 같은지 검사
expected = {
    "revenue_growth_rate": 20.0,
    "operating_margin": 15.0,
    "debt_ratio": 150.0,
    "current_ratio": 150.0
}

assert result["status"] == "success"
assert result["indicators"] == expected

print("테스트 성공! 재무비율 4개 모두 정확합니다.")


# ========================================
# 결측값 및 0으로 나누기 테스트
# ========================================

from analysis_modules.financial_analysis import (
    calculate_operating_margin,
    calculate_revenue_growth,
    calculate_debt_ratio,
    calculate_current_ratio,
)

# 1. 매출액이 없는 경우
assert calculate_operating_margin(None, 100) is None

# 2. 매출액이 0인 경우
assert calculate_operating_margin(0, 100) is None

# 3. 전년도 매출액이 없는 경우
assert calculate_revenue_growth(None, 120) is None

# 4. 전년도 매출액이 0인 경우
assert calculate_revenue_growth(0, 120) is None

# 5. 자본총계가 0인 경우
assert calculate_debt_ratio(100, 0) is None

# 6. 유동부채가 0인 경우
assert calculate_current_ratio(150, 0) is None

# 7. 부채총계가 없는 경우
assert calculate_debt_ratio(None, 100) is None

# 8. 유동자산이 없는 경우
assert calculate_current_ratio(None, 100) is None

print("예외 처리 테스트 8개 모두 통과!")


# ========================================
# 재무 위험요인 분석 테스트
# ========================================

from analysis_modules.financial_analysis import (
    analyze_financial_risks,
)

# 가상 기업의 2개년 재무자료
risk_test_data = {
    "company_name": "가상위험기업",
    "financials": [
        {
            "year": 2024,
            "revenue": 1000,
            "operating_profit": 100,
            "total_liabilities": 500,
            "total_equity": 500,
            "current_assets": 300,
            "current_liabilities": 100
        },
        {
            "year": 2025,
            "revenue": 800,
            "operating_profit": -40,
            "total_liabilities": 700,
            "total_equity": 400,
            "current_assets": 200,
            "current_liabilities": 100
        }
    ]
}

# 당기 재무비율
risk_test_ratios = {
    "operating_margin": -5.0,
    "debt_ratio": 175.0,
    "current_ratio": 200.0
}

risks = analyze_financial_risks(
    risk_test_data,
    risk_test_ratios
)

for risk in risks:
    print(risk["result"], "-", risk["reason"])

expected_risks = {
    "매출 감소",
    "영업손실 발생",
    "영업이익률 하락",
    "부채비율 상승",
    "유동비율 하락",
    "재무비율 산출 불가",
}

assert {risk["result"] for risk in risks} == expected_risks

print("재무 위험요인 테스트 5개 통과!")
