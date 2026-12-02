"""Safely extract text from PDF, DOCX, HWPX, and TXT uploads.

Never execute macros, OCR images, or trust text as verified financial facts.
Only extracted text is returned; uploaded file bytes are not persisted.
"""
from io import BytesIO
from pathlib import Path
import zipfile
from xml.etree import ElementTree as ET

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_TEXT_CHARS = 2_000_000
MAX_ARCHIVE_UNCOMPRESSED = 50 * 1024 * 1024
SUPPORTED_EXTENSIONS = (".pdf", ".docx", ".hwpx", ".txt")


class DocumentReadError(ValueError):
    pass


def _archive(blob):
    try:
        archive = zipfile.ZipFile(BytesIO(blob))
        members = archive.infolist()
        if (len(members) > 3000 or
                sum(info.file_size for info in members) > MAX_ARCHIVE_UNCOMPRESSED or
                any(info.file_size > MAX_ARCHIVE_UNCOMPRESSED for info in members)):
            archive.close()
            raise DocumentReadError("문서의 압축 해제 크기가 허용 범위를 넘습니다.")
        return archive
    except (zipfile.BadZipFile, OSError) as exc:
        raise DocumentReadError("문서 압축 구조가 손상되었거나 올바르지 않습니다.") from None


def _txt(blob):
    for codec in ("utf-8-sig", "utf-16", "cp949"):
        try:
            text = blob.decode(codec)
            if "\x00" not in text:
                return text
        except UnicodeError:
            continue
    raise DocumentReadError("텍스트 인코딩을 확인할 수 없습니다. UTF-8로 다시 저장해 주세요.")


def _docx(blob):
    from docx import Document
    with _archive(blob) as archive:
        if "word/document.xml" not in archive.namelist():
            raise DocumentReadError("워드 문서 본문을 찾지 못했습니다.")
    try:
        document = Document(BytesIO(blob))
        # Preserve visual document order of paragraphs and table cells.
        from docx.oxml.ns import qn
        lines = []
        for block in document.element.body.iterchildren():
            if block.tag == qn("w:p"):
                text = "".join(t.text or "" for t in block.iter(qn("w:t")))
                if text.strip():
                    lines.append(text)
            elif block.tag == qn("w:tbl"):
                for row in block.iter(qn("w:tr")):
                    cells = []
                    for cell in row.iter(qn("w:tc")):
                        value = " ".join(
                            (t.text or "") for t in cell.iter(qn("w:t"))
                        ).strip()
                        cells.append(value)
                    if any(cells):
                        lines.append(" | ".join(cells))
        return "\n".join(lines)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise DocumentReadError("워드 문서의 내용을 해석하지 못했습니다.") from None


def _hwpx(blob):
    with _archive(blob) as archive:
        members = archive.namelist()
        if "mimetype" not in members or archive.read("mimetype") != b"application/hwp+zip":
            raise DocumentReadError("표준 HWPX 문서가 아닙니다. 한글에서 HWPX로 다시 저장해 주세요.")
        sections = sorted(
            (name for name in members if
             name.startswith("Contents/section") and name.endswith(".xml")),
            key=lambda name: int(name.rsplit("section", 1)[1].split(".", 1)[0])
            if name.rsplit("section", 1)[1].split(".", 1)[0].isdigit() else 0,
        )
        if not sections:
            raise DocumentReadError("HWPX 본문 구역을 찾지 못했습니다.")
        lines = []
        for name in sections:
            try:
                root = ET.fromstring(archive.read(name))
            except ET.ParseError:
                raise DocumentReadError("HWPX XML 본문을 읽을 수 없습니다.") from None
            # Each paragraph consists of many runs, each with hp:t.
            for para in root.iter():
                if para.tag.rsplit("}", 1)[-1] != "p":
                    continue
                chunks = [
                    item.text or "" for item in para.iter()
                    if item.tag.rsplit("}", 1)[-1] == "t"
                ]
                if chunks:
                    lines.append("".join(chunks))
        return "\n".join(lines)


def _pdf(blob):
    import fitz
    try:
        with fitz.open(stream=blob, filetype="pdf") as doc:
            return "\n".join(page.get_text("text", sort=True) for page in doc)
    except (RuntimeError, ValueError) as exc:
        raise DocumentReadError("PDF 문서 내용을 추출할 수 없습니다.") from None


def extract_document_text(blob, filename):
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentReadError("PDF, DOCX, HWPX, TXT 파일만 업로드할 수 있습니다.")
    if not blob or len(blob) > MAX_UPLOAD_BYTES:
        raise DocumentReadError("빈 파일이거나 파일 크기가 25MB를 초과합니다.")
    if ext == ".pdf":
        text = _pdf(blob)
    elif ext == ".docx":
        text = _docx(blob)
    elif ext == ".hwpx":
        text = _hwpx(blob)
    else:
        text = _txt(blob)
    if not text.strip():
        raise DocumentReadError(
            "읽을 수 있는 텍스트가 없습니다. 이미지 스캔 문서는 별도의 OCR이 필요합니다."
        )
    if len(text) > MAX_TEXT_CHARS:
        raise DocumentReadError("추출된 문서 내용이 너무 깁니다. 파일을 나누어 업로드해 주세요.")
    return text
