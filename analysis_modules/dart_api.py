"""Read-only Open DART financial-account importer.

No Supabase writes; never print or persist the API key. All results are
provisional until a user verifies the DART filing.
"""
import io
import json
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

BASE = "https://opendart.fss.or.kr/api/"
MAX_BYTES = 25_000_000  # compressed HTTP download limit
MAX_XML_BYTES = 250_000_000  # separate decompressed corpCode XML limit
FIELDS = {
    "revenue": ({"ifrs-full_Revenue", "ifrs_Revenue", "ifrs-full_RevenueFromContractsWithCustomers", "ifrs_RevenueFromContractsWithCustomers"}, {"매출액", "매출", "영업수익", "수익(매출액)"}),
    "operating_profit": ({"dart_OperatingIncomeLoss", "ifrs-full_ProfitLossFromOperatingActivities"}, {"영업이익(손실)", "영업이익", "영업손익", "영업손실"}),
    "total_liabilities": ({"ifrs-full_Liabilities", "ifrs_Liabilities"}, {"부채총계"}),
    "total_equity": ({"ifrs-full_Equity", "ifrs_Equity"}, {"자본총계"}),
    "current_assets": ({"ifrs-full_CurrentAssets", "ifrs_CurrentAssets"}, {"유동자산", "유동자산합계", "유동자산총계", "유동자산(계)"}),
    "current_liabilities": ({"ifrs-full_CurrentLiabilities", "ifrs_CurrentLiabilities"}, {"유동부채", "유동부채합계", "유동부채총계", "유동부채(계)"}),
}

FIELD_LABELS = {
    "revenue": "매출액", "operating_profit": "영업이익", "total_liabilities": "부채총계",
    "total_equity": "자본총계", "current_assets": "유동자산", "current_liabilities": "유동부채",
}
# Supporting balance-sheet totals used only for exact arithmetic cross-checks.
_BALANCE_SUPPORT = {
    "total_assets": ({"ifrs-full_Assets", "ifrs_Assets"}, {"자산총계", "자산합계"}),
    "noncurrent_assets": ({"ifrs-full_NoncurrentAssets", "ifrs_NoncurrentAssets"}, {"비유동자산", "비유동자산합계"}),
    "noncurrent_liabilities": ({"ifrs-full_NoncurrentLiabilities", "ifrs_NoncurrentLiabilities"}, {"비유동부채", "비유동부채합계"}),
}
_CURRENT_FIELDS = {"current_assets", "current_liabilities"}


class DartError(ValueError):
    """Safe public-facing DART error without credential-bearing URL."""

def _dart_tls_context():
    """Verified HTTPS settings for DART's legacy TLS 1.2-only endpoint.

    Official Korean and English DART API hosts accepted TLS 1.2 with
    AES128-GCM-SHA256 and rejected a forced TLS 1.3 probe on 2026-12-10.
    Keep CA and hostname verification enabled (never CERT_NONE).
    """
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    # DART supports RSA AES-GCM TLS 1.2 suites; modern clients often
    # advertise only ECDHE suites by default. No weak/NULL/RC4 cipher.
    context.set_ciphers(
        "AES128-GCM-SHA256:AES256-GCM-SHA384:ECDHE-RSA-AES128-GCM-SHA256"
    )
    return context



def _get(endpoint, key, **params):
    """Fetch one DART resource and explain safe, actionable network failures."""
    if not key:
        raise DartError("DART 인증키가 설정되지 않았습니다.")
    # Supabase PostgreSQL's outbound TLS route is independently confirmed
    # to reach the official Open DART API while the Streamlit route times out.
    # Keep the original direct DART path as a fallback if the relay is down.
    if endpoint in ("company.json", "empSttus.json", "fnlttSinglAcntAll.json"):
        from analysis_modules.dart_relay_transport import fetch_official_dart_via_supabase
        relayed = fetch_official_dart_via_supabase(endpoint, key, params)
        if relayed is not None:
            return relayed
    query = urllib.parse.urlencode({"crtfc_key": key, **params})
    request = urllib.request.Request(
        BASE + endpoint + "?" + query,
        headers={"User-Agent": "HYU-AI-Credit-Analysis/1.0"},
    )
    # The large corporation-code ZIP is prone to transient Cloud timeouts.
    # Only retry connection or transient server errors, not invalid credentials.
    # The lightweight company.json call should fail promptly when DART is down.
    # A failed overview must not hang a guest's initial company selection.
    # Bulk directory discovery is optional; limit mobile blocking time.
    # Interactive C lookups should fail promptly so the user can choose a
    # different evidence source instead of waiting through two long retries.
    interactive_timeouts = {
        "company.json": 9, "corpCode.xml": 11, "list.json": 8, "document.xml": 15,
    }
    max_attempts = 1 if endpoint in interactive_timeouts else 2
    timeout = interactive_timeouts.get(endpoint, 25)
    context = _dart_tls_context()
    for attempt in range(max_attempts):
        try:
            with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
                data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise DartError("DART 응답 파일이 허용 크기를 초과했습니다.")
            return data
        except urllib.error.HTTPError as exc:
            status = exc.code
            if status in (429, 500, 502, 503, 504) and attempt + 1 < max_attempts:
                time.sleep(0.7)
                continue
            if status in (401, 403):
                raise DartError(
                    f"DART 서버가 접근을 거부했습니다(HTTP {status}). "
                    "API 인증키 또는 배포 서버 접근 제한을 확인해 주세요."
                ) from None
            if status == 429:
                raise DartError("DART 서버에서 요청을 제한했습니다(HTTP 429). 나중에 다시 시도해 주세요.") from None
            raise DartError(f"DART 서버 응답 오류(HTTP {status}). 잠시 후 다시 시도해 주세요.") from None
        except (urllib.error.URLError, TimeoutError, socket.timeout, OSError) as exc:
            if attempt + 1 < max_attempts:
                time.sleep(0.7)
                continue
            reason = getattr(exc, "reason", exc)
            if isinstance(reason, ssl.SSLCertVerificationError):
                raise DartError(
                    "DART HTTPS 인증서 검증에 실패했습니다. 인증서 검증을 끄지 않고 "
                    "배포 서버의 신뢰할 수 있는 인증서 구성을 점검해야 합니다."
                ) from None
            if isinstance(reason, ssl.SSLError):
                raise DartError(
                    "DART 보안 연결(TLS 1.2) 협상이 실패했습니다. "
                    "DART 접속 정책 또는 배포 서버 TLS 연결을 확인해 주세요."
                ) from None
            if isinstance(reason, (TimeoutError, socket.timeout)) or "timed out" in str(reason).lower():
                raise DartError(
                    "DART 서버 연결 시간이 초과되었습니다. 배포 서버에서 공시 API로의 연결이 지연되고 있습니다."
                ) from None
            raise DartError(
                f"DART 서버 네트워크 연결 실패({type(reason).__name__}). "
                "배포 서버의 외부 인터넷 연결 또는 DART API 상태를 확인해 주세요."
            ) from None


def _json(endpoint, key, **params):
    try:
        obj = json.loads(_get(endpoint, key, **params))
    except DartError:
        # DartError is a ValueError subclass: never swallow meaningful
        # HTTP/timeout/credential failures as a generic JSON parse error.
        raise
    except (UnicodeError, ValueError):
        raise DartError("DART 서버 응답의 JSON 형식을 읽을 수 없습니다.") from None
    if not isinstance(obj, dict):
        raise DartError("DART 응답 형식이 올바르지 않습니다.")
    if obj.get("status") != "000":
        message = {"013": "해당 조건의 공시 데이터가 없습니다.", "010": "DART 인증키를 확인해 주세요.",
                   "020": "DART 호출 제한에 도달했습니다. 나중에 다시 시도해 주세요."}.get(
                       str(obj.get("status")), "DART 조회에 실패했습니다.")
        raise DartError(message)
    return obj


def corporation_codes(key):
    """Stream the large DART corporation-list XML without retaining its tree."""
    raw = _get("corpCode.xml", key)
    if not zipfile.is_zipfile(io.BytesIO(raw)):
        try:
            body = ET.fromstring(raw)
            status = (body.findtext("status") or "").strip()
            message = {"010": "DART 인증키를 확인해 주세요.",
                       "020": "DART 호출 제한에 도달했습니다. 나중에 다시 시도해 주세요."}
            raise DartError(message.get(status, "DART 기업 목록을 내려받지 못했습니다. API 상태를 확인해 주세요."))
        except ET.ParseError:
            raise DartError("DART 기업 목록 응답이 ZIP 파일이 아닙니다.") from None

    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            xml_files = [info for info in archive.infolist()
                         if not info.is_dir() and info.filename.lower().endswith(".xml")]
            if len(xml_files) != 1 or not (0 < xml_files[0].file_size <= MAX_XML_BYTES):
                raise DartError("DART 기업 목록 XML 파일 구성이 예상과 다릅니다.")
            records = []
            with archive.open(xml_files[0]) as handle:
                parser = ET.iterparse(handle, events=("start", "end"))
                _, root = next(parser)
                for event, corp in parser:
                    if event != "end" or corp.tag != "list":
                        continue
                    code = (corp.findtext("corp_code") or "").strip()
                    name = (corp.findtext("corp_name") or "").strip()
                    stock = (corp.findtext("stock_code") or "").strip()
                    if re.fullmatch(r"\d{8}", code) and name:
                        records.append({"corp_code": code, "corp_name": name, "stock_code": stock})
                    root.clear()
            return records
    except (zipfile.BadZipFile, ET.ParseError, KeyError, StopIteration, OSError, RuntimeError):
        raise DartError("DART 기업 목록을 해석하지 못했습니다.") from None


def search_corporations(rows, query):
    query = re.sub(r"\s+", "", query or "").casefold()
    if len(query) < 2:
        return []
    found = [r for r in rows if query in re.sub(r"\s+", "", r["corp_name"]).casefold()]
    return sorted(found, key=lambda r: (r["corp_name"].replace(" ", "").casefold() != query,
                                        not bool(r["stock_code"]), r["corp_name"]))[:30]


def _amount(value):
    s = re.sub(r"[,\s]", "", str(value if value is not None else ""))
    if not s or s in ("-", "—"):
        return None
    if re.fullmatch(r"\(-?\d+\)", s):
        s = "-" + s[1:-1].lstrip("-")
    if not re.fullmatch(r"-?\d+", s):
        return None
    return int(s)


def _account_match(row, fields=FIELDS):
    """Prefer an exact official XBRL ID to an exact Korean account name."""
    section = row.get("sj_div")
    if section not in ("BS", "IS", "CIS"):
        return None, 0
    ident = str(row.get("account_id", "")).strip()
    name = re.sub(r"\s+", "", str(row.get("account_nm", "")))
    expected = (
        [field for field in fields if field not in ("revenue", "operating_profit")]
        if section == "BS" else [field for field in fields if field in ("revenue", "operating_profit")]
    )
    for field in expected:
        if ident in fields[field][0]:
            return field, 2
    # A known standard ID for a different metric must not be reclassified by a name.
    if any(ident in ids for ids, _ in {**FIELDS, **_BALANCE_SUPPORT}.values()):
        return None, 0
    for field in expected:
        if name in {re.sub(r"\s+", "", item) for item in fields[field][1]}:
            return field, 1
    return None, 0


def _account_key(row):
    return _account_match(row)[0]


def _best_candidates(candidates):
    """Return distinct amount pairs at the best evidence rank; never pick by order."""
    if not candidates:
        return {}
    best_rank = max(rank for rank, _, _ in candidates)
    return {pair: name for rank, pair, name in candidates if rank == best_rank}


def _balance_difference(total, noncurrent):
    if total is None or noncurrent is None:
        return None
    if any(t < n or n < 0 for t, n in zip(total, noncurrent)):
        return None
    return tuple(t - n for t, n in zip(total, noncurrent))


def _diagnose_rows(rows, basis, corp_code):
    """Aggregate safe diagnostic counts; never reveal values or credentials."""
    same_company = [r for r in rows if str(r.get("corp_code", "")) == str(corp_code)]
    same_basis = [r for r in same_company if r.get("fs_div") in (None, "", basis)]
    return {
        "received_rows": len(rows),
        "company_rows": len(same_company),
        "basis_rows": len(same_basis),
        "recognized_accounts": sum(bool(_account_key(r)) for r in same_basis),
        "amount_pairs": sum(
            bool(_account_key(r)) and _amount(r.get("frmtrm_amount")) is not None
            and _amount(r.get("thstrm_amount")) is not None
            for r in same_basis
        ),
        "available_bases": sorted({str(r.get("fs_div")) for r in same_company if r.get("fs_div") in ("CFS", "OFS")}),
        "basis_omitted_rows": sum(r.get("fs_div") in (None, "") for r in same_company),
    }


def make_draft(payload, year, basis, expected_corp_code):
    if payload.get("status") != "000":
        raise DartError("공시 재무정보를 불러오지 못했습니다.")
    if basis not in ("CFS", "OFS"):
        raise DartError("연결/별도 기준을 선택해 주세요.")
    # DART returns fs_div as a REQUEST filter, but full-financial response
    # items may omit the field entirely. Accept omission only for the basis
    # that was sent to the official endpoint, never a different explicit basis.
    rows = payload.get("list") or []
    diagnostic = _diagnose_rows(rows, basis, expected_corp_code)
    values = {}
    sources = {}
    candidates = {}
    support = {}
    ambiguous = set()
    derived = set()
    # Keep receipt number separate for arithmetic; never mix distinct filings.
    receipts = set()
    for row in rows:
        if row.get("corp_code") != expected_corp_code or row.get("fs_div") not in (None, "", basis):
            continue
        if str(row.get("bsns_year") or year) != str(year) or str(row.get("reprt_code") or "11011") != "11011":
            continue
        pair = (_amount(row.get("frmtrm_amount")), _amount(row.get("thstrm_amount")))
        if None in pair:
            continue
        field, rank = _account_match(row)
        if field:
            candidates.setdefault(field, []).append((rank, pair, str(row.get("account_nm", ""))))
        aux, aux_rank = _account_match(row, _BALANCE_SUPPORT)
        if aux:
            support.setdefault(aux, []).append((aux_rank, pair, str(row.get("account_nm", ""))))
        if (field or aux) and row.get("rcept_no"):
            receipts.add(str(row["rcept_no"]))
    for field, found in candidates.items():
        # Preserve the existing conflict protection for all other metrics.
        best = _best_candidates(found) if field in _CURRENT_FIELDS else {pair: name for _, pair, name in found}
        if len(best) == 1:
            pair, name = next(iter(best.items()))
            values[field], sources[field] = pair, name
        else:
            ambiguous.add(field)
    # When current totals are missing/conflicting, the same filing's verified
    # totals minus noncurrent totals can provide an exact independent check.
    # Never use this if receipt identifiers conflict or supporting rows conflict.
    if len(receipts) <= 1:
        aux_values = {}
        for field, found in support.items():
            best = _best_candidates(found)
            if len(best) == 1:
                aux_values[field] = next(iter(best))
        for field, total, noncurrent, source_name in (
            ("current_assets", aux_values.get("total_assets"), aux_values.get("noncurrent_assets"), "자산총계 − 비유동자산"),
            ("current_liabilities", values.get("total_liabilities"), aux_values.get("noncurrent_liabilities"), "부채총계 − 비유동부채"),
        ):
            if field in values:
                continue
            difference = _balance_difference(total, noncurrent)
            if difference is None:
                continue
            best = _best_candidates(candidates.get(field, []))
            if field in ambiguous and difference not in best:
                continue
            values[field] = difference
            if difference in best:
                sources[field] = best[difference] + " (합계 대조)"
            else:
                sources[field] = source_name + " (공시 금액 차감 계산)"
                derived.add(field)
            ambiguous.discard(field)
    missing = set(FIELDS) - set(values) - ambiguous
    warnings = []
    if missing:
        warnings.append("공시 금액 미확인: " + ", ".join(FIELD_LABELS[field] for field in sorted(missing))
                        + " · 해당 계정의 전기·당기 금액을 공시 원문에서 확인해 주세요.")
    if ambiguous:
        warnings.append("중복 계정의 금액 불일치: " + ", ".join(FIELD_LABELS[field] for field in sorted(ambiguous))
                        + " · 임의 반영하지 않았습니다.")
    if derived:
        warnings.append("공시 합계로 계산한 금액: " + ", ".join(FIELD_LABELS[field] for field in sorted(derived))
                        + " · 총계와 비유동 금액의 차이이며 원본을 확인해 주세요.")
    diagnostic["missing_fields"] = sorted(missing)
    diagnostic["ambiguous_fields"] = sorted(ambiguous)
    diagnostic["derived_fields"] = sorted(derived)
    if not values:
        if not rows:
            reason = "DART가 금액 행을 제공하지 않았습니다. 다른 회계연도를 선택해 주세요."
        elif not diagnostic["company_rows"]:
            reason = "DART 공시 응답의 기업번호가 선택한 기업과 일치하지 않습니다. 법인을 다시 선택해 주세요."
        elif not diagnostic["basis_rows"]:
            other = "별도(OFS)" if basis == "CFS" else "연결(CFS)"
            reason = f"선택한 재무제표 기준의 행이 없습니다. {other} 기준으로 다시 조회해 주세요."
        elif not diagnostic["recognized_accounts"]:
            reason = "해당 재무제표의 계정명이 현재 자동 인식 기준과 일치하지 않습니다. 다른 회계연도를 확인해 주세요."
        else:
            reason = "대상 계정의 전기·당기 금액이 없거나 동일 계정에 상충하는 수치가 있습니다. 다른 회계연도·기준을 시도해 주세요."
        raise DartError(reason)
    return {
        "previous_year": int(year) - 1,
        "current_year": int(year),
        "unit": "원",
        "basis": "연결" if basis == "CFS" else "별도",
        "values": {k: {"previous": str(v[0]), "current": str(v[1])} for k, v in values.items()},
        "sources": {k: {"file": "Open DART API", "page": name} for k, name in sources.items()},
        "warnings": warnings,
        "origin": "opendart",
        "corp_code": expected_corp_code,
        "report_code": "11011",
        "diagnostic": diagnostic,
    }


def fetch_annual_draft(key, corp_code, year, basis="CFS"):
    if not re.fullmatch(r"\d{8}", str(corp_code)):
        raise DartError("기업 고유번호가 잘못되었습니다.")
    if not (2015 <= int(year) <= 2100):
        raise DartError("조회 회계연도를 확인해 주세요.")
    payload = _json("fnlttSinglAcntAll.json", key, corp_code=corp_code,
                    bsns_year=str(year), reprt_code="11011", fs_div=basis)
    return make_draft(payload, year, basis, corp_code)
