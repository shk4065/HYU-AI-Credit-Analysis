"""Bank of Korea ECOS annual corporate-finance benchmark (read-only).

Requires a separately issued ECOS_API_KEY. Only official annual rows with a
verifiable KSIC sector identifier and precise metric name are accepted.
Never fabricate an industry average or treat a selected peer as the population.
"""
import json
import math
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

STAT_TABLES = ("403Y016",) + tuple(f"503Y{i}" for i in range(101, 111))
API_ROOT = "https://ecos.bok.or.kr/api"
METRIC_NAMES = {
    "revenue_growth_rate": ("매출액증가율",),
    "operating_margin": ("매출액영업이익률", "매출액대영업이익률"),
    "debt_ratio": ("부채비율",),
    "current_ratio": ("유동비율",),
}
DISPLAY_NAMES = {
    "revenue_growth_rate": "매출액 증가율",
    "operating_margin": "영업이익률",
    "debt_ratio": "부채비율",
    "current_ratio": "유동비율",
}


class EcosError(Exception):
    """Safe diagnostic which never contains API keys."""


def _clean(value):
    return re.sub(r"[\s()\[\]·/･]", "", str(value or "")).lower()


def industry_groups(dart_industry_code):
    code = str(dart_industry_code or "").strip()
    if not re.fullmatch(r"\d{3,5}", code):
        return []
    return [f"C{code[:3]}", f"C{code[:2]}"]


def exact_sector_match(row, sector_code):
    """C301 must not match C3011 or combined group C301,2."""
    combined = " | ".join(str(row.get(k) or "") for k in row
                        if k.startswith("ITEM_NAME") or k.startswith("ITEM_CODE")
                        or k.startswith("STAT_NAME"))
    return bool(re.search(r"(?<![A-Za-z0-9])" + re.escape(sector_code)
                          + r"(?![0-9A-Za-z,])", combined, flags=re.I))


def metric_from_row(row):
    names = [_clean(row.get(k)) for k in row
             if k.startswith("ITEM_NAME") or k == "STAT_NAME"]
    candidates = [key for key, names_for_metric in METRIC_NAMES.items()
                  if any(any(name == _clean(metric) for metric in names_for_metric)
                         for name in names)]
    return candidates[0] if len(candidates) == 1 else None


def numeric(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(str(value).replace(",", "").strip())
    except (ValueError, TypeError):
        return None
    return number if math.isfinite(number) else None


def parse_official_rows(rows, year, industry_code):
    """Reject unavailable/ambiguous statistics rather than choose arbitrary rows."""
    matches = {}
    groups = industry_groups(industry_code)
    for row in rows:
        if not isinstance(row, dict) or str(row.get("TIME") or "") != str(year):
            continue
        if str(row.get("UNIT_NAME") or "").strip() not in ("%", "％", "퍼센트"):
            continue
        metric = metric_from_row(row)
        if not metric:
            continue
        level = next((c for c in groups if exact_sector_match(row, c)), None)
        if not level:
            continue
        value = numeric(row.get("DATA_VALUE"))
        if value is None:
            continue
        matches.setdefault((metric, level), []).append({
            "value": value, "table_code": str(row.get("STAT_CODE") or ""),
            "table_name": str(row.get("STAT_NAME") or ""),
            "series": "/".join(str(row.get(f"ITEM_NAME{i}") or "") for i in range(1, 5)),
            "year": str(year), "sector": level,
        })
    output = {}
    for metric in METRIC_NAMES:
        for level in groups:
            found = matches.get((metric, level), [])
            if len(found) == 1:
                output[metric] = found[0]
                break
            if len(found) > 1:
                break
    return output


def compare_to_sector(indicators, official_stats):
    own = indicators if isinstance(indicators, dict) else {}
    output = []
    for key, label in DISPLAY_NAMES.items():
        item = official_stats.get(key)
        left = numeric(own.get(key))
        if not item or left is None:
            continue
        output.append({
            "metric": label, "company": left, "sector": item["value"],
            "difference_pp": round(left - item["value"], 2),
            "sector_code": item["sector"],
            "table_code": item["table_code"],
            "year": item["year"],
        })
    return output


def _fetch_json(key, service, *segments):
    """ECOS requests only; never show the credential-bearing URL."""
    if not key or not re.fullmatch(r"[a-zA-Z0-9_-]{8,100}", str(key)):
        raise EcosError("ECOS API 인증키가 설정되지 않았거나 형식이 유효하지 않습니다.")
    parts = [service, key, "json", "kr"] + [str(x) for x in segments]
    url = API_ROOT + "/" + "/".join(quote(part, safe="") for part in parts)
    try:
        with urlopen(Request(url, headers={"User-Agent": "HYU-educational-benchmark/1.0"}), timeout=7) as response:
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise EcosError("한국은행 응답 크기가 초과되어 조회를 중단했습니다.")
        payload = json.loads(raw.decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError):
        raise EcosError("한국은행 ECOS 연결에 실패했습니다. 다시 조회해 주세요.") from None
    except (ValueError, UnicodeError):
        raise EcosError("한국은행 ECOS 응답을 해석하지 못했습니다.") from None
    if not isinstance(payload, dict):
        raise EcosError("ECOS 응답 형식이 올바르지 않습니다.")
    error = payload.get("RESULT") or {}
    if isinstance(error, dict) and error.get("CODE") not in (None, "INFO-000"):
        raise EcosError(f"ECOS API 응답 {str(error.get('CODE'))}. API 상태와 인증키를 확인해 주세요.")
    obj = payload.get(service) or {}
    if not isinstance(obj, dict):
        raise EcosError("해당 통계항목을 찾지 못했습니다.")
    inner = obj.get("RESULT") or {}
    if isinstance(inner, dict) and inner.get("CODE") not in (None, "INFO-000"):
        raise EcosError("한국은행에서 해당 통계자료를 제공하지 않습니다.")
    return obj


def fetch_ecos_sector_stats(key, year, industry_code, *, requester=_fetch_json):
    """Fetch official annual values. If ECOS changes layout, fail safely."""
    if not industry_groups(industry_code):
        raise EcosError("분석 기업의 공식 업종코드가 없어 업종 평균을 조회할 수 없습니다.")
    if not re.fullmatch(r"20\d\d", str(year)):
        raise EcosError("연간 회계연도를 확인해 주세요.")
    rows = []
    failed = 0
    started = time.monotonic()
    for table in STAT_TABLES:
        # Bound overall wait on unavailable ECOS tables, particularly on phones.
        if time.monotonic() - started > 25:
            break
        try:
            obj = requester(key, "StatisticSearch", 1, 1000, table, "A", year, year)
        except EcosError:
            failed += 1
            continue
        items = obj.get("row") or []
        if isinstance(items, list):
            rows.extend(item for item in items if isinstance(item, dict))
            if len(parse_official_rows(rows, year, industry_code)) == len(METRIC_NAMES):
                break
    results = parse_official_rows(rows, year, industry_code)
    if not results:
        suffix = " (일부 ECOS 통계표 장애 또는 산업 분류 차이 가능)" if failed else ""
        raise EcosError("공식 업종 재무비율을 검증 가능한 형태로 조회하지 못했습니다" + suffix + ".")
    return results
