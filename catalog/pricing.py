"""회원가 규칙: 할인율 읽기와 회원가 계산을 이 한 곳에 둔다.

뷰와 템플릿 필터는 이 두 함수를 부르기만 하고, 할인 숫자나 끝자리 처리를 직접 적지 않는다.
할인율은 부를 때마다 운영 설정에서 읽으므로 설정을 바꾸면 모든 화면이 따라간다.
"""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%)을 운영 설정에서 읽는다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def member_price(price, tier):
    """정가와 회원 등급으로 회원가(원)를 계산한다.

    일반 등급은 정가 그대로다. 그 밖의 등급은 정가 x (100 - 할인율) / 100에서 10원 미만을 버린다.
    """
    if tier == "basic":
        return price
    discounted = price * (100 - discount_rate(tier)) // 100
    return discounted - discounted % 10  # 10원 미만 버림(반올림이 아니다)
