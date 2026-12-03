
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


from analysis_modules.financial_analysis import validate_balance_sheet


def test_balanced_financial_statement():
    result = validate_balance_sheet({
        "total_assets": 3000,
        "total_liabilities": 1200,
        "total_equity": 1800,
    })

    assert result["status"] == "success"
    assert result["difference"] == 0


def test_unbalanced_financial_statement():
    result = validate_balance_sheet({
        "total_assets": 3000,
        "total_liabilities": 1200,
        "total_equity": 1300,
    })

    assert result["status"] == "warning"
    assert result["difference"] == 500


def test_missing_balance_sheet_data():
    result = validate_balance_sheet({
        "total_assets": 3000,
        "total_liabilities": 1200,
    })

    assert result["status"] == "unavailable"


def test_balance_sheet_rounding_tolerance():
    result = validate_balance_sheet({
        "total_assets": 3001,
        "total_liabilities": 1200,
        "total_equity": 1800,
    }, tolerance=1)

    assert result["status"] == "success"


def test_balance_sheet_warning_in_analysis():
    data = {
        "company_name": "가상기업",
        "financials": [
            {
                "year": 2024,
                "total_assets": 2500,
                "total_liabilities": 1100,
                "total_equity": 1400,
            },
            {
                "year": 2025,
                "total_assets": 3000,
                "total_liabilities": 1200,
                "total_equity": 1300,
            },
        ],
    }

    result = analyze_financials(data)

    assert any(
        risk["result"] == "회계등식 불일치"
        for risk in result["risk_factors"]
    )

    assert (
        "원본 재무제표의 자산·부채·자본 금액과 표시 단위를 재확인하세요."
        in result["additional_checks"]
    )

from analysis_modules.financial_analysis import analyze_financial_trends


def test_continuous_revenue_decline():
    data = [
        {"year": 2023, "revenue": 1500},
        {"year": 2024, "revenue": 1200},
        {"year": 2025, "revenue": 900},
    ]

    risks = analyze_financial_trends(data)

    assert any(
        risk["result"] == "2년 연속 매출 감소"
        for risk in risks
    )


def test_continuous_operating_loss():
    data = [
        {"year": 2023, "operating_profit": -100},
        {"year": 2024, "operating_profit": -200},
        {"year": 2025, "operating_profit": -350},
    ]

    risks = analyze_financial_trends(data)

    assert any(
        risk["result"] == "3개년 연속 영업손실"
        for risk in risks
    )


def test_insufficient_trend_data():
    data = [
        {"year": 2024, "revenue": 1200},
        {"year": 2025, "revenue": 900},
    ]

    assert analyze_financial_trends(data) == []


def test_nonconsecutive_years():
    data = [
        {"year": 2021, "revenue": 1500},
        {"year": 2023, "revenue": 1200},
        {"year": 2025, "revenue": 900},
    ]

    assert analyze_financial_trends(data) == []


def test_healthy_financial_trends():
    data = [
        {"year": 2023, "revenue": 1000, "operating_profit": 100},
        {"year": 2024, "revenue": 1200, "operating_profit": 150},
        {"year": 2025, "revenue": 1500, "operating_profit": 200},
    ]

    assert analyze_financial_trends(data) == []


def test_trend_integration():
    data = {
        "company_name": "가상기업",
        "financials": [
            {"year": 2023, "revenue": 1500, "operating_profit": -100},
            {"year": 2024, "revenue": 1200, "operating_profit": -200},
            {"year": 2025, "revenue": 900, "operating_profit": -350},
        ],
    }

    result = analyze_financials(data)
    names = [risk["result"] for risk in result["risk_factors"]]

    assert result["status"] == "success"
    assert "2년 연속 매출 감소" in names
    assert "3개년 연속 영업손실" in names
    assert "지속적인 매출 감소 원인과 매출 회복계획을 확인하세요." in result["additional_checks"]

def test_low_current_ratio_risk():
    data = {
        "company_name": "가상기업",
        "financials": [
            {
                "year": 2024,
                "current_assets": 1200,
                "current_liabilities": 1000,
            },
            {
                "year": 2025,
                "current_assets": 800,
                "current_liabilities": 1000,
            },
        ],
    }

    result = analyze_financials(data)

    assert result["indicators"]["current_ratio"] == 80.0

    assert any(
        risk["result"] == "단기 유동성 위험"
        for risk in result["risk_factors"]
    )

    assert (
        "단기 채무 상환능력과 현금흐름 및 자금조달계획을 확인하세요."
        in result["additional_checks"]
    )


def test_current_ratio_at_threshold():
    data = {
        "financials": [
            {"year": 2024},
            {
                "year": 2025,
                "current_assets": 1000,
                "current_liabilities": 1000,
            },
        ],
    }

    result = analyze_financials(data)

    assert result["indicators"]["current_ratio"] == 100.0

    assert not any(
        risk["result"] == "단기 유동성 위험"
        for risk in result["risk_factors"]
    )

import pytest


@pytest.mark.parametrize(
    "liabilities, expected",
    [(1990, False), (2000, True), (2500, True)],
)
def test_high_debt_ratio(liabilities, expected):
    data = {
        "financials": [
            {"year": 2024},
            {
                "year": 2025,
                "total_liabilities": liabilities,
                "total_equity": 1000,
            },
        ],
    }

    result = analyze_financials(data)

    detected = any(
        risk["result"] == "높은 부채비율"
        for risk in result["risk_factors"]
    )

    assert detected == expected


@pytest.mark.parametrize(
    "revenue, expected",
    [(810, False), (800, True), (700, True)],
)
def test_sharp_revenue_decline(revenue, expected):
    data = {
        "financials": [
            {"year": 2024, "revenue": 1000},
            {"year": 2025, "revenue": revenue},
        ],
    }

    result = analyze_financials(data)

    detected = any(
        risk["result"] == "매출액 급감"
        for risk in result["risk_factors"]
    )

    assert detected == expected

def test_unavailable_financial_indicators():
    data = {
        "company_name": "가상기업",
        "financials": [
            {"year": 2024, "revenue": 1000},
            {"year": 2025, "revenue": 1200},
        ],
    }

    result = analyze_financials(data)

    warnings = [
        risk for risk in result["risk_factors"]
        if risk["result"] == "재무비율 산출 불가"
    ]

    assert len(warnings) == 1
    assert "영업이익률" in warnings[0]["reason"]
    assert "부채비율" in warnings[0]["reason"]
    assert "유동비율" in warnings[0]["reason"]
    assert "매출액 증가율" not in warnings[0]["reason"]

    assert (
        "누락된 재무항목과 재무비율 산출 조건을 확인하세요."
        in result["additional_checks"]
    )


def test_complete_financial_indicators():
    data = {
        "financials": [
            {"year": 2024, "revenue": 1000},
            {
                "year": 2025,
                "revenue": 1200,
                "operating_profit": 150,
                "total_liabilities": 800,
                "total_equity": 1000,
                "current_assets": 600,
                "current_liabilities": 400,
            },
        ],
    }

    result = analyze_financials(data)

    assert not any(
        risk["result"] == "재무비율 산출 불가"
        for risk in result["risk_factors"]
    )
