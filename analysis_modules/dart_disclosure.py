"""Read-only Open DART business-report document loader for C analysis.

Search the official annual disclosure list, then download a verified receipt's
original XML ZIP. Never write a document or token to Supabase or GitHub.
Original reports may be SGML/HTML rather than valid XML; extract only the
evidence-bearing '사업의 내용' section, and refuse ambiguous/empty extraction.
"""
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser

from analysis_modules.dart_api import DartError, _get, _json
from analysis_modules.dart_disclosure_relay import fetch_disclosure

MAX_ARCHIVE_BYTES = 25_000_000
MAX_MEMBER_BYTES = 38_000_000
MAX_EXTRACTED_CHARS = 65000
RECEIPT = re.compile(r"^\d{14}$")
CORP = re.compile(r"^\d{8}$")
HEADING_BUSINESS = re.compile(
    r"(?:^|\n)[ \t]*(?:II|Ⅱ|2)[ \t]*[.．]?[ \t]*사업의[ \t]*내용(?=[ \t\r\n]|$)", re.I
)
HEADING_FINANCE = re.compile(
    r"(?:^|\n)[ \t]*(?:III|Ⅲ|3)[ \t]*[.．]?[ \t]*재무에[ \t]*관한[ \t]*사항(?=[ \t\r\n]|$)", re.I
)


def annual_filings(key, corp_code, today=None):
    """Latest business reports, including amended filings, for one corporation."""
    if not CORP.fullmatch(str(corp_code)):
        raise DartError("DART 기업 고유번호가 올바르지 않습니다.")
    today = today or date.today()
    begin, end = f"{today.year - 5}0101", today.strftime("%Y%m%d")
    result = fetch_disclosure("list", key, corp_code=str(corp_code), **{"from": begin, "to": end})
    if result is None:
        result = _json(
            "list.json", key, corp_code=str(corp_code), bgn_de=begin, end_de=end,
            pblntf_ty="A", pblntf_detail_ty="A001", last_reprt_at="N",
            sort="date", sort_mth="desc", page_no="1", page_count="100",
        )
    elif str(result.get("status")) not in ("000", "013"):
        raise DartError(f"Open DART 공시검색 요청이 거부되었습니다. (상태 {str(result.get('status'))[:3]})")
    filings = []
    for row in result.get("list") or []:
        number = str(row.get("rcept_no") or "")
        name = str(row.get("report_nm") or "")
        report_corp = str(row.get("corp_code") or "")
        if not (RECEIPT.fullmatch(number) and report_corp == str(corp_code)
                and "사업보고서" in name and "철" not in str(row.get("rm") or "")):
            continue
        # Only accept clearly identified fiscal-year labels. For example,
        # [기재정정]사업보고서 (2025.12) or 사업보고서(2025.12).
        fiscal = re.search(r"사업보고서\s*[\(（]\s*(20\d{2})[.년/]", name)
        if fiscal is None:
            continue
        report_year = int(fiscal.group(1))
        filings.append({
            "rcept_no": number,
            "report_nm": name[:170],
            "rcept_dt": str(row.get("rcept_dt") or "")[:8],
            "corp_code": report_corp,
            "year": report_year,
            "url": "https://dart.fss.or.kr/dsaf001/main.do?rcpNo=" + number,
        })
    filings.sort(key=lambda row: (row["rcept_dt"], row["rcept_no"]), reverse=True)
    return filings[:30]


DISCLOSURE_SOURCE_VERSION = "2026-12-10-body-receipt-v1"


def _annual_period(filing):
    # Never infer that two reports in the same year have the same fiscal end.
    match = re.search(r"사업보고서\s*[\(（]\s*(20\d{2})[.년/]\s*(0?[1-9]|1[0-2])(?=[.월\s)）]|$)",
                      str(filing.get("report_nm") or ""))
    if match and int(match.group(1)) == filing.get("year"):
        return int(match.group(1)), int(match.group(2))
    return None


def _attachment_only(filing):
    name = str(filing.get("report_nm") or "").strip()
    # Only explicitly attachment-only amendments. Never skip a content
    # correction, a combined correction, or an unknown correction label.
    return bool(re.fullmatch(r"\[첨부정정\]\s*사업보고서\s*[（(][^()（）]+[)）]\s*", name))


def business_body_filing(selected, filings, corp_code, expected_year=None):
    """Resolve attachment-only correction to newest same-period body filing."""
    if not isinstance(selected, dict) or selected.get("corp_code") != str(corp_code):
        raise DartError("선택한 공시의 기업번호가 일치하지 않습니다.")
    if expected_year is not None and selected.get("year") != expected_year:
        raise DartError("선택한 공시의 회계연도가 일치하지 않습니다.")
    if not RECEIPT.fullmatch(str(selected.get("rcept_no") or "")):
        raise DartError("공시 접수번호가 올바르지 않습니다.")
    if not _attachment_only(selected):
        return selected
    period = _annual_period(selected)
    if period is None:
        return selected
    def order(row):
        return str(row.get("rcept_dt") or ""), str(row.get("rcept_no") or "")
    earlier = sorted((row for row in filings if isinstance(row, dict)
                      and row.get("corp_code") == str(corp_code)
                      and RECEIPT.fullmatch(str(row.get("rcept_no") or ""))
                      and row.get("year") == selected.get("year")
                      and _annual_period(row) == period
                      and order(row) < order(selected)), key=order, reverse=True)
    # Consecutive attachment corrections can be skipped, but the first
    # non-attachment filing is authoritative, including content corrections.
    return next((row for row in earlier if not _attachment_only(row)), selected)


def download_selected_business_source(key, corp_code, selected, filings, expected_year=None):
    body = business_body_filing(selected, filings, corp_code, expected_year)
    source = download_business_source(key, corp_code, body, expected_year=expected_year)
    if body["rcept_no"] != selected["rcept_no"]:
        source["selected_rcept_no"] = selected["rcept_no"]
        source["attachment_correction_receipt"] = selected["rcept_no"]
        source["attachment_correction_url"] = "https://dart.fss.or.kr/dsaf001/main.do?rcpNo=" + selected["rcept_no"]
        source["source_name"] += " (첨부정정 별도 확인)"
        source["source_text"] = (
            "자료 범위: 첨부정정 공시와 같은 회계기간의 사업보고서 본문입니다. "
            "첨부정정 문서는 분석에 포함하지 않았습니다. 최신 첨부는 별도로 확인해야 합니다.\n"
            + source["source_text"]
        )
    return source


class _DisclosureText(HTMLParser):
    """Streaming-ish plain-text extraction from Korean DART SGML/HTML."""
    BREAKS = frozenset((
        "p", "div", "br", "tr", "td", "th", "h1", "h2", "h3", "h4",
        "section", "title", "li", "table", "document", "body",
    ))

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.fragments = []
        self.excluded = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.excluded += 1
        if not self.excluded and tag in self.BREAKS:
            self.fragments.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.excluded = max(0, self.excluded - 1)
        if not self.excluded and tag in self.BREAKS:
            self.fragments.append("\n")

    def handle_data(self, data):
        if not self.excluded:
            self.fragments.append(data)

    def text(self):
        text = "".join(self.fragments).replace("\xa0", " ")
        text = re.sub(r"[ \t\r\f\v]+", " ", text)
        return re.sub(r"\n[ \t]*\n+", "\n", text)


def _decode(raw):
    # Document XML is commonly EUC-KR/CP949, and may also be UTF-8.
    encoding_match = re.search(rb"encoding\s*=\s*['\"]([^'\"]+)['\"]", raw[:200], re.I)
    declared = encoding_match.group(1).decode("ascii", "ignore") if encoding_match else ""
    encodings = [declared, "utf-8-sig", "cp949", "euc-kr"]
    for encoding in encodings:
        if not encoding:
            continue
        if encoding.lower() in ("utf-16", "utf-16le", "utf-16be"):
            continue
        try:
            return raw.decode(encoding)
        except (LookupError, UnicodeError):
            pass
    raise DartError("DART 사업보고서 원문 문자 인코딩을 해석하지 못했습니다.")


def _business_section(text):
    matches = list(HEADING_BUSINESS.finditer(text))
    candidates = []
    for match in matches:
        finance = HEADING_FINANCE.search(text, match.end())
        end = finance.start() if finance else min(len(text), match.end() + 450000)
        excerpt = text[match.start():end].strip()
        # Reject a TOC-only heading: it has no narrative evidence.
        if len(excerpt) >= 600 and any(
            item in excerpt for item in ("제품", "서비스", "사업", "판매", "시장", "연구개발")
        ):
            candidates.append(excerpt)
    if not candidates:
        raise DartError(
            "사업보고서에서 '사업의 내용' 본문을 안전하게 추출하지 못했습니다. "
            "공시 원문을 열어 확인하거나 PDF 업로드를 이용해 주세요."
        )
    # Take the richest eligible section, never merge attachments/corporations.
    section = max(candidates, key=len)[:MAX_EXTRACTED_CHARS]
    return "II. 사업의 내용\n" + section


def extract_business_section(raw_zip):
    """Extract from one bounded official ZIP member; never execute embedded code."""
    if len(raw_zip) > MAX_ARCHIVE_BYTES:
        raise DartError("사업보고서 원본 다운로드 크기가 허용 범위를 초과했습니다.")
    if not zipfile.is_zipfile(io.BytesIO(raw_zip)):
        try:
            root = ET.fromstring(raw_zip)
            status = str(root.findtext("status") or "")
            message = {"010": "DART 인증키를 확인해 주세요.",
                       "013": "해당 공시 원문이 없습니다.",
                       "014": "DART 공시 원문 파일이 존재하지 않습니다.",
                       "020": "DART 호출 제한에 도달했습니다."}
            raise DartError(message.get(status, "DART 공시 원문을 내려받지 못했습니다."))
        except ET.ParseError:
            raise DartError("DART 공시 원문 응답이 ZIP 파일이 아닙니다.") from None
    try:
        with zipfile.ZipFile(io.BytesIO(raw_zip)) as archive:
            members = [x for x in archive.infolist()
                       if not x.is_dir() and x.filename.lower().endswith((".xml", ".htm", ".html"))]
            if not members or len(members) > 80:
                raise DartError("사업보고서 원문 ZIP의 문서 구성이 예상과 다릅니다.")
            # Prefer the main large disclosure document, not tiny attachments.
            members.sort(key=lambda x: x.file_size, reverse=True)
            errors = []
            for member in members[:6]:
                if not 500 <= member.file_size <= MAX_MEMBER_BYTES:
                    continue
                with archive.open(member) as handle:
                    raw = handle.read(MAX_MEMBER_BYTES + 1)
                if len(raw) > MAX_MEMBER_BYTES:
                    continue
                try:
                    parser = _DisclosureText()
                    parser.feed(_decode(raw))
                    selected = _business_section(parser.text())
                    if len(selected) > 650:
                        return selected
                except (DartError, UnicodeError, ValueError) as exc:
                    errors.append(type(exc).__name__)
            raise DartError(
                "공시 ZIP은 내려받았지만 사업내용 본문을 확인하지 못했습니다. "
                "공시 원문 링크를 확인하거나 PDF 업로드를 이용해 주세요."
            )
    except (zipfile.BadZipFile, OSError, RuntimeError, EOFError):
        raise DartError("DART 원본 ZIP을 읽지 못했습니다.") from None


def download_business_source(key, corp_code, filing, expected_year=None):
    """Return C-ready, source-labeled business narrative for a verified filing."""
    if not isinstance(filing, dict):
        raise DartError("공시 원본 선택 정보가 없습니다.")
    if str(filing.get("corp_code")) != str(corp_code):
        raise DartError("공시 원문 기업번호가 현재 선택 기업과 일치하지 않습니다.")
    receipt = str(filing.get("rcept_no", ""))
    if not RECEIPT.fullmatch(receipt):
        raise DartError("공시 접수번호가 올바르지 않습니다.")
    if expected_year is not None and int(filing.get("year") or 0) != int(expected_year):
        raise DartError(
            "B 재무분석 회계연도와 사업보고서 연도가 다릅니다. "
            "동일 연도의 공시를 선택해 주세요."
        )
    raw = fetch_disclosure("document", key, receipt=receipt)
    if raw is None:
        try:
            raw = _get("document.xml", key, rcept_no=receipt)
        except DartError as exc:
            raise DartError(
                "공시 목록은 확인됐지만 원문 ZIP을 중계하거나 직접 내려받지 못했습니다. "
                "공시 원문 링크에서 PDF를 확인할 수 있습니다. 직접 조회 오류: " + str(exc)
            ) from None
    narrative = extract_business_section(raw)
    heading = f"출처: DART 사업보고서 ({filing['year']}년) · 접수번호 {receipt}"
    return {
        "source_text": f"{heading}\n{narrative}",
        "source_name": f"DART 사업보고서 {filing['year']} · {receipt}",
        "rcept_no": receipt,
        "corp_code": str(corp_code),
        "year": int(filing["year"]),
        "url": "https://dart.fss.or.kr/dsaf001/main.do?rcpNo=" + receipt,
        "report_nm": str(filing.get("report_nm") or "사업보고서"),
    }
