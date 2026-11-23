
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


def test_extract_financial_data_from_pdf(tmp_path):
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont

    from analysis_modules.financial_amount_extractor import (
        extract_financial_data_from_pdf,
    )

    # 가상 재무제표 PDF 생성
    pdf_path = tmp_path / "sample_financial.pdf"

    pdfmetrics.registerFont(UnicodeCIDFont("HYGothic-Medium"))

    pdf = canvas.Canvas(str(pdf_path))
    pdf.setFont("HYGothic-Medium", 11)

    # 표의 세로선과 가로선을 그립니다.
    for x in [50, 200, 320, 440]:
        pdf.line(x, 650, x, 750)

    for y in [650, 675, 700, 725, 750]:
        pdf.line(50, y, 440, y)

    # 가상 재무데이터 입력
    rows = [
        ["항목", "2025", "2024"],
        ["매출액", "1,200", "1,000"],
        ["영업이익", "180", "120"],
        ["자산총계", "3,000", "2,500"],
    ]

    for row_index, row in enumerate(rows):
        y = 735 - row_index * 25

        for col_index, value in enumerate(row):
            x = [60, 210, 330][col_index]
            pdf.drawString(x, y, value)

    pdf.save()

    # PDF 표 추출 결과 검증
    result = extract_financial_data_from_pdf(
        pdf_path=str(pdf_path),
        years=["2025", "2024"],
        start_page=1,
        end_page=1,
    )

    assert result["2025"]["revenue"] == 1200
    assert result["2024"]["revenue"] == 1000
    assert result["2025"]["operating_profit"] == 180
    assert result["2024"]["total_assets"] == 2500


def test_detect_table_years():
    from analysis_modules.financial_amount_extractor import detect_table_years

    table = [
        ["항목", "제25기 2025년", "제24기 2024년"],
        ["매출액", "1,200", "1,000"],
    ]

    assert detect_table_years(table) == ["2025", "2024"]


def test_pdf_auto_year_detection(tmp_path):
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont

    from analysis_modules.financial_amount_extractor import (
        extract_financial_data_from_pdf,
    )

    pdf_path = tmp_path / "auto_year_financial.pdf"

    pdfmetrics.registerFont(UnicodeCIDFont("HYGothic-Medium"))

    pdf = canvas.Canvas(str(pdf_path))
    pdf.setFont("HYGothic-Medium", 11)

    # 가상 재무제표 표 생성
    for x in [50, 200, 320, 440]:
        pdf.line(x, 650, x, 750)

    for y in [650, 675, 700, 725, 750]:
        pdf.line(50, y, 440, y)

    rows = [
        ["항목", "2025년", "2024년"],
        ["매출액", "1,200", "1,000"],
        ["영업이익", "180", "120"],
        ["자산총계", "3,000", "2,500"],
    ]

    for row_index, row in enumerate(rows):
        y = 735 - row_index * 25

        for col_index, value in enumerate(row):
            x = [60, 210, 330][col_index]
            pdf.drawString(x, y, value)

    pdf.save()

    # years를 입력하지 않고 자동 탐지
    result = extract_financial_data_from_pdf(
        pdf_path=str(pdf_path),
        start_page=1,
        end_page=1,
    )

    assert result["2025"]["revenue"] == 1200
    assert result["2024"]["revenue"] == 1000
    assert result["2025"]["operating_profit"] == 180
    assert result["2024"]["total_assets"] == 2500


def test_pdf_relative_year_detection(tmp_path):
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont

    from analysis_modules.financial_amount_extractor import (
        extract_financial_data_from_pdf,
    )

    pdf_path = tmp_path / "relative_year_financial.pdf"

    pdfmetrics.registerFont(UnicodeCIDFont("HYGothic-Medium"))

    pdf = canvas.Canvas(str(pdf_path))
    pdf.setFont("HYGothic-Medium", 11)

    # 가상 재무제표 표 그리기
    for x in [50, 200, 320, 440]:
        pdf.line(x, 650, x, 750)

    for y in [650, 675, 700, 725, 750]:
        pdf.line(50, y, 440, y)

    rows = [
        ["항목", "당기", "전기"],
        ["매출액", "1,200", "1,000"],
        ["영업이익", "180", "120"],
        ["자산총계", "3,000", "2,500"],
    ]

    for row_index, row in enumerate(rows):
        y = 735 - row_index * 25

        for col_index, value in enumerate(row):
            x = [60, 210, 330][col_index]
            pdf.drawString(x, y, value)

    pdf.save()

    # 기준연도만 입력하고 당기·전기를 자동 변환
    result = extract_financial_data_from_pdf(
        pdf_path=str(pdf_path),
        start_page=1,
        end_page=1,
        reporting_year=2025,
    )

    assert result["2025"]["revenue"] == 1200
    assert result["2024"]["revenue"] == 1000
    assert result["2025"]["operating_profit"] == 180
    assert result["2024"]["total_assets"] == 2500


def test_complex_relative_year_headers():
    from analysis_modules.financial_amount_extractor import detect_relative_years

    table = [
        ["항목", "제25기(당기)", "제24기(전기)"],
        ["매출액", "1,200", "1,000"],
    ]

    result = detect_relative_years(table, 2025)

    assert result == ["2025", "2024"]


def test_pdf_multiline_year_headers(tmp_path):
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont

    from analysis_modules.financial_amount_extractor import (
        extract_financial_data_from_pdf,
    )

    pdf_path = tmp_path / "multiline_financial.pdf"

    pdfmetrics.registerFont(UnicodeCIDFont("HYGothic-Medium"))

    pdf = canvas.Canvas(str(pdf_path))
    pdf.setFont("HYGothic-Medium", 11)

    # 가상 재무제표: 머리글 2행 + 금액 2행
    rows = [
        ["항목", "제25기", "제24기"],
        ["", "2025년", "2024년"],
        ["매출액", "1,200", "1,000"],
        ["영업이익", "180", "120"],
    ]

    # 표 격자
    for x in [50, 200, 320, 440]:
        pdf.line(x, 650, x, 750)

    for y in [650, 675, 700, 725, 750]:
        pdf.line(50, y, 440, y)

    for row_index, row in enumerate(rows):
        y = 735 - row_index * 25
        for col_index, value in enumerate(row):
            x = [60, 210, 330][col_index]
            pdf.drawString(x, y, value)

    pdf.save()

    result = extract_financial_data_from_pdf(
        pdf_path=str(pdf_path),
        start_page=1,
        end_page=1,
    )

    assert result["2025"]["revenue"] == 1200
    assert result["2024"]["revenue"] == 1000
    assert result["2025"]["operating_profit"] == 180
    assert result["2024"]["operating_profit"] == 120


def test_detect_multiline_table_years():
    from analysis_modules.financial_amount_extractor import (
        detect_multiline_table_years,
    )

    table = [
        ["항목", "제25기", "제24기"],
        ["", "2025년", "2024년"],
        ["매출액", "1,200", "1,000"],
    ]

    assert detect_multiline_table_years(table) == ["2025", "2024"]
