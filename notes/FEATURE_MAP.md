# 기능 매핑

기능, 코드, 테스트를 잇는 표다. 파일을 고쳤을 때 그 영향 범위의 테스트만 먼저 골라 돌리는 데 쓴다. 쓰는 사람은 메인 대화다(담당 서브에이전트는 직접 쓰지 않고 보고한다).

- 한 행 = 기능 하나: 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호. ID 규칙은 `CLAUDE.md` 「ID 규칙」을 따른다.
- 테스트 칸이 여럿이면 `<br>`로 나눈다. 테스트 칸이 비어 있으면 아직 테스트를 만들기 전인 기능이다.
- 바꾼 파일을 아래 표에서 찾아 그 기능의 테스트를 먼저 돌린다. 파일이 표에 없거나 「공용」이면 전부 돌린다. 끝에는 늘 `check.py all`을 돌린다.
- 선별 실행 예: `.\.venv\Scripts\python.exe manage.py test catalog.tests.test_1_features -k test_r3` (이름 일부로 거른다)
- 문제 1의 테스트는 베이스라인 뒤라 주석에 ID를 달지 않았다. 문제 1의 ID는 이 표에만 있다. 문제 2, 3의 테스트는 주석 끝에 ID를 달고, `catalog/tests/test_2_ids.py`와 `reservations/tests/test_3_ids.py`가 이 표와 주석이 맞는지 본다.
- 문제 2, 3의 코드 칸은 원인 분석 추천안대로 고친 뒤 그 기능을 실행할 코드다(`notes/analysis-2.md`, `notes/analysis-3.md`).

## 문제 1 상품 목록

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list, templates/catalog/product_list.html | T-CATALOG-001-FUNC-001 → test_r1_only_active_products | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list, templates/catalog/product_list.html | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/models.py:Product.ingredient_names, templates/catalog/product_list.html:23 | T-CATALOG-003-FUNC-001 → test_r3_three_ingredients_shown_all<br>T-CATALOG-003-FUNC-002 → test_r3_four_ingredients_cut<br>T-CATALOG-003-FUNC-003 → test_r3_five_ingredients_example<br>T-CATALOG-003-FUNC-004 → test_r3_sorted_by_name | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/models.py:Product.stock_total, templates/catalog/product_list.html:24 | T-CATALOG-004-FUNC-001 → test_r4_open_stores_only<br>T-CATALOG-004-FUNC-002 → test_r4_closed_only_soldout<br>T-CATALOG-004-FUNC-003 → test_r4_zero_is_soldout_one_is_shown | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | catalog/models.py:Product.rating_summary, templates/catalog/product_list.html:27 | T-CATALOG-005-FUNC-001 → test_r5_rating_excludes_hidden<br>T-CATALOG-005-FUNC-002 → test_r5_no_review<br>T-CATALOG-005-FUNC-003 → test_r5_single_review<br>T-CATALOG-005-FUNC-004 → test_r5_half_up_boundary | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | templates/catalog/product_list.html, catalog/shop_views.py:product_detail | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | R6 |
| F-CATALOG-007 | 재고와 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list, catalog/models.py:Product.stock_total, catalog/models.py:Product.rating_summary, templates/catalog/product_list.html:24-27 | T-CATALOG-007-FUNC-001 → test_r7_stock_change_shows_next_request<br>T-CATALOG-007-FUNC-002 → test_r7_review_change_shows_next_request | R7 |
| F-CATALOG-008 | 상품 목록의 종류 칸에 그 상품의 종류 이름이 보인다 | catalog/views.py:product_list, templates/catalog/product_list.html:20 | T-CATALOG-008-FUNC-001 → test_c1_category_column | C1 |
| F-CATALOG-009 | 상품 상세의 별점이 목록과 같은 규칙으로 보인다 | catalog/models.py:Product.rating_summary, templates/catalog/product_detail.html:21 | T-CATALOG-009-FUNC-001 → test_d1_detail_rating_matches_list | D1 |
| F-CATALOG-010 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list, catalog/models.py:Product.ingredient_names, catalog/models.py:Product.stock_total, catalog/models.py:Product.rating_summary | T-CATALOG-010-REG-001 → test_g1_query_count_independent_of_product_count | G1 |

## 문제 2 회원가

수정 파일 4개(추천안): `catalog/pricing.py`(새 파일), `catalog/shop_views.py`, `catalog/templatetags/member.py`, `templates/partials/header_extra.html`. 테스트 칸은 3단계에 채운다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/pricing.py:member_price, catalog/templatetags/member.py:member_price, catalog/shop_views.py:product_detail, catalog/shop_views.py:cart_view, catalog/shop_views.py:order_create, catalog/context_processors.py:member (공용), templates/partials/header_extra.html (공용) | T-PRICING-001-FUNC-001 → test_p1_basic_sees_list_price_everywhere | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/pricing.py:member_price, catalog/pricing.py:discount_rate, catalog/templatetags/member.py:member_price, catalog/shop_views.py:product_detail, catalog/shop_views.py:cart_view, catalog/shop_views.py:order_create | T-PRICING-002-FUNC-001 → test_p2_gold_price_floors_below_10_won | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/pricing.py:member_price, catalog/shop_views.py:cart_view, catalog/shop_views.py:order_create, catalog/shop_views.py:order_complete | T-PRICING-003-FUNC-001 → test_p3_line_and_total_add_up | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | catalog/pricing.py:discount_rate (공용), catalog/templatetags/member.py:discount_rate (공용), catalog/context_processors.py:member (공용), templates/partials/header_extra.html (공용) | T-PRICING-004-FUNC-001 → test_p4_banner_rate_matches_applied_rate | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/pricing.py:member_price, catalog/shop_views.py:product_detail, catalog/shop_views.py:cart_view, catalog/shop_views.py:order_create, catalog/shop_views.py:order_complete | T-PRICING-005-REG-001 → test_c1_cart_unit_matches_detail_price | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | catalog/pricing.py:discount_rate, catalog/pricing.py:member_price, catalog/templatetags/member.py:member_price, catalog/templatetags/member.py:discount_rate, catalog/shop_views.py:product_detail, catalog/shop_views.py:cart_view, catalog/shop_views.py:order_create, templates/partials/header_extra.html (공용) | T-PRICING-006-REG-001 → test_g1_all_five_screens_follow_rate_setting | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | catalog/의 .py 전부, templates/의 .html 전부(source_report가 훑는다) | T-PRICING-007-REG-001 → test_g2_rate_read_from_one_setting_no_literals | G2 |

- 고친 뒤 `templates/partials/header_extra.html`이 `{% load member %}`를 하고 배너에서 `discount_rate` 필터를 부른다. 그래서 `catalog/templatetags/member.py`와 `catalog/pricing.py`도 모든 화면에서 실행된다(골드일 때 할인율 읽기). 「공용 코드」 표에 더했다.

## 문제 3 픽업 예약

수정 파일 1개(추천안): `reservations/views.py`(51행 휴무 판단, 66행 한도 합계). 테스트 칸은 3단계에 채운다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new, reservations/models.py:Reservation.confirmation_code, templates/reservations/done.html, reservations/status.py:daily_status, templates/reservations/_status.html, bakery/settings.py (공용) | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_saves_one_with_notification | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new, reservations/models.py:PickupSetting, templates/reservations/new.html, reservations/status.py:daily_status, templates/reservations/_status.html, bakery/settings.py (공용) | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_open_until_30min_before_close | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new, templates/reservations/new.html, reservations/status.py:daily_status, templates/reservations/_status.html, bakery/settings.py (공용) | T-PICKUP-003-FUNC-001 → test_rp3_pickup_from_two_hours_after_now | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new, templates/reservations/new.html, reservations/status.py:daily_status, templates/reservations/_status.html, bakery/settings.py (공용) | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new, templates/reservations/new.html, reservations/status.py:daily_status, templates/reservations/_status.html, bakery/settings.py (공용) | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new, reservations/models.py:DailyCapacity, templates/reservations/new.html, reservations/status.py:daily_status, templates/reservations/_status.html, bakery/settings.py (공용) | T-PICKUP-006-FUNC-001 → test_rp6_same_time_over_daily_limit_shows_remaining | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | reservations/views.py:reservation_new, reservations/models.py:PickupSetting, templates/reservations/new.html, reservations/status.py:daily_status, templates/reservations/_status.html, bakery/settings.py (공용) | T-PICKUP-007-FUNC-001 → test_prio_only_highest_priority_message | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new, reservations/models.py:PickupSetting, templates/reservations/new.html, templates/reservations/done.html, reservations/status.py:daily_status, templates/reservations/_status.html, bakery/settings.py (공용) | T-PICKUP-008-REG-001 → test_c1_closed_weekday_rejected_other_days_accepted | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new, reservations/models.py:DailyCapacity, templates/reservations/new.html, templates/reservations/done.html, reservations/status.py:daily_status, templates/reservations/_status.html, bakery/settings.py (공용) | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_whole_day | C2 |

- 「예약 현황」 표(날짜, 매장, 상품별 합계와 「한도 초과」)는 검증 기준 번호가 없는 새 기능이라 아직 ID를 매기지 않았다.

## 공용 코드

모든 화면이 실행하는 코드다. 이 파일을 고치면 전부 돌린다.

| 코드 | 공용인 이유 |
|---|---|
| templates/base.html | 모든 화면 템플릿이 확장한다(`templates/catalog/*.html`, `templates/reservations/*.html`) |
| templates/partials/header_extra.html | `templates/base.html:57`이 포함한다 |
| catalog/templatetags/member.py | `templates/partials/header_extra.html:1`이 load하고 `:11` 배너가 `discount_rate` 필터를 부른다 |
| catalog/pricing.py | `catalog/templatetags/member.py`가 부른다(배너의 할인율 읽기) |
| templates/partials/nav_extra.html | `templates/base.html:55`가 포함한다 |
| catalog/context_processors.py:member | `bakery/settings.py:43`이 모든 템플릿 렌더에 부른다 |
| bakery/settings.py | 모든 요청이 읽는다 |
| bakery/urls.py | 모든 요청의 주소 연결이다 |
