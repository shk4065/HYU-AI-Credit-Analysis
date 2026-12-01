import io
import os
import zipfile
from xml.sax.saxutils import escape
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from fpdf import FPDF


def _find_korean_font() -> str | None:
    """Streamlit Cloud(Linux) 및 로컬 OS에서 사용 가능한 한글 TTF 폰트 탐색"""
    candidates = [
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


def generate_docx_bytes(report_text: str, company_name: str = "기업") -> bytes:
    """수정된 보고서 텍스트를 서식이 적용된 Word(.docx) 바이트로 변환"""
    doc = Document()

    style = doc.styles["Normal"]
    style.font.name = "맑은 고딕"
    style.font.size = Pt(10.5)

    title = doc.add_heading(f"[{company_name}] AI 기업진단 검토보고서 초안", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    section_prefixes = ("1. ", "2. ", "3. ", "4. ", "5. ", "6. ")
    sub_prefixes = (
        "재무 위험요인", "추가 확인사항", "사업 위험요인",
        "자료 검증사항", "5개 평가항목별", "사전 현장실사",
    )

    for raw_line in report_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line in ("AI 기업진단 지원 서비스", "기업 검토보고서 초안"):
            continue

        if any(line.startswith(p) for p in section_prefixes):
            h = doc.add_heading(line, level=1)
            for run in h.runs:
                run.font.color.rgb = RGBColor(20, 55, 115)
        elif any(line.startswith(p) for p in sub_prefixes):
            h2 = doc.add_heading(line, level=2)
            for run in h2.runs:
                run.font.color.rgb = RGBColor(45, 85, 150)
        elif line.startswith("※"):
            p = doc.add_paragraph(line)
            for run in p.runs:
                run.font.size = Pt(9.5)
                run.font.color.rgb = RGBColor(110, 110, 110)
        elif line.startswith("- "):
            doc.add_paragraph(line[2:].strip(), style="List Bullet")
        else:
            doc.add_paragraph(line)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.getvalue()


def generate_pdf_bytes(report_text: str, company_name: str = "기업") -> bytes:
    """수정된 보고서 텍스트를 한글 폰트가 적용된 PDF(.pdf) 바이트로 변환"""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    font_path = _find_korean_font()
    if font_path:
        pdf.add_font("KoreanFont", "", font_path)
        pdf.add_font("KoreanFont", "B", font_path)
        font_family = "KoreanFont"
    else:
        font_family = "Helvetica"

    pdf.set_font(font_family, "B", 16)
    pdf.cell(
        0, 12,
        f"[{company_name}] AI 기업진단 검토보고서 초안",
        new_x="LMARGIN", new_y="NEXT", align="C",
    )
    pdf.ln(4)

    section_prefixes = ("1. ", "2. ", "3. ", "4. ", "5. ", "6. ")
    sub_prefixes = (
        "재무 위험요인", "추가 확인사항", "사업 위험요인",
        "자료 검증사항", "5개 평가항목별", "사전 현장실사",
    )

    for raw_line in report_text.splitlines():
        line = raw_line.strip()
        if not line:
            pdf.ln(2.5)
            continue
        if line in ("AI 기업진단 지원 서비스", "기업 검토보고서 초안"):
            continue

        if any(line.startswith(p) for p in section_prefixes):
            pdf.ln(3)
            pdf.set_font(font_family, "B", 13)
            pdf.set_text_color(20, 55, 115)
            pdf.multi_cell(0, 8, line)
            pdf.set_text_color(0, 0, 0)
        elif any(line.startswith(p) for p in sub_prefixes):
            pdf.ln(1.5)
            pdf.set_font(font_family, "B", 11)
            pdf.set_text_color(45, 85, 150)
            pdf.multi_cell(0, 7, line)
            pdf.set_text_color(0, 0, 0)
        elif line.startswith("※"):
            pdf.set_font(font_family, "", 9)
            pdf.set_text_color(100, 100, 100)
            pdf.multi_cell(0, 5.5, line)
            pdf.set_text_color(0, 0, 0)
        else:
            pdf.set_font(font_family, "", 10)
            pdf.multi_cell(0, 6, line)

    return bytes(pdf.output())


def generate_hwpx_bytes(report_text: str, company_name: str = "기업") -> bytes:
    """한글(Hancom Office)에서 바로 열리고 편집되는 표준 개방형 한글 포맷(.hwpx) 생성"""
    paragraphs_xml = []
    full_lines = [f"[{company_name}] AI 기업진단 검토보고서 초안", ""] + report_text.splitlines()

    for line in full_lines:
        escaped_line = escape(line)
        paragraphs_xml.append(
            f'<hp:p paraPrIDRef="0" styleIDRef="0">'
            f'<hp:run charPrIDRef="0"><hp:t>{escaped_line}</hp:t></hp:run>'
            f'</hp:p>'
        )

    section_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<hs:sec xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph"
        xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section">
    {''.join(paragraphs_xml)}
</hs:sec>"""

    header_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<hh:head xmlns:hh="http://www.hancom.co.kr/hwpml/2011/head" version="1.4" secCnt="1">
    <hh:beginNum page="1" footnote="1" endnote="1" pic="1" tbl="1" equation="1"/>
</hh:head>"""

    content_hpf = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<opf:package xmlns:opf="http://www.idpf.org/2007/opf/" version="" unique-identifier="" id="">
    <opf:metadata>
        <opf:title>AI 기업진단 검토보고서</opf:title>
        <opf:language>ko</opf:language>
    </opf:metadata>
    <opf:manifest>
        <opf:item id="header" href="Contents/header.xml" media-type="application/xml"/>
        <opf:item id="section0" href="Contents/section0.xml" media-type="application/xml"/>
    </opf:manifest>
    <opf:spine>
        <opf:itemref idref="header" linear="yes"/>
        <opf:itemref idref="section0" linear="yes"/>
    </opf:spine>
</opf:package>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("mimetype", "application/hwp+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("Contents/header.xml", header_xml)
        zf.writestr("Contents/section0.xml", section_xml)
        zf.writestr("Contents/content.hpf", content_hpf)

    buf.seek(0)
    return buf.getvalue()
