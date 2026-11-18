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

    if total_equity == 0:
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
