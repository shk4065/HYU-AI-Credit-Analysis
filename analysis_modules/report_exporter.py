import io
import os
import re
import zipfile
from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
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


def generate_docx_bytes(report_text: str, company_name: str = "기업") -> bytes:
    """수정된 보고서 텍스트를 서식이 적용된 Word(.docx) 바이트로 변환"""
    report_text = _normalize_report_text(report_text)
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
    """Build Korean PDF without leaking horizontal cursor positions between lines."""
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

    # multi_cell() normally leaves X at the right edge (version-dependent).
    # Reset both X and Y after EVERY paragraph, even for section headings.
    def paragraph(value: str, *, size: float = 10, bold: bool = False,
                  line_height: float = 6, color=(0, 0, 0)):
        pdf.set_x(pdf.l_margin)
        pdf.set_font("KoreanFont", "B" if bold else "", size)
        pdf.set_text_color(*color)
        pdf.multi_cell(
            w=pdf.w - pdf.l_margin - pdf.r_margin,
            h=line_height,
            text=value,
            new_x="LMARGIN", new_y="NEXT", wrapmode="CHAR",
        )
        pdf.set_text_color(0, 0, 0)

    paragraph(f"[{company_name}] AI 기업진단 검토보고서 초안",
              size=16, bold=True, line_height=10, color=(20, 55, 115))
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
            paragraph(line, size=13, bold=True, line_height=8, color=(20, 55, 115))
        elif any(line.startswith(p) for p in sub_prefixes):
            pdf.ln(1.5)
            paragraph(line, size=11, bold=True, line_height=7, color=(45, 85, 150))
        elif line.startswith("※"):
            paragraph(line, size=9, line_height=5.5, color=(100, 100, 100))
        else:
            paragraph(line)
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
