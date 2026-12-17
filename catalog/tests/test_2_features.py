"""문제 2 회원가 회귀 테스트: 고치기 전후 모두 통과해야 한다.

맞다고 볼 값은 docs/rules-2.md의 업무 규칙(P1~P4)으로 계산한 값이다(지금 화면 값을 베끼지 않았다).
데이터는 notes/keep-2.md의 정답 데이터셋이고, 데이터셋 한 줄이 subTest 한 행이다.
골드 4,350원의 장바구니 금액은 지금 틀린 알려진 버그라 여기서 보지 않는다(재현 테스트 C1이 맡는다).
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier


# Given(모든 테스트): 할인율 일반 0%, 골드 10%. 운영팀이 설정값을 바꿔도 이 테스트의 정답은 그대로다
@override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 10})
class MemberPriceFeaturesTest(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price_everywhere(self):
        rows = [
            (4350, 1, "basic", {"list": "4,350원", "detail": "4,350원", "cart_unit": "4,350원", "order_unit": "4,350원"}),
            (4350, 1, "gold", {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원"}),  # 3,915 -> 3,910. 장바구니는 C1
            (2995, 3, "basic", {"list": "2,995원", "detail": "2,995원", "cart_unit": "2,995원", "cart_line": "8,985원",
                                "order_unit": "2,995원", "banner": ""}),  # 2,995 x 3 = 8,985, 일반은 배너 없음
        ]
        for price, quantity, tier, expected in rows:  # 정답 데이터셋 한 줄 = subTest 한 행
            with self.subTest(price=price, quantity=quantity, tier=tier):
                product = make_product(f"빵 {price}", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, quantity=quantity, tier=tier)  # When
                self.assertEqual({key: seen[key] for key in expected}, expected)  # Then

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floors_below_10_won(self):
        rows = [
            (4350, "3,910원", ("list", "detail", "order_unit")),  # 4,350 x 90 / 100 = 3,915 -> 3,910. 장바구니는 C1
            (5000, "4,500원", ("list", "detail", "cart_unit", "order_unit")),  # 5,000 x 90 / 100 = 4,500
        ]
        for price, expected, screens in rows:  # 정답 데이터셋 한 줄 = subTest 한 행
            with self.subTest(price=price):
                product = make_product(f"빵 {price}", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, quantity=1, tier="gold")  # When
                self.assertEqual({key: seen[key] for key in screens}, dict.fromkeys(screens, expected))  # Then

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_and_total_add_up(self):
        rows = [
            ([(4350, 2)], {"order_lines": ["7,820원"]}),  # 3,910 x 2 = 7,820
            ([(4350, 2), (5000, 1)], {"order_total": "12,320원"}),  # 7,820 + 4,500 x 1 = 12,320
            ([(5000, 2)], {"cart_lines": ["9,000원"], "cart_total": "9,000원",
                           "order_lines": ["9,000원"], "order_total": "9,000원"}),  # 더한 줄: 4,500 x 2 = 9,000(장바구니를 보는 줄)
        ]
        for items, expected in rows:  # 정답 데이터셋 한 줄 = subTest 한 행
            with self.subTest(items=items):
                # Given
                category = make_category()
                products = [(make_product(f"빵 {price}", category, price=price), quantity) for price, quantity in items]
                # When: 골드로 담고 장바구니를 연 뒤 주문한다
                set_tier(self.client, "gold")
                self.client.post("/cart/clear/")
                for product, quantity in products:
                    self.client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
                cart = self.client.get("/cart/").content.decode("utf-8")
                order = self.client.post("/order/", follow=True).content.decode("utf-8")
                # Then
                seen = {
                    "cart_lines": [row["line_total"] for row in _rows(cart, "data-line")],
                    "cart_total": _text(cart, "cart-total"),
                    "order_lines": [row["line_total"] for row in _rows(order, "data-line")],
                    "order_total": _text(order, "order-total"),
                }
                self.assertEqual({key: seen[key] for key in expected}, expected)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate_matches_applied_rate(self):
        product = make_product("빵 4350", make_category(), price=4350)  # Given
        rows = [
            ("gold", "/", "골드 회원 10% 할인"),  # 설정 gold 10 -> 10%
            ("gold", f"/products/{product.slug}/", "골드 회원 10% 할인"),
            ("gold", "/reservations/new/", "골드 회원 10% 할인"),  # 더한 줄: 픽업 예약 화면 헤더(영향 범위의 새 기능)
            ("basic", "/", ""),  # 더한 줄: 일반 등급은 배너가 없다
        ]
        for tier, url, expected in rows:  # 정답 데이터셋 한 줄 = subTest 한 행
            with self.subTest(tier=tier, url=url):
                set_tier(self.client, tier)  # When
                html = self.client.get(url).content.decode("utf-8")
                self.assertEqual(_text(html, "member-banner"), expected)  # Then
