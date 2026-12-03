
from analysis_modules.financial_analysis import (
    calculate_debt_ratio,
    analyze_financials,
)


def test_positive_equity():
    assert calculate_debt_ratio(1200, 1000) == 120.0


def test_zero_equity():
    assert calculate_debt_ratio(1200, 0) is None


def test_negative_equity():
    assert calculate_debt_ratio(1200, -500) is None


def test_capital_impairment_risk():
    data = {
        "company_name": "가상기업",
        "financials": [
            {"year": 2024, "total_equity": 500},
            {
                "year": 2025,
                "total_equity": -300,
                "total_liabilities": 1200,
            },
        ],
    }

    result = analyze_financials(data)

    assert result["status"] == "success"
    assert result["indicators"]["debt_ratio"] is None

    assert any(
        risk["result"] == "완전자본잠식 위험"
        for risk in result["risk_factors"]
    )

    assert (
        "자본잠식 여부와 자본확충 및 재무구조 개선계획을 확인하세요."
        in result["additional_checks"]
    )
