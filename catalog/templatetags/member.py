"""상품 목록 표의 회원가 칸과 헤더 배너의 할인율에 쓰는 템플릿 필터.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
    {{ member_tier|discount_rate }}
"""

from django import template

from catalog import pricing

register = template.Library()


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 목록에 보일 회원가(원)를 계산한다."""
    return pricing.member_price(price, tier)


@register.filter
def discount_rate(tier):
    """회원 등급의 할인율(%)을 헤더 배너 문구에 넣는다."""
    return pricing.discount_rate(tier)
