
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
