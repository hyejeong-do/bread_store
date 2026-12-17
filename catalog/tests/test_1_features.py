"""문제 1 상품 목록 회귀 테스트: 고치기 전후 모두 통과해야 한다.

맞다고 볼 값은 docs/rules-1.md의 업무 규칙으로 계산한 값이다(지금 화면 값을 베끼지 않았다).
확인은 화면에 보이는 글자(read_rows)로 한다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


def list_rows(client, url="/products/"):
    return read_rows(client.get(url).content)


class ProductListFeaturesTest(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)
        self.open1 = make_store("본점")
        self.open2 = make_store("강남점")
        self.closed = make_store("수원점", is_open=False)

    def one_row(self, name):
        rows = by_name(list_rows(self.client))
        self.assertIn(name, rows, f"목록에 「{name}」 줄이 없다(보이는 줄 {len(rows)}개)")
        return rows[name]

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products(self):
        for i in range(5):
            make_product(f"판매 {i}", self.cake)
        make_product("중지 상품", self.cake, is_active=False)
        rows = list_rows(self.client)
        self.assertEqual(len(rows), 5, f"판매 중 5개 + 판매 중지 1개 → {len(rows)}줄(5줄이어야 한다)")
        self.assertNotIn("중지 상품", names(rows))

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        bread = make_category("식빵", "bread", display_order=2)
        # 일부러 순서가 섞이게 만든다: 식빵(2)을 먼저, 이름순과 다르게
        make_product("우유 식빵", bread)
        make_product("가나 식빵", bread)  # 이름은 맨 앞이지만 종류 순서가 뒤다
        make_product("호두 롤", self.cake)
        make_product("녹차 롤", self.cake)
        got = names(list_rows(self.client))
        want = ["녹차 롤", "호두 롤", "가나 식빵", "우유 식빵"]
        self.assertEqual(got, want, f"순서가 다르다: {got}")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_shown_all(self):
        make_product("재료 셋", self.cake, ingredients=["호두", "밀가루", "버터"])
        self.assertEqual(self.one_row("재료 셋")["ingredients"], "밀가루, 버터, 호두")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients_cut(self):
        make_product("재료 넷", self.cake, ingredients=["호두", "버터", "밀가루", "설탕"])
        self.assertEqual(self.one_row("재료 넷")["ingredients"], "밀가루, 버터, 설탕 외 1개")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_five_ingredients_example(self):
        make_product("재료 다섯", self.cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        self.assertEqual(self.one_row("재료 다섯")["ingredients"], "달걀, 밀가루, 버터 외 2개")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_sorted_by_name(self):
        make_product("재료 순서", self.cake, ingredients=["호두", "버터", "밀가루"])  # 넣은 순서 ≠ 가나다순
        self.assertEqual(self.one_row("재료 순서")["ingredients"], "밀가루, 버터, 호두")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_open_stores_only(self):
        # 리뷰도 함께 둔다(재고와 리뷰를 한 쿼리로 묶다가 합이 부풀려지는 실수를 잡는다)
        make_product("재고 합", self.cake, stocks=[(self.open1, 3), (self.open2, 4), (self.closed, 10)], reviews=[4, 5])
        self.assertEqual(self.one_row("재고 합")["stock"], "7개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_closed_only_soldout(self):
        make_product("휴업만", self.cake, stocks=[(self.closed, 5)])
        self.assertEqual(self.one_row("휴업만")["stock"], "품절")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_zero_is_soldout_one_is_shown(self):
        make_product("재고 영", self.cake, stocks=[(self.open1, 0)])
        make_product("재고 하나", self.cake, stocks=[(self.open1, 1)])
        make_product("재고 행 없음", self.cake)
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["재고 영"]["stock"], "품절")
        self.assertEqual(rows["재고 하나"]["stock"], "1개")
        self.assertEqual(rows["재고 행 없음"]["stock"], "품절")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_excludes_hidden(self):
        make_product("별점 평균", self.cake, reviews=[4, 4, 5, 4, (1, True)])
        self.assertEqual(self.one_row("별점 평균")["rating"], "4.3 (4)")  # 17 / 4 = 4.25 → 4.3

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_review(self):
        make_product("리뷰 없음", self.cake)
        make_product("숨김만", self.cake, reviews=[(1, True)])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["리뷰 없음"]["rating"], "리뷰 없음")
        self.assertEqual(rows["숨김만"]["rating"], "리뷰 없음")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_review(self):
        make_product("리뷰 하나", self.cake, reviews=[5])
        self.assertEqual(self.one_row("리뷰 하나")["rating"], "5.0 (1)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_half_up_boundary(self):
        make_product("반올림 위", self.cake, reviews=[5] * 6 + [4] * 19)  # 106 / 25 = 4.24 → 4.2
        make_product("반올림 경계", self.cake, reviews=[4, 4, 5, 4])  # 4.25 → 4.3
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["반올림 위"]["rating"], "4.2 (25)")
        self.assertEqual(rows["반올림 경계"]["rating"], "4.3 (4)")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        product = make_product("링크 상품", self.cake, slug="cake-001")
        row = self.one_row("링크 상품")
        self.assertEqual(row["href"], "/products/cake-001/")
        response = self.client.get(row["href"])
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, product.name)

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_shows_next_request(self):
        product = make_product("재고 변경", self.cake, stocks=[(self.open1, 3), (self.open2, 4)])
        self.assertEqual(self.one_row("재고 변경")["stock"], "7개")
        Stock.objects.filter(product=product, store=self.open1).update(quantity=8)
        self.assertEqual(self.one_row("재고 변경")["stock"], "12개", "본점 재고 3 → 8로 바꾼 뒤 새로 고침: 12개(8 + 4)여야 한다")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_shows_next_request(self):
        product = make_product("리뷰 변경", self.cake, reviews=[4])
        self.assertEqual(self.one_row("리뷰 변경")["rating"], "4.0 (1)")
        Review.objects.create(product=product, rating=5)
        self.assertEqual(self.one_row("리뷰 변경")["rating"], "4.5 (2)", "리뷰 5점 추가 뒤 새로 고침: 4.5 (2)여야 한다")

    # 상품 목록의 종류 칸
    def test_c1_category_column(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("케이크 상품", self.cake)
        make_product("식빵 상품", bread)
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["케이크 상품"]["category"], "케이크")
        self.assertEqual(rows["식빵 상품"]["category"], "식빵")
        filtered = list_rows(self.client, "/products/?category=bread")
        self.assertEqual([(r["name"], r["category"]) for r in filtered], [("식빵 상품", "식빵")])

    # 상품 상세의 별점
    def test_d1_detail_rating_matches_list(self):
        cases = {
            "상세 평균": ([4, 4, 5, 4, (1, True)], "4.3 (4)"),
            "상세 없음": ([(1, True)], "리뷰 없음"),
            "상세 하나": ([5], "5.0 (1)"),
        }
        for name, (reviews, want) in cases.items():
            product = make_product(name, self.cake, reviews=reviews)
            found = DETAIL_RATING.search(self.client.get(f"/products/{product.slug}/").content.decode("utf-8"))
            got = " ".join(found.group(1).split()) if found else None
            self.assertEqual(got, want, f"{name}: 상세 별점 「{got}」(규칙으로 계산한 값 「{want}」)")
