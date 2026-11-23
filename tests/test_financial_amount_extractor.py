
from analysis_modules.financial_amount_extractor import parse_financial_amount


def test_comma_separated_amount():
    assert parse_financial_amount("1,200") == 1200


def test_parentheses_negative_amount():
    assert parse_financial_amount("(350)") == -350


def test_minus_negative_amount():
    assert parse_financial_amount("-250") == -250


def test_missing_amount():
    assert parse_financial_amount("-") is None


def test_invalid_amount():
    assert parse_financial_amount("1,200원") is None


def test_zero_amount():
    assert parse_financial_amount("0") == 0


def test_empty_amount():
    assert parse_financial_amount("") is None


def test_none_amount():
    assert parse_financial_amount(None) is None


def test_extract_financial_rows():
    from analysis_modules.financial_amount_extractor import extract_financial_rows

    rows = [
        ["매출액", "1,200", "1,000"],
        ["영업이익", "180", "120"],
        ["자산총계", "3,000", "2,500"],
        ["부채총계", "1,200", "1,100"],
    ]

    result = extract_financial_rows(rows, ["2025", "2024"])

    assert result["2025"]["revenue"] == 1200
    assert result["2024"]["revenue"] == 1000
    assert result["2025"]["operating_profit"] == 180
    assert result["2024"]["total_assets"] == 2500
    assert result["2025"]["total_liabilities"] == 1200
