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
    """Build high-readability Korean PDF with structured tables and visual hierarchy."""
    report_text = _normalize_report_text(report_text)
    font_path = _find_korean_font()
    if not font_path:
        raise RuntimeError("한글 PDF 생성에 필요한 글꼴을 찾지 못했습니다. NanumGothic.ttf 배포 여부를 확인해 주세요.")

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_margins(left=15, top=15, right=15)
    pdf.add_font("KoreanFont", "", font_path)
    pdf.add_font("KoreanFont", "B", font_path)
    pdf.add_page()

    usable_w = pdf.w - pdf.l_margin - pdf.r_margin

    def paragraph(
        value: str,
        *,
        size: float = 9.5,
        bold: bool = False,
        line_height: float = 5.8,
        color=(25, 25, 30),
        indent: float = 0.0,
    ):
        pdf.set_x(pdf.l_margin + indent)
        pdf.set_font("KoreanFont", "B" if bold else "", size)
        pdf.set_text_color(*color)
        pdf.multi_cell(
            w=usable_w - indent,
            h=line_height,
            text=value,
            new_x="LMARGIN",
            new_y="NEXT",
            wrapmode="CHAR",
        )
        pdf.set_text_color(25, 25, 30)

    def flush_pdf_kv_table(kv_rows: list[tuple[str, str]]):
        if not kv_rows:
            return
        pdf.ln(1.5)
        pdf.set_x(pdf.l_margin)
        pdf.set_font("KoreanFont", "", 9.2)
        with pdf.table(
            col_widths=(48, usable_w - 48),
            line_height=5.6,
            padding=2.0,
            borders_layout="ALL",
        ) as table:
            hdr = table.row()
            pdf.set_font("KoreanFont", "B", 9.2)
            pdf.set_fill_color(232, 238, 247)
            pdf.set_text_color(20, 55, 115)
            hdr.cell("구분 항목")
            hdr.cell("분석 및 확인 내용")

            pdf.set_font("KoreanFont", "", 9.2)
            pdf.set_text_color(25, 25, 30)
            for idx, (k, v) in enumerate(kv_rows):
                row = table.row()
                pdf.set_fill_color(248, 250, 252) if idx % 2 == 0 else pdf.set_fill_color(255, 255, 255)
                row.cell(k)
                row.cell(v)
        pdf.set_x(pdf.l_margin)
        pdf.ln(2.5)

    # 상단 제목 및 구분선
    paragraph(
        f"[{company_name}] AI 기업진단 검토보고서 초안",
        size=15,
        bold=True,
        line_height=9,
        color=(20, 55, 115),
    )
    pdf.set_draw_color(20, 55, 115)
    pdf.set_line_width(0.5)
    pdf.line(pdf.l_margin, pdf.get_y() + 1, pdf.w - pdf.r_margin, pdf.get_y() + 1)
    pdf.ln(4)

    section_prefixes = ("1. ", "2. ", "3. ", "4. ", "5. ", "6. ")
    pending_kv: list[tuple[str, str]] = []

    for raw_line in report_text.splitlines():
        line = raw_line.strip()
        if not line:
            if not pending_kv:
                pdf.ln(2.0)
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

        if pending_kv:
            flush_pdf_kv_table(pending_kv)
            pending_kv.clear()

        if any(line.startswith(p) for p in section_prefixes):
            pdf.ln(3.5)
            paragraph(line, size=12, bold=True, line_height=7.5, color=(20, 55, 115))
            pdf.set_draw_color(205, 215, 230)
            pdf.set_line_width(0.3)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(1.5)
        elif any(line.startswith(p) for p in _SUB_PREFIXES):
            pdf.ln(2.0)
            paragraph(line, size=10.5, bold=True, line_height=6.5, color=(45, 85, 150))
        elif line in _EVAL_CATEGORIES:
            pdf.ln(1.8)
            paragraph(f"▪ {line}", size=10, bold=True, line_height=6.2, color=(30, 64, 125))
        elif line.startswith("※"):
            pdf.ln(1.0)
            paragraph(line, size=8.5, line_height=5.0, color=(105, 110, 120))
        elif line in _EVAL_CATEGORIES or ":" in line and len(line.split(":", 1)[0].strip()) <= 18 and not line.startswith(("1.", "2.", "3.")):
            paragraph(f"• {line}", size=9.5, line_height=5.6, indent=2.0)
        else:
            paragraph(line, size=9.5, line_height=5.8)

    if pending_kv:
        flush_pdf_kv_table(pending_kv)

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
