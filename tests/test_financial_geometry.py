"""Synthetic PDF word-geometry tests: no real user PDFs or credentials."""
import unittest

from analysis_modules.financial_geometry import extract_geometry_rows_from_page
from analysis_modules.financial_autofill import extract_financial_draft


class FakePdfPage:
    def __init__(self, words):
        self.words = words

    def get_text(self, mode, sort=False):
        if mode != "words":
            raise AssertionError("Geometry extractor must not fetch raw page text")
        return self.words


def w(text, x, y, width=55):
    return (float(x), float(y), float(x + width), float(y + 12), text, 0, 0, 0)


PAGE_TEXT = """
연결재무상태표
2025년 12월 31일 현재
2024년 12월 31일 현재
(단위 : 천원)
유동자산
유동부채
부채총계
자본총계
"""


def fake_balance(year_x=(380, 520), amount_count=2):
    words = [
        w("연결재무상태표", 60, 55),
        w("2025년", year_x[0], 90),
        w("2024년", year_x[1], 90),
        w("(단위:천원)", 60, 110),
        w("유동자산", 60, 160),
        w("주석", 250, 160, 24),
        w("5", 285, 160, 9),
        w("1,200", 380, 160),
        w("1,000", 520, 160),
        w("유동부채", 60, 182),
        w("400", 380, 182),
        w("300", 520, 182),
        w("부채총계", 60, 204),
        w("1,000", 380, 204),
        w("800", 520, 204),
        w("자본총계", 60, 226),
        w("500", 380, 226),
        w("400", 520, 226),
    ]
    if amount_count > 2:
        words.append(w("7,000", 450, 160))
    return FakePdfPage(words)


class FinancialGeometryTests(unittest.TestCase):
    def test_recovers_columns_when_sorted_text_separates_amounts(self):
        page = fake_balance()
        rows = extract_geometry_rows_from_page(
            page, PAGE_TEXT, file_name="가상재무제표.pdf", page_number=17
        )
        self.assertEqual(len(rows), 4)
        current_assets = next(row for row in rows if row["field"] == "current_assets")
        self.assertEqual(current_assets["current"], "1,200")
        self.assertEqual(current_assets["previous"], "1,000")
        self.assertEqual(current_assets["previous_year"], 2024)
        self.assertEqual(current_assets["current_year"], 2025)
        self.assertEqual(current_assets["unit"], "천원")
        self.assertEqual(current_assets["page"], 17)

    def test_geometry_handoff_fills_unverified_pdf_draft(self):
        rows = extract_geometry_rows_from_page(
            fake_balance(), PAGE_TEXT, file_name="가상재무제표.pdf", page_number=17
        )
        document = {
            "file_name": "가상재무제표.pdf",
            "text": "--- 가상재무제표.pdf 17페이지 ---\n" + PAGE_TEXT,
            "geometry_rows": rows,
            "geometry_pages_checked": 1,
        }
        draft = extract_financial_draft([document])
        self.assertEqual(draft["values"]["current_assets"], {
            "previous": "1,000", "current": "1,200",
        })
        self.assertEqual(draft["sources"]["current_assets"]["page"], 17)
        self.assertEqual(draft["diagnostic"]["geometry_rows"], 4)
        self.assertEqual(draft["diagnostic"]["geometry_pages_checked"], 1)
        self.assertFalse(draft["verified"])

    def test_stacked_year_headers_are_ambiguous(self):
        rows = extract_geometry_rows_from_page(
            fake_balance(year_x=(380, 380)),
            PAGE_TEXT, file_name="test.pdf", page_number=1,
        )
        self.assertEqual(rows, [])

    def test_four_number_columns_are_not_guessed(self):
        rows = extract_geometry_rows_from_page(
            fake_balance(amount_count=3),
            PAGE_TEXT, file_name="test.pdf", page_number=1,
        )
        self.assertNotIn("current_assets", [row["field"] for row in rows])

    def test_unverified_statement_basis_cannot_prefill(self):
        rows = extract_geometry_rows_from_page(
            fake_balance(),
            PAGE_TEXT.replace("연결재무상태표", "재무상태표"),
            file_name="test.pdf", page_number=1,
        )
        self.assertEqual(rows, [])

    def test_conflicting_geometry_amounts_cannot_autoconfirm(self):
        rows = extract_geometry_rows_from_page(
            fake_balance(), PAGE_TEXT, file_name="a.pdf", page_number=1
        )
        altered = [dict(row) for row in rows]
        for row in altered:
            if row["field"] == "total_liabilities":
                row["current"] = "9,999"
        draft = extract_financial_draft([
            {"file_name": "a.pdf", "text": "",
             "geometry_rows": rows + altered, "geometry_pages_checked": 1}
        ])
        self.assertNotIn("total_liabilities", draft["values"])
        self.assertTrue(draft["warnings"])


if __name__ == "__main__":
    unittest.main()
