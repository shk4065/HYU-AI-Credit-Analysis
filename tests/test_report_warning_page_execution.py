"""Execute the real report page with a safe, fake Streamlit guest session.

Unlike static AST checks, this runs app_pages/report.py to verify that
quality issues reach the visible orange card markup and downloaded TXT draft.
This is NOT a deployed-browser test and never uses Supabase/Gemini credentials.
"""
from contextlib import contextmanager, nullcontext
import runpy
import sys
from pathlib import Path
from types import ModuleType
from unittest import TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def synthetic_guest_data():
    scope = "guest-report-smoke-nonpersistent"
    company_info = {
        "company_name": "(주)제이브이엠",
        "industry": "병원·약국 자동화",
        "establishment_date": "1996년 7월",
        "employee_count": "317",
        # Real DB schema currently does not persist staff table basis date.
    }
    financial = {
        "status": "success",
        "source": "user_reviewed_financial_values",
        "financial_years": [2023, 2024],
        "unit": "원",
        "indicators": {
            "revenue_growth_rate": 1.5,
            "operating_margin": 19.24,
            "debt_ratio": 40.76,
            "current_ratio": 222.66,
        },
        "risk_factors": [],
        "additional_checks": [],
    }
    company = {
        "business_analysis": {
            "products_services": "자동조제 솔루션",
            "business_model": "장비 및 소모품 판매",
            "technology": "자료 확인 필요",
            "market": "자료 확인 필요",
            "growth_prospects": "자료 확인 필요",
        },
        "risk_factors": [],
        "field_inspection_questions": ["납품 실적 증빙이 있습니까?"],
        "additional_documents": ["계약서 사본"],
    }
    inspection = {
        "company_scope": scope,
        "answers": [{
            "question": "납품 실적 증빙이 있습니까?",
            "status": "미확인",
            "answer": "",
            "evidence": "",
        }],
        "additional_notes": "ㅇㅇ",
    }
    session = {
        "access_mode": "guest",
        "company_id": scope,
        "company_data": {"company_info": company_info, "company_id": scope},
        "financial_analysis_result": financial,
        "company_analysis_result": company,
        "inspection_results": inspection,
        # Existing AI opinion was generated before the company details changed.
        f"review_opinion_{scope}": (
            "25년 상반기 양산 예정 제품의 수주잔고 실사실제 증빙 확인."
        ),
        f"review_opinion_hash_{scope}": "previous-input-hash",
    }
    return session


@contextmanager
def fake_streamlit_page(session):
    streamlit = ModuleType("streamlit")
    streamlit.session_state = session
    streamlit.secrets = {}
    streamlit.container = lambda **kwargs: nullcontext()
    rendered = {"warnings": [], "info": [], "downloads": [], "areas": [], "survey_links": [], "markdown": []}

    def make_collector(section):
        def collect(*args, **kwargs):
            rendered[section].append((args, kwargs))
            return None
        return collect

    streamlit.warning = make_collector("warnings")
    streamlit.info = make_collector("info")
    streamlit.download_button = make_collector("downloads")
    streamlit.link_button = make_collector("survey_links")
    streamlit.text_area = lambda label, value="", **kw: (
        rendered["areas"].append((label, value, kw)) or value
    )
    for name in ("title", "caption", "write", "subheader", "divider", "success"):
        setattr(streamlit, name, lambda *args, **kwargs: None)
    streamlit.markdown = make_collector("markdown")
    # Select TXT deterministically to preserve the original smoke-test purpose.
    streamlit.radio = lambda *args, **kwargs: "텍스트 (.txt)"
    streamlit.button = lambda *args, **kwargs: False
    streamlit.checkbox = lambda *args, **kwargs: False
    streamlit.stop = lambda: (_ for _ in ()).throw(
        AssertionError("Guest report had no selected company")
    )

    opinion = ModuleType("analysis_modules.review_opinion")
    opinion.generate_review_opinion = lambda *args, **kwargs: (_ for _ in ()).throw(
        AssertionError("A no-click report smoke test must not call Gemini")
    )
    supabase = ModuleType("supabase_client")
    supabase.get_supabase_client = lambda: (_ for _ in ()).throw(
        AssertionError("Guest report must never access Supabase")
    )
    with patch.dict(sys.modules, {
        "streamlit": streamlit,
        "analysis_modules.review_opinion": opinion,
        "supabase_client": supabase,
    }):
        yield rendered


class ReportWarningExecutionSmokeTests(TestCase):
    def test_real_report_page_emits_warnings_and_preserves_txt(self):
        state = synthetic_guest_data()
        with fake_streamlit_page(state) as rendered:
            runpy.run_path(str(ROOT / "app_pages" / "report.py"))
        cards = [str(args[0]) for args, _ in rendered["markdown"]]
        quality_cards = [html for html in cards if 'service-notice-check' in html]
        self.assertEqual(len(quality_cards), 1)
        for keyword in ("오탈자", "테스트용 문구", "2025년 상반기", "최신 입력정보"):
            self.assertIn(keyword, quality_cards[0])

        survey_links = rendered["survey_links"]
        self.assertEqual(len(survey_links), 1)
        self.assertIn("docs.google.com/forms/", survey_links[0][0][1])
        downloaded = rendered["downloads"]
        self.assertEqual(len(downloaded), 1)
        self.assertEqual(downloaded[0][1]["label"], "보고서 초안 다운로드 (텍스트 (.txt))")
        body = downloaded[0][1]["data"]
        self.assertIn("직원 수: 317", body.decode("utf-8-sig"))
        self.assertIn("직원 수 기준일: 직원 수 기준일 미기록", body.decode("utf-8-sig"))
        self.assertIn("2023~2024년 · 단위 원", body.decode("utf-8-sig"))
        self.assertIn("매출액 증가율: 1.50%", body.decode("utf-8-sig"))
        self.assertIn("부채비율: 40.76%", body.decode("utf-8-sig"))
        self.assertIn("자동 탐지된 위험요인 없음", body.decode("utf-8-sig"))
        self.assertIn("담당자 입력 기준 확인 완료: 0건 / 총 1건", body.decode("utf-8-sig"))
        self.assertIn("현재 기업정보·재무분석·현장실사 입력이 다릅니다", body.decode("utf-8-sig"))
        self.assertIn("25년 상반기 양산 예정", body.decode("utf-8-sig"))
        self.assertIn("현장실사 추가 메모\nㅇㅇ", body.decode("utf-8-sig"))
        self.assertTrue(downloaded[0][1]["file_name"].endswith(".txt"))

    def test_no_downloaded_file_is_written_to_db(self):
        state = synthetic_guest_data()
        with fake_streamlit_page(state) as rendered:
            runpy.run_path(str(ROOT / "app_pages" / "report.py"))
        self.assertEqual(len(rendered["downloads"]), 1)
        self.assertEqual(state["access_mode"], "guest")


if __name__ == "__main__":
    import unittest
    unittest.main()
