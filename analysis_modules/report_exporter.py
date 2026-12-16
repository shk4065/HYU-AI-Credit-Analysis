import io
import os
import re
import zipfile
from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from fpdf import FPDF


def _normalize_report_text(report_text: str) -> str:
    """DOCX, PDF, HWPX 내보내기 전 공통 표기 디테일 정리."""
    # 1. 직원 수 천 단위 콤마 및 '명' 단위 통일 (예: '직원 수: 22438' -> '직원 수: 22,438명')
    def _format_emp(match):
        digits = match.group(1)
        return f"직원 수: {int(digits):,}명"

    text = re.sub(r"직원 수:\s*(\d+)(?!\d|,|명)", _format_emp, report_text)

    # 2. 보완·검증 요인 부재 안내 문구 일괄 통일
    text = re.sub(
        r"보완·검증 요인:\s*(?:기업별 보완요인\s*)?자료에서 확인되지 않음(?:\s*—\s*추가 검증 필요)?",
        "보완·검증 요인: 자료에서 확인되지 않음 — 추가 검증 필요",
        text,
    )
    return text


def _find_korean_font() -> str | None:
    """Streamlit Cloud(Linux) 및 로컬 OS에서 사용 가능한 한글 TTF 폰트 탐색"""
    candidates = [
        str(Path(__file__).resolve().parents[1] / "assets" / "NanumGothic.ttf"),
        "assets/NanumGothic.ttf",
        "NanumGothic.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "C:/Windows/Fonts/malgun.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


# 표로 묶어서 보여줄 주요 키(Key) 목록 (1. 기본정보 / 2. 재무분석)
_TABLE_KEYS = (
    "업종", "설립일", "직원 수", "직원 수 기준일",
    "매출액 증가율", "영업이익률", "부채비율", "유동비율",
)

# 3. 기업 사업 분석의 5개 평가항목 소제목
_EVAL_CATEGORIES = (
    "제품·서비스", "사업모델", "기술 경쟁력", "시장 경쟁력", "성장 가능성",
)

# 섹션 내부 소제목
_SUB_PREFIXES = (
    "재무 위험요인", "추가 확인사항", "사업 위험요인",
    "자료 검증사항", "5개 평가항목별", "사전 현장실사",
    "사전 확인 질문", "AI 분석에서 제안한 추가 요청자료",
    "현장실사 추가 메모", "담당자 추가 요청자료",
)


def _set_docx_cell_shading(cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def _flush_docx_kv_table(doc: Document, kv_rows: list[tuple[str, str]]) -> None:
    """연속된 '항목: 값' 쌍을 2단 그리드 표로 출력"""
    if not kv_rows:
        return
    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"

    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = "구분 항목"
    hdr_cells[1].text = "분석 및 확인 내용"
    for cell in hdr_cells:
        _set_docx_cell_shading(cell, "E8EEF7")
        for p in cell.paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(9.5)
                r.font.color.rgb = RGBColor(20, 55, 115)

    for k, v in kv_rows:
        row_cells = table.add_row().cells
        row_cells[0].text = k
        row_cells[1].text = v
        _set_docx_cell_shading(row_cells[0], "F8FAFC")
        for p in row_cells[0].paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(9.5)
        for p in row_cells[1].paragraphs:
            for r in p.runs:
                r.font.size = Pt(9.5)

    doc.add_paragraph("")


def generate_docx_bytes(report_text: str, company_name: str = "기업") -> bytes:
    """수정된 보고서 텍스트를 표와 위계 서식이 적용된 Word(.docx) 바이트로 변환"""
    report_text = _normalize_report_text(report_text)
    doc = Document()

    style = doc.styles["Normal"]
    style.font.name = "맑은 고딕"
    style.font.size = Pt(10.0)
    style.paragraph_format.space_after = Pt(4)
    style.paragraph_format.line_spacing = 1.25

    title = doc.add_heading(f"[{company_name}] AI 기업진단 검토보고서 초안", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    section_prefixes = ("1. ", "2. ", "3. ", "4. ", "5. ", "6. ")
    pending_kv: list[tuple[str, str]] = []

    for raw_line in report_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line in ("AI 기업진단 지원 서비스", "기업 검토보고서 초안") or line.startswith(f"[{company_name}] AI 기업진단"):
            continue

        # 표 대상 키-값 항목 수집
        kv_matched = False
        if ":" in line and not line.startswith(("1.", "2.", "3.", "4.", "5.", "6.", "※")):
            k_part, v_part = line.split(":", 1)
            k_clean = k_part.strip()
            if k_clean in _TABLE_KEYS:
                pending_kv.append((k_clean, v_part.strip()))
                kv_matched = True
        if kv_matched:
            continue

        # 표 버퍼가 쌓여 있으면 먼저 출력
        if pending_kv:
            _flush_docx_kv_table(doc, pending_kv)
            pending_kv.clear()

        if any(line.startswith(p) for p in section_prefixes):
            h = doc.add_heading(line, level=1)
            h.paragraph_format.space_before = Pt(12)
            for run in h.runs:
                run.font.color.rgb = RGBColor(20, 55, 115)
        elif any(line.startswith(p) for p in _SUB_PREFIXES):
            h2 = doc.add_heading(line, level=2)
            h2.paragraph_format.space_before = Pt(8)
            for run in h2.runs:
                run.font.size = Pt(11.5)
                run.font.color.rgb = RGBColor(45, 85, 150)
        elif line in _EVAL_CATEGORIES:
            p_cat = doc.add_paragraph()
            p_cat.paragraph_format.space_before = Pt(6)
            p_cat.paragraph_format.space_after = Pt(2)
            r_cat = p_cat.add_run(f"▪ {line}")
            r_cat.bold = True
            r_cat.font.size = Pt(10.5)
            r_cat.font.color.rgb = RGBColor(30, 64, 125)
        elif line.startswith("※"):
            p = doc.add_paragraph(line)
            for run in p.runs:
                run.font.size = Pt(9.0)
                run.font.color.rgb = RGBColor(105, 110, 120)
        elif line.startswith("- "):
            doc.add_paragraph(line[2:].strip(), style="List Bullet")
        elif ":" in line and len(line.split(":", 1)[0].strip()) <= 18 and not line.startswith(("1.", "2.", "3.")):
            # 일반 '라벨: 내용' 줄은 앞 라벨만 볼드 강조
            label, body = line.split(":", 1)
            p = doc.add_paragraph()
            r_lbl = p.add_run(f"{label.strip()}: ")
            r_lbl.bold = True
            r_lbl.font.color.rgb = RGBColor(40, 45, 55)
            p.add_run(body.strip())
        else:
            doc.add_paragraph(line)

    if pending_kv:
        _flush_docx_kv_table(doc, pending_kv)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.getvalue()


def generate_pdf_bytes(report_text: str, company_name: str = "기업") -> bytes:
    """표지 헤더, 번호 배지, 재무비율 카드가 적용된 한글 PDF 보고서를 만든다."""
    report_text = _normalize_report_text(report_text)
    font_path = _find_korean_font()
    if not font_path:
        raise RuntimeError("한글 PDF 생성에 필요한 글꼴을 찾지 못했습니다. NanumGothic.ttf 배포 여부를 확인해 주세요.")

    NAVY, BLUE, CYAN = (11, 31, 77), (29, 78, 216), (34, 211, 238)
    INK, GRAY, PALE = (30, 41, 59), (100, 116, 139), (241, 245, 249)

    class ReportPDF(FPDF):
        def footer(self):
            self.set_y(-12)
            self.set_font("KoreanFont", "", 7.5)
            self.set_text_color(*GRAY)
            self.cell(0, 5, f"AI 기업진단 지원 서비스  ·  담당자 검토용 초안  ·  {self.page_no()} / {{nb}}", align="C")

    pdf = ReportPDF()
    pdf.add_font("KoreanFont", "", font_path)
    pdf.add_font("KoreanFont", "B", font_path)
    pdf.set_margins(left=16, top=16, right=16)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    width = pdf.w - 32

    def text(value, size=9.3, color=INK, indent=0, height=5.25):
        pdf.set_font("KoreanFont", "", size)
        pdf.set_text_color(*color)
        pdf.set_x(16 + indent)
        pdf.multi_cell(width - indent, height, value, new_x="LMARGIN", new_y="NEXT", wrapmode="CHAR")

    def room(limit):
        if pdf.get_y() > limit:
            pdf.add_page()

    date_match = re.search(r"^작성일:[ \t]*(.+)$", report_text, re.M)
    date = date_match[1].strip() if date_match else ""

    # 표지 헤더
    pdf.set_fill_color(*NAVY)
    pdf.rect(0, 0, pdf.w, 48, "F")
    pdf.set_fill_color(*CYAN)
    pdf.rect(0, 48, pdf.w, 1.6, "F")
    pdf.set_text_color(*CYAN)
    pdf.set_font("KoreanFont", "", 9)
    pdf.set_xy(16, 11)
    pdf.cell(0, 5, "AI CREDIT ANALYSIS REPORT")
    name_size = 23
    pdf.set_font("KoreanFont", "B", name_size)
    while name_size > 10 and pdf.get_string_width(company_name) > width - 2:
        name_size -= 1
        pdf.set_font("KoreanFont", "B", name_size)
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(16, 19)
    pdf.cell(0, 11, company_name)
    pdf.set_font("KoreanFont", "", 10)
    pdf.set_xy(16, 33)
    pdf.cell(0, 6, "기업 검토보고서 초안" + (f"   |   {date}" if date else ""))
    pdf.set_y(56)

    def section(number, title):
        room(245)
        pdf.ln(3.5)
        y = pdf.get_y()
        pdf.set_fill_color(*BLUE)
        pdf.rect(16, y, 9, 9, "F", round_corners=True, corner_radius=2)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("KoreanFont", "B", 11)
        pdf.set_xy(16, y)
        pdf.cell(9, 9, number.zfill(2), align="C")
        pdf.set_text_color(*NAVY)
        pdf.set_font("KoreanFont", "B", 13.5)
        pdf.set_xy(28, y)
        pdf.cell(0, 9, title)
        pdf.set_draw_color(226, 232, 240)
        pdf.line(16, y + 12, 16 + width, y + 12)
        pdf.set_y(y + 15)

    def subheading(value):
        room(258)
        pdf.ln(2.5)
        y = pdf.get_y()
        pdf.set_fill_color(*CYAN)
        pdf.rect(16, y + 1.2, 1.3, 4.6, "F")
        text(value, 10.6, NAVY, 4, 7)
        pdf.ln(0.8)

    ratios: list[tuple[str, str]] = []

    def flush_cards():
        if not ratios:
            return
        room(245)
        y = pdf.get_y() + 2
        card_w = (width - 9) / 4
        for i, (label, value) in enumerate(ratios):
            x = 16 + i * (card_w + 3)
            pdf.set_fill_color(*PALE)
            pdf.rect(x, y, card_w, 25, "F", round_corners=True, corner_radius=3)
            pdf.set_xy(x, y + 4)
            pdf.set_font("KoreanFont", "", 8.5)
            pdf.set_text_color(*GRAY)
            pdf.cell(card_w, 5, label, align="C")
            size = 17
            pdf.set_font("KoreanFont", "B", size)
            while size > 6 and pdf.get_string_width(value) > card_w - 4:
                size -= 0.5
                pdf.set_font("KoreanFont", "B", size)
            pdf.set_xy(x, y + 11)
            pdf.set_text_color(*BLUE)
            pdf.cell(card_w, 9, value, align="C")
        pdf.set_y(y + 29)
        ratios.clear()

    ratio_keys = ("매출액 증가율", "영업이익률", "부채비율", "유동비율")
    info_keys = ("업종", "설립일", "직원 수", "직원 수 기준일")
    current = None
    for raw_line in report_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = re.match(r"^([1-6])\. (기업 기본정보|재무 분석 결과|기업 사업 분석|현장실사 준비 및 결과|종합 검토 의견)$", line)
        if match:
            flush_cards()
            current = match[1]
            section(match[1], match[2])
            continue
        if current is None and (
            line in ("AI 기업진단 지원 서비스", "기업 검토보고서 초안")
            or line.startswith(("작성일:", "기업명:", f"[{company_name}] AI 기업진단"))
        ):
            continue

        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if current == "2" and key in ratio_keys and value:
            if len(ratios) == 4:
                flush_cards()
            ratios.append((key, value))
            continue
        flush_cards()
        if current == "1" and key in info_keys and value:
            room(270)
            y = pdf.get_y()
            pdf.set_font("KoreanFont", "", 8.8)
            pdf.set_text_color(*GRAY)
            pdf.set_xy(18, y)
            pdf.cell(34, 7, key)
            text(value, 9.3, INK, 38, 7)
        elif line.startswith(_SUB_PREFIXES):
            subheading(line)
        elif line in _EVAL_CATEGORIES:
            room(250)
            pdf.ln(2)
            pdf.set_fill_color(*PALE)
            pdf.rect(16, pdf.get_y(), width, 7.5, "F", round_corners=True, corner_radius=2)
            text(line, 10, BLUE, 4, 7.5)
            pdf.ln(0.8)
        elif line.startswith("※"):
            pdf.ln(1)
            text(line, 8, GRAY, 0, 4.6)
        elif line.startswith("- "):
            pdf.ln(1)
            text("●  " + line[2:], 9.5, NAVY, 3)
        elif re.match(r"^\d+\. 질문:", line):
            pdf.ln(2)
            text(line, 9.3, NAVY, 3)
        else:
            text(line, 9.3, INK, 6 if raw_line.startswith("  ") else 1)
            if len(line) > 150:
                pdf.ln(1.2)
    flush_cards()

    return bytes(pdf.output())


def generate_hwpx_bytes(report_text: str, company_name: str = "기업") -> bytes:
    """Use a standards-aware HWPX engine rather than hand-assembled invalid XML.

    python-hwpx provides a real Hancom-compatible package template, section
    properties, style references and manifest. Save to an in-memory stream only.
    """
    from hwpx import HwpxDocument

    report_text = _normalize_report_text(report_text)
    doc = HwpxDocument.new()
    doc.add_paragraph(f"[{company_name}] AI 기업진단 검토보고서 초안")
    for line in report_text.splitlines():
        # Retain blank lines and Korean source text without inventing details.
        doc.add_paragraph(line)
    stream = io.BytesIO()
    doc.save(stream)
    data = stream.getvalue()
    # Reject malformed output rather than handing users an unusable .hwpx.
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = set(archive.namelist())
        required = {
            "mimetype", "version.xml", "META-INF/container.xml",
            "Contents/header.xml", "Contents/section0.xml",
            "Contents/content.hpf",
        }
        if not required.issubset(names) or archive.read("mimetype") != b"application/hwp+zip":
            raise ValueError("HWPX 문서 필수 구성정보가 누락되었습니다.")
        if archive.testzip() is not None:
            raise ValueError("HWPX 압축 파일 무결성 확인에 실패했습니다.")
    return data
