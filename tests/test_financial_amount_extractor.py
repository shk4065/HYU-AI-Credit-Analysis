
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
