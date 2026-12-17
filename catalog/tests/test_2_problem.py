"""문제 2 회원가 재현 테스트: 고치기 전에는 실패가 정상, 고친 뒤 통과해야 한다.

맞다고 볼 값은 docs/rules-2.md의 업무 규칙으로 계산한 값이다. 지금 장바구니 값(3,920원)을 정답으로 옮기지 않았다.
G1, G2는 측정과 같은 잣대를 쓰려고 harness/problems/p2_member_price.py의 follow_report, source_report를 쓴다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


# Given(모든 테스트): 할인율 일반 0%, 골드 10%(G1은 테스트 안에서 15%로 덮어쓴다)
@override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 10})
class MemberPriceProblemTest(TestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_matches_detail_price(self):
        product = make_product("호두 깜빠뉴", make_category(), price=4350, slug="walnut-campagne")  # Given
        seen = screen_prices(self.client, product.slug, quantity=2, tier="gold")  # When
        # Then: 4,350 x 90 / 100 = 3,915 -> 3,910원, 3,910 x 2 = 7,820원
        self.assertEqual(
            {key: seen[key] for key in ("detail", "cart_unit", "cart_total", "order_total")},
            {"detail": "3,910원", "cart_unit": "3,910원", "cart_total": "7,820원", "order_total": "7,820원"},
        )

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_five_screens_follow_rate_setting(self):
        product = make_product("호두 깜빠뉴", make_category(), price=4350)  # Given
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):  # Given: 테스트 안에서만 15%
            seen = screen_prices(self.client, product.slug, quantity=2, tier="gold")  # When
        # Then: 4,350 x 85 / 100 = 3,697.5 -> 3,690원, 「골드 회원 15% 할인」(follow_report의 기준)
        report = follow_report(seen)
        self.assertEqual([name for name, (ok, _) in report.items() if not ok], [], describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_read_from_one_setting_no_literals(self):
        # Given: 지금 저장소의 앱 코드(catalog의 .py, templates의 .html)
        found = source_report()  # When
        self.assertEqual(  # Then
            {"설정 참조": len(found["setting_reads"]), "하드코딩": found["literals"]},
            {"설정 참조": 1, "하드코딩": []},
            f"설정 참조 위치: {found['setting_reads']}",
        )
