# 기업 재무 위험 탐지 참고 기준
# 기업의 재무상태 분석을 위한 기본 참고값
CURRENT_RATIO_THRESHOLD = 100.0
DEBT_RATIO_THRESHOLD = 200.0
REVENUE_DECLINE_THRESHOLD = -20.0

def calculate_operating_margin(revenue, operating_profit):
    """매출액과 영업이익으로 영업이익률을 계산합니다."""

    if revenue is None or operating_profit is None:
        return None

    if revenue == 0:
        return None

    margin = (operating_profit / revenue) * 100

    return round(margin, 2)


# 가상 기업 테스트
result = calculate_operating_margin(10000000, 1000000)

print("영업이익률:", result, "%")


def calculate_revenue_growth(previous_revenue, current_revenue):
    """전년도 대비 매출액 증가율을 계산합니다."""

    if previous_revenue is None or current_revenue is None:
        return None

    if previous_revenue == 0:
        return None

    growth = (
        (current_revenue - previous_revenue)
        / previous_revenue
    ) * 100

    return round(growth, 2)


# 가상 기업 매출액 증가율 테스트
growth_result = calculate_revenue_growth(10000000, 12000000)

print("매출액 증가율:", growth_result, "%")


def calculate_debt_ratio(total_liabilities, total_equity):
    """부채총계와 자본총계로 부채비율을 계산합니다."""

    if total_liabilities is None or total_equity is None:
        return None

    # 자본총계가 0 이하이면 부채비율 해석 불가
    if total_equity <= 0:
        return None

    ratio = (total_liabilities / total_equity) * 100

    return round(ratio, 2)



def calculate_current_ratio(current_assets, current_liabilities):
    """유동자산과 유동부채로 유동비율을 계산합니다."""

    if current_assets is None or current_liabilities is None:
        return None

    if current_liabilities == 0:
        return None

    ratio = (current_assets / current_liabilities) * 100

    return round(ratio, 2)


# 가상 기업 테스트
debt_result = calculate_debt_ratio(12000000, 10000000)
current_result = calculate_current_ratio(15000000, 10000000)

print("부채비율:", debt_result, "%")
print("유동비율:", current_result, "%")


def analyze_financials(financial_data: dict) -> dict:
    """재무정보를 받아 주요 재무비율을 계산합니다."""

    result = {
        "status": "success",
        "company_name": financial_data.get("company_name"),
        "indicators": {
            "revenue_growth_rate": None,
            "operating_margin": None,
            "debt_ratio": None,
            "current_ratio": None
        },
        "risk_factors": [],
        "additional_checks": [],
        "errors": []
    }

    try:
        financials = financial_data.get("financials", [])

        if len(financials) < 2:
            result["status"] = "error"
            result["errors"].append(
                "재무비율 비교를 위해 2개년 자료가 필요합니다."
            )
            return result

        financials = sorted(
            financials,
            key=lambda x: x["year"]
        )

        previous = financials[-2]
        current = financials[-1]

        result["indicators"]["revenue_growth_rate"] = (
            calculate_revenue_growth(
                previous.get("revenue"),
                current.get("revenue")
            )
        )

        result["indicators"]["operating_margin"] = (
            calculate_operating_margin(
                current.get("revenue"),
                current.get("operating_profit")
            )
        )

        result["indicators"]["debt_ratio"] = (
            calculate_debt_ratio(
                current.get("total_liabilities"),
                current.get("total_equity")
            )
        )

        result["indicators"]["current_ratio"] = (
            calculate_current_ratio(
                current.get("current_assets"),
                current.get("current_liabilities")
            )
        )

    except Exception as error:
        result["status"] = "error"
        result["errors"].append(str(error))
      

    if result["status"] == "success":
        result["risk_factors"] = analyze_financial_risks(
            financial_data,
            result["indicators"]
        )

        result["additional_checks"] = generate_additional_checks(
            financial_data,
            result["risk_factors"]
        )

    return result


def analyze_financial_risks(data: dict, ratios: dict) -> list:
    """전기와 당기의 재무정보를 비교하여 주의사항을 도출합니다."""

    risks = []

    financials = data.get("financials", [])

    if not isinstance(financials, list) or not financials:
        return [{
            "item": "재무자료 부족",
            "result": "판단 불가",
            "reason": "분석할 연도별 재무자료가 없습니다."
        }]

    try:
        financials = sorted(
            financials,
            key=lambda x: x["year"]
        )
    except (KeyError, TypeError, ValueError):
        return [{
            "item": "기준연도 확인",
            "result": "판단 불가",
            "reason": "재무자료의 연도를 확인할 수 없습니다."
        }]

    current = financials[-1]
    previous = financials[-2] if len(financials) >= 2 else None

    

    # 재무상태표 정합성 검증
    for financial in financials:
        validation = validate_balance_sheet(financial)

        if validation["status"] == "warning":
            risks.append({
                "item": "재무데이터 정합성",
                "result": "회계등식 불일치",
                "reason": (
                    f"{financial['year']}년 자산총계와 "
                    "부채·자본 합계가 일치하지 않습니다. "
                    f"차이: {validation['difference']:,}"
                )
            })



# 자본총계 0 이하 위험 확인
    total_equity = current.get("total_equity")

    if (
        isinstance(total_equity, (int, float))
        and total_equity <= 0
    ):
        risks.append({
            "item": "자본총계",
            "result": "완전자본잠식 위험",
            "reason": (
                "당기 자본총계가 0 이하로 "
                "부채비율을 정상적으로 해석할 수 없습니다."
            )
        })


    # 1. 매출액 감소 확인
    if previous is not None:
        prev_revenue = previous.get("revenue")
        curr_revenue = current.get("revenue")

        if (
            isinstance(prev_revenue, (int, float))
            and isinstance(curr_revenue, (int, float))
            and curr_revenue < prev_revenue
        ):
            risks.append({
                "item": "매출액",
                "result": "매출 감소",
                "reason": "전년도 대비 매출액이 감소했습니다."
            })

    # 2. 영업손실 확인
    operating_profit = current.get("operating_profit")

    if (
        isinstance(operating_profit, (int, float))
        and operating_profit < 0
    ):
        risks.append({
            "item": "영업이익",
            "result": "영업손실 발생",
            "reason": "당기 영업이익이 음수입니다."
        })

    # 3. 영업이익률 하락 확인
    if previous is not None:
        prev_margin = calculate_operating_margin(
            previous.get("revenue"),
            previous.get("operating_profit")
        )
        curr_margin = ratios.get("operating_margin")

        if (
            prev_margin is not None
            and curr_margin is not None
            and curr_margin < prev_margin
        ):
            risks.append({
                "item": "영업이익률",
                "result": "영업이익률 하락",
                "reason": (
                    f"전기 {prev_margin}%에서 "
                    f"당기 {curr_margin}%로 하락했습니다."
                )
            })

    # 4. 부채비율 상승 확인
    if previous is not None:
        prev_debt = calculate_debt_ratio(
            previous.get("total_liabilities"),
            previous.get("total_equity")
        )
        curr_debt = ratios.get("debt_ratio")

        if (
            prev_debt is not None
            and curr_debt is not None
            and curr_debt > prev_debt
        ):
            risks.append({
                "item": "부채비율",
                "result": "부채비율 상승",
                "reason": (
                    f"전기 {prev_debt}%에서 "
                    f"당기 {curr_debt}%로 상승했습니다."
                )
            })

    # 높은 부채비율 확인
    debt_ratio = ratios.get("debt_ratio")

    if (
        debt_ratio is not None
        and debt_ratio >= DEBT_RATIO_THRESHOLD
    ):
        risks.append({
            "item": "부채비율",
            "result": "높은 부채비율",
            "reason": (
                f"당기 부채비율이 {debt_ratio}%로 "
                f"참고 기준 {DEBT_RATIO_THRESHOLD}% 이상입니다."
            )
        })

    # 매출액 급감 확인
    revenue_growth = ratios.get("revenue_growth_rate")

    if (
        revenue_growth is not None
        and revenue_growth <= REVENUE_DECLINE_THRESHOLD
    ):
        risks.append({
            "item": "매출액 증가율",
            "result": "매출액 급감",
            "reason": (
                f"당기 매출액 증가율이 {revenue_growth}%로 "
                f"참고 기준 {REVENUE_DECLINE_THRESHOLD}% 이하입니다."
            )
        })



    # 단기 유동성 위험 확인
    current_ratio = ratios.get("current_ratio")

    if (
        current_ratio is not None
        and current_ratio < CURRENT_RATIO_THRESHOLD
    ):
        risks.append({
            "item": "유동비율",
            "result": "단기 유동성 위험",
            "reason": (
                f"당기 유동비율이 {current_ratio}%로 "
                f"{CURRENT_RATIO_THRESHOLD}% 미만입니다."
            )
        })

    # 5. 유동비율 하락 확인
    if previous is not None:
        prev_current = calculate_current_ratio(
            previous.get("current_assets"),
            previous.get("current_liabilities")
        )
        curr_current = ratios.get("current_ratio")

        if (
            prev_current is not None
            and curr_current is not None
            and curr_current < prev_current
        ):
            risks.append({
                "item": "유동비율",
                "result": "유동비율 하락",
                "reason": (
                    f"전기 {prev_current}%에서 "
                    f"당기 {curr_current}%로 하락했습니다."
                )
            })

    # 재무비율 산출 불가 항목 확인
    indicator_names = {
        "revenue_growth_rate": "매출액 증가율",
        "operating_margin": "영업이익률",
        "debt_ratio": "부채비율",
        "current_ratio": "유동비율",
    }

    unavailable = [
        name
        for key, name in indicator_names.items()
        if ratios.get(key) is None
    ]

    if unavailable:
        risks.append({
            "item": "재무자료 확인",
            "result": "재무비율 산출 불가",
            "reason": (
                "자료 누락 또는 산출 조건 미충족: "
                + ", ".join(unavailable)
            )
        })


    risks.extend(analyze_financial_trends(financials))

    return risks

def generate_additional_checks(data: dict, risks: list) -> list:
    """발견된 재무 위험요인에 따른 추가 확인사항을 생성합니다."""

    checks = []

    check_rules = {
        "재무비율 산출 불가": "누락된 재무항목과 재무비율 산출 조건을 확인하세요.",
        "높은 부채비율": "차입금 구성과 재무구조 및 채무 상환계획을 확인하세요.",
        "매출액 급감": "매출 급감 원인과 주요 거래처 변동 및 매출 회복 가능성을 확인하세요.",
        "단기 유동성 위험": "단기 채무 상환능력과 현금흐름 및 자금조달계획을 확인하세요.",
        "2년 연속 매출 감소": "지속적인 매출 감소 원인과 매출 회복계획을 확인하세요.",
        "3개년 연속 영업손실": "누적 영업손실 원인과 사업 지속가능성 및 수익성 개선계획을 확인하세요.",
        "회계등식 불일치": "원본 재무제표의 자산·부채·자본 금액과 표시 단위를 재확인하세요.",
        "완전자본잠식 위험": "자본잠식 여부와 자본확충 및 재무구조 개선계획을 확인하세요.",
        "매출 감소": "매출 감소 원인과 주요 거래처 변동을 확인하세요.",
        "영업손실 발생": "영업손실 원인과 수익성 개선계획을 확인하세요.",
        "영업이익률 하락": "영업이익률 하락 원인과 원가구조 변화를 확인하세요.",
        "부채비율 상승": "차입금 증가 원인과 상환계획을 확인하세요.",
        "유동비율 하락": "단기 유동성 확보계획과 자금수지를 확인하세요."
    }

    for risk in risks:
        if not isinstance(risk, dict):
            continue

        risk_name = risk.get("result")

        if risk_name in check_rules:
            check = check_rules[risk_name]

            if check not in checks:
                checks.append(check)

    return checks


def validate_balance_sheet(
    financial: dict,
    tolerance: float = 0,
) -> dict:
    """자산·부채·자본의 회계등식 일치 여부를 검증합니다."""
    import math

    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("허용 오차는 0 이상이어야 합니다.")

    assets = financial.get("total_assets")
    liabilities = financial.get("total_liabilities")
    equity = financial.get("total_equity")

    values = [assets, liabilities, equity]

    if any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        for value in values
    ):
        return {
            "status": "unavailable",
            "difference": None,
            "message": "재무자료 누락 또는 오류로 검증할 수 없습니다."
        }

    difference = assets - (liabilities + equity)

    if abs(difference) > tolerance:
        return {
            "status": "warning",
            "difference": difference,
            "message": "자산총계와 부채·자본 합계가 일치하지 않습니다."
        }

    return {
        "status": "success",
        "difference": difference,
        "message": "회계등식이 일치합니다."
    }


def analyze_financial_trends(financials: list) -> list:
    """최근 3개년 재무정보에서 지속적인 위험 추세를 탐지합니다."""
    import math

    risks = []

    if len(financials) < 3:
        return risks

    recent = sorted(
        financials, key=lambda x: x["year"]
    )[-3:]

    years = [int(row["year"]) for row in recent]

    # 연속된 3개년 자료인지 확인
    if years[1] - years[0] != 1 or years[2] - years[1] != 1:
        return risks

    revenues = [row.get("revenue") for row in recent]
    profits = [row.get("operating_profit") for row in recent]

    def valid_numbers(values):
        return all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            for value in values
        )

    # 2년 연속 매출 감소
    if valid_numbers(revenues):
        if revenues[0] > revenues[1] > revenues[2]:
            risks.append({
                "item": "매출액 추세",
                "result": "2년 연속 매출 감소",
                "reason": (
                    f"{years[0]}년부터 {years[2]}년까지 "
                    "매출액이 지속적으로 감소했습니다."
                )
            })

    # 3개년 연속 영업손실
    if valid_numbers(profits):
        if all(profit < 0 for profit in profits):
            risks.append({
                "item": "영업이익 추세",
                "result": "3개년 연속 영업손실",
                "reason": "최근 3개년 모두 영업손실이 발생했습니다."
            })

    return risks

