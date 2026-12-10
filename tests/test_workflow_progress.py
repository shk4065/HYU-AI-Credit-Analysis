"""Regression checks for the compact, company-scoped progress indicator."""
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class WorkflowProgressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fake = types.ModuleType("streamlit")
        cls.markups = []
        cls.captions = []
        fake.markdown = lambda text, **kwargs: cls.markups.append(text)
        fake.caption = lambda text: cls.captions.append(text)
        with patch.dict(sys.modules, {"streamlit": fake}):
            sys.path.insert(0, str(ROOT))
            try:
                cls.module = importlib.import_module("ui_progress")
            finally:
                sys.path.pop(0)

    def setUp(self):
        self.markups.clear()
        self.captions.clear()

    def base_state(self):
        return {
            "company_id": "company-1",
            "company_data": {
                "company_id": "company-1",
                "company_info": {"company_name": "공개테스트기업"},
            },
        }

    def test_no_company_is_all_pending(self):
        output = self.module.workflow_state({})
        self.assertEqual(output["statuses"], ("대기", "대기", "대기", "대기"))
        self.assertFalse(output["ready"])

    def test_other_company_result_does_not_count(self):
        state = self.base_state()
        state["financial_analysis_result"] = {
            "status": "success", "company_scope": "company-2"}
        state["company_analysis_result"] = {
            "status": "success", "analysis_mode": "gemini",
            "company_scope": "company-2"}
        state["inspection_results"] = {
            "company_scope": "company-2", "answers": [{"answer": "x"}]}
        self.assertEqual(self.module.workflow_state(state)["statuses"],
                         ("완료", "대기", "대기", "확인 필요"))

    def test_partial_analysis_is_not_complete(self):
        state = self.base_state()
        state["financial_analysis_result"] = {
            "status": "success", "company_scope": "company-1"}
        self.assertEqual(self.module.workflow_state(state)["statuses"][1],
                         "일부 완료")

    def test_complete_analysis_and_inspection(self):
        state = self.base_state()
        state["financial_analysis_result"] = {
            "status": "success", "company_scope": "company-1"}
        state["company_analysis_result"] = {
            "status": "success", "company_scope": "company-1",
            "analysis_mode": "gemini"}
        state["inspection_results"] = {
            "company_scope": "company-1", "answers": []}
        output = self.module.workflow_state(state)
        self.assertEqual(output["statuses"],
                         ("완료", "완료", "기록 있음", "확인 필요"))

    def test_report_not_marked_downloaded_and_html_not_untrusted(self):
        state = self.base_state()
        state["company_data"]["company_info"]["company_name"] = "<script>alert(1)</script>"
        self.module.render_workflow_progress(state, "보고서")
        html = self.markups[-1]
        self.assertIn("workflow-progress", html)
        self.assertIn("workflow-current", html)
        self.assertIn("보고서 완료는 다운로드 후 확인", html)
        self.assertNotIn("<script>", html)

    def test_company_name_tracks_current_selection_and_is_escaped(self):
        state = self.base_state()
        self.module.render_workflow_progress(state, "분석 결과")
        self.assertIn("공개테스트기업", self.markups[-1])
        state["company_id"] = "company-2"
        self.module.render_workflow_progress(state, "분석 결과")
        self.assertIn("미선택", self.markups[-1])
        self.assertNotIn("공개테스트기업", self.markups[-1])
        state["company_data"] = {"company_id": "company-2",
                                 "company_info": {"company_name": "새 기업 <test>"}}
        for page in ("기업자료 업로드", "분석 결과", "현장실사", "보고서"):
            self.module.render_workflow_progress(state, page)
            self.assertIn("새 기업 &lt;test&gt;", self.markups[-1])
            self.assertNotIn("<test>", self.markups[-1])

    def test_analysis_milestones_follow_actual_scoped_data(self):
        state = self.base_state()
        scope = "company-1"
        def current():
            return self.module.analysis_substep(state, self.module.workflow_state(state))
        state[f"dart_verified_corp_{scope}"] = {"corp_code": "12345678"}
        self.assertEqual(current()[:2], (2, "DART 재무정보 조회"))
        state[f"dart_draft_{scope}"] = {"corp_code": "12345678", "draft": {"values": {}}}
        self.assertEqual(current()[:2], (2, "재무정보 확인·반영"))
        state[f"dart_applied_{scope}"] = {"draft_fingerprint": "test"}
        self.assertEqual(current()[0], 3)
        fin = {"status": "success", "company_scope": scope, "indicators": {"a": 1}}
        state["financial_analysis_result"] = fin
        self.assertEqual(current()[0], 4)
        state[f"analysis_stage_sequential_{scope}"] = "company"
        self.assertEqual(current()[0], 5)
        state[f"c_dart_filings_{scope}"] = {"corp_code": "12345678", "filings": [{"rcept_no": "20260323001029"}]}
        self.assertEqual(current()[0], 6)
        import hashlib, json
        digest = hashlib.sha256(json.dumps(fin, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()
        state[f"workflow_c_progress_{scope}"] = {"financial_hash": digest, "source_ready": True}
        self.assertEqual(current()[:2], (7, "AI 기업분석 실행"))
        state[f"workflow_c_progress_{scope}"]["complete"] = True
        state["company_analysis_result"] = {"status": "success", "analysis_mode": "gemini", "company_scope": scope}
        self.assertEqual(current()[:2], (7, "AI 기업분석 완료"))
        fin["indicators"]["a"] = 2
        self.assertEqual(current()[0], 6)

    def test_compact_progress_avoids_repeated_current_stage_and_height_clipping(self):
        self.module.render_workflow_progress({}, "기업자료 업로드")
        self.assertNotIn("현재: 기업자료 준비", self.markups[-1])
        main = (ROOT / "main.py").read_text(encoding="utf-8")
        self.assertIn("flex-wrap: nowrap !important", main)
        self.assertIn("min-height: 56px !important", main)
        self.assertIn("min-height: 50px !important", main)
        self.assertIn("min-height: 30px !important", main)
        self.assertIn("line-height: 1.35 !important", main)

    def test_native_slots_keep_labels_together_and_refresh_independently(self):
        from unittest.mock import MagicMock
        slots = {"heading": MagicMock(), "links": [MagicMock() for _ in range(4)], "detail": MagicMock()}
        self.module.render_workflow_progress({}, "기업자료 업로드", target=slots)
        first = slots["links"][0].page_link.call_args
        self.assertEqual(first.kwargs["label"], "기업자료")
        self.assertIn("진행 중", first.kwargs["help"])
        self.assertIn("workflow-step-0-active", slots["heading"].markdown.call_args.args[0])
        self.assertNotIn(chr(92), first.kwargs["label"])
        self.assertIn("미선택", slots["heading"].markdown.call_args.args[0])
        slots["detail"].empty.assert_called_once()
        self.module.render_workflow_progress(self.base_state(), "분석 결과", target=slots)
        self.assertIn("공개테스트기업", slots["heading"].markdown.call_args.args[0])
        self.assertEqual(slots["links"][0].page_link.call_count, 2)
        self.assertIn("세부", slots["detail"].markdown.call_args.args[0])
        main = (ROOT / "main.py").read_text(encoding="utf-8")
        self.assertIn('progress_links = [column.empty() for column in progress_columns]', main)
        self.assertIn('progress_columns = st.columns(4, gap=None)', main)
        self.assertIn("white-space: nowrap !important", main)
        self.assertIn("flex-wrap: nowrap !important", main)

    def test_banner_reserves_heading_and_separates_button_rows(self):
        main = (ROOT / "main.py").read_text(encoding="utf-8")
        self.assertIn("padding-bottom: 4px", main)
        self.assertIn("clip-path: polygon", main)
        self.assertIn("max-width: 620px !important", main)
        self.assertIn("max-height: 33dvh !important", main)
        self.assertNotIn('style="height:8px;"', main)
        self.assertIn("row-gap: 6px !important", main)

    def test_analysis_detail_has_readable_text_and_reserved_height(self):
        main = (ROOT / "main.py").read_text(encoding="utf-8")
        self.assertIn(".workflow-detail strong", main)
        self.assertIn("overflow-y: auto !important", main)
        self.assertIn("font-size: clamp(.70rem, 3.25vw, .96rem) !important", main)
        self.assertIn("font-size: clamp(.60rem, 2.8vw, .78rem) !important", main)
        self.assertIn("text-align: right", main)

    def test_chevron_colors_follow_stage_state(self):
        visual = self.module.stage_visual_state
        self.assertEqual(visual(0, 1, "완료"), "done")
        self.assertEqual(visual(1, 1, "일부 완료"), "active")
        self.assertEqual(visual(2, 1, "대기"), "pending")
        self.assertEqual(visual(2, 3, "기록 있음"), "done")
        self.assertEqual(visual(3, 3, "확인 필요"), "active")

    def test_limited_outage_does_not_mark_ai_complete_but_allows_inspection(self):
        state = self.base_state()
        state["financial_analysis_result"] = {"status": "success", "company_scope": "company-1"}
        state["company_analysis_result"] = {"status": "success", "company_scope": "company-1",
                                            "analysis_mode": "fallback", "outage_limited": True}
        result = self.module.workflow_state(state)
        self.assertFalse(result["company"])
        self.assertTrue(result["limited_ready"])
        self.assertEqual(result["statuses"][1], "일부 완료")
        self.assertTrue(self.module.stage_link_enabled(2, 1, result))
        state["company_analysis_result"]["company_scope"] = "other"
        self.assertFalse(self.module.workflow_state(state).get("limited_ready"))

    def test_stage_links_allow_review_but_do_not_skip_prerequisites(self):
        result = self.module.workflow_state(self.base_state())
        enabled = self.module.stage_link_enabled
        self.assertTrue(enabled(0, 1, result))
        self.assertTrue(enabled(1, 0, result))
        self.assertFalse(enabled(2, 1, result))
        self.assertFalse(enabled(3, 1, result))
        result["financial"] = result["company"] = True
        self.assertTrue(enabled(2, 1, result))
        self.assertFalse(enabled(3, 2, result))
        result["inspection"] = True
        self.assertTrue(enabled(3, 2, result))
        self.assertTrue(enabled(1, 3, result))
        self.assertEqual(self.module.STAGE_ROUTES,
                         ("app_pages/upload.py", "app_pages/analysis.py",
                          "app_pages/inspection.py", "app_pages/report.py"))

    def test_sticky_progress_slot_refreshes_after_page_actions(self):
        main = (ROOT / "main.py").read_text(encoding="utf-8")
        self.assertIn("position: sticky !important", main)
        self.assertIn("background: var(--workflow-bg, #ffffff) !important", main)
        self.assertIn("isolation: isolate", main)
        self.assertIn('.st-key-workflow_sticky_shell', main)
        self.assertIn('st.container(key="workflow_sticky_shell", border=True)', main)
        source = (ROOT / "ui_progress.py").read_text(encoding="utf-8")
        self.assertIn('.page_link(', source)
        self.assertIn('disabled=not enabled', source)
        self.assertIn("target=progress_slot", main)
        self.assertIn("importlib.reload(ui_progress)", main)
        self.assertIn('PROGRESS_UI_VERSION', main)
        self.assertIn('progress_heading.caption("현재 단계: " + page_title)', main)
        self.assertEqual(main.count("\n_safe_workflow_progress()"), 2)
        self.assertLess(main.index("page.run()"), main.rindex("_safe_workflow_progress()"))

    def test_inspection_save_failure_keeps_report_path_and_answers(self):
        source = (ROOT / "app_pages" / "inspection.py").read_text(encoding="utf-8")
        self.assertIn('st.session_state["inspection_results"] = record', source)
        self.assertIn('with st.spinner("현장실사 내용을 저장하고 있습니다.', source)
        self.assertIn("온라인 저장은 완료되지 않았습니다", source)
        self.assertIn('render_next_step("app_pages/report.py"', source)
        # Do not silently retry POST inserts: that could duplicate saved answers.
        self.assertNotIn("for attempt in range", source)

    def test_inspection_questions_collapsed_but_form_inputs_retained(self):
        source = (ROOT / "app_pages" / "inspection.py").read_text(encoding="utf-8")
        self.assertIn('with st.expander(f"{index}. {display_question}", expanded=(index == 1)):', source)
        self.assertIn('st.text_area("현장실사 답변 및 확인 내용"', source)
        self.assertIn('entries.append({', source)
        import ast
        ast.parse(source)


if __name__ == "__main__":
    unittest.main()
