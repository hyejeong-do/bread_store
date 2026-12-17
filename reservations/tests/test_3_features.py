"""문제 3 픽업 예약 회귀 테스트: 고치기 전후 모두 통과해야 한다.

맞다고 볼 결과는 docs/rules-3.md의 업무 규칙(RP2~RP6, 제약 1, 2)으로 정한 결과다(지금 화면 값을 베끼지 않았다).
확인은 화면의 결과 문구, 예약 현황 표의 글자, 저장된 예약과 알림의 수로 한다.
지금 시각은 제공 도구 frozen_now로 2026-12-01(화) 14:00(서울)에 고정한다.
픽업 날짜는 화~토요일로 잡는다. 월요일, 일요일은 이번에 고칠 휴무 요일 판단(재현 테스트 C1)이 걸려 있다.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
DONE = "예약 완료"  # 받으면 결과 문구가 이 말로 시작한다(제약 2)
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
STATUS_CELL = re.compile(r'data-col="(total|limit|state)">(.*?)</td>', re.S)


def msg_over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


def given_reservations(store, product, prior=()):
    """행마다 예약을 비우고 먼저 있던 예약 [(픽업 일시, 수량)]을 넣는다. 그때의 저장 수를 돌려준다."""
    Reservation.objects.all().delete()
    for pickup, quantity in prior:
        Reservation.objects.create(store=store, product=product, quantity=quantity, pickup_at=at(pickup), created_at=at(NOW))
    return saved_counts()


def assert_result(test, result, before, expected):
    """받으면 「예약 완료」와 예약 1건, 알림 1건이 늘고, 거절이면 그 안내 문구 하나만 보이고 아무것도 늘지 않는다(제약 2)."""
    added = 1 if expected == DONE else 0
    if added:
        test.assertTrue(result["ok"], f"「예약 완료」여야 하는데 화면은 「{result['message']}」")
        test.assertRegex(result["message"], r"^예약 완료: 확인 번호 P\d{5}$")
    else:
        test.assertEqual(result["message"], expected)
    want = {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added}
    test.assertEqual(saved_counts(), want, "저장된 예약, 알림 수")


def status_table(client):
    """예약 현황 표의 합계, 한도, 상태 칸을 화면 글자로 읽는다(제공 도구에는 이 표를 읽는 함수가 없다)."""
    html = client.get("/reservations/new/").content.decode("utf-8")
    cells = [(col, " ".join(re.sub(r"<[^>]+>", "", text).split())) for col, text in STATUS_CELL.findall(html)]
    return [dict(cells[i:i + 3]) for i in range(0, len(cells), 3)]


class PickupFeaturesTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)  # 08:00~20:00, 월요일 휴무
        self.walnut = make_product("호두 깜빠뉴", make_category(), slug="walnut-campagne")

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_saves_one_with_notification(self):
        for day, time, quantity, expected in [("2026-12-02", "11:00", 2, DONE)]:  # E1 수요일 11:00, 2개
            with self.subTest(day=day, time=time, quantity=quantity):
                before = given_reservations(self.store, self.walnut)  # Given
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, self.walnut.slug, quantity, day, time)  # When
                assert_result(self, result, before, expected)  # Then
                self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_open_until_30min_before_close(self):
        rows = [  # 마감 20:00 - 30분 = 19:30, 여는 시각 08:00, 둘 다 포함
            ("2026-12-02", "19:30", 2, DONE),
            ("2026-12-02", "19:31", 2, MSG_HOURS),
            ("2026-12-02", "08:00", 2, DONE),
            ("2026-12-02", "07:59", 2, MSG_HOURS),
            ("2026-12-02", "19:45", 2, MSG_HOURS),  # E4
        ]
        for day, time, quantity, expected in rows:
            with self.subTest(day=day, time=time):
                before = given_reservations(self.store, self.walnut)  # Given
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, self.walnut.slug, quantity, day, time)  # When
                assert_result(self, result, before, expected)  # Then

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_after_now(self):
        rows = [  # 지금 14:00 + 2시간 = 16:00, 16:00 포함
            ("2026-12-01", "16:00", 2, DONE),
            ("2026-12-01", "15:59", 2, MSG_LEAD),
            ("2026-12-01", "15:30", 2, MSG_LEAD),  # E5
        ]
        for day, time, quantity, expected in rows:
            with self.subTest(day=day, time=time):
                before = given_reservations(self.store, self.walnut)  # Given
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, self.walnut.slug, quantity, day, time)  # When
                assert_result(self, result, before, expected)  # Then

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        rows = [  # 오늘 12-01 + 7일 = 12-08(화), 오늘과 7일째 포함
            ("2026-12-01", "16:00", 2, DONE),
            ("2026-12-08", "11:00", 2, DONE),
            ("2026-12-09", "11:00", 2, MSG_DAYS),  # E6, 8일째
        ]
        for day, time, quantity, expected in rows:
            with self.subTest(day=day, time=time):
                before = given_reservations(self.store, self.walnut)  # Given
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, self.walnut.slug, quantity, day, time)  # When
                assert_result(self, result, before, expected)  # Then

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        rows = [
            ("2026-12-02", "11:00", 10, DONE),
            ("2026-12-02", "11:00", 11, MSG_QUANTITY),  # E7
            ("2026-12-02", "11:00", 1, DONE),
            ("2026-12-02", "11:00", 0, MSG_QUANTITY),
        ]
        for day, time, quantity, expected in rows:
            with self.subTest(quantity=quantity):
                before = given_reservations(self.store, self.walnut)  # Given
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, self.walnut.slug, quantity, day, time)  # When
                assert_result(self, result, before, expected)  # Then

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_daily_limit_shows_remaining(self):
        DailyCapacity.objects.create(store=self.store, product=self.walnut, daily_limit=12)
        milk = make_product("우유 식빵", make_category(), slug="milk-bread")  # 한도 행 없음: 기본 20
        rows = [  # (상품, 하루 한도, 12-02 11:00에 먼저 있던 수량, 같은 11:00에 이번 수량, 결과)
            (self.walnut, 12, 10, 2, DONE),  # 10 + 2 = 12, 한도를 딱 채운다
            (self.walnut, 12, 10, 3, msg_over(2)),  # 10 + 3 = 13 > 12, 남은 12 - 10 = 2
            (milk, 20, 10, 10, DONE),  # 10 + 10 = 20
            (milk, 20, 11, 10, msg_over(9)),  # 11 + 10 = 21 > 20, 남은 20 - 11 = 9
        ]
        for product, limit, prior, quantity, expected in rows:
            with self.subTest(product=product.name, prior=prior, quantity=quantity):
                before = given_reservations(self.store, product, [("2026-12-02 11:00", prior)])  # Given
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, product.slug, quantity, "2026-12-02", "11:00")  # When
                assert_result(self, result, before, expected)  # Then
                total = prior + (quantity if expected == DONE else 0)  # 예약 현황 표: 받으면 더하고 거절이면 그대로
                self.assertEqual(status_table(self.client), [{"total": f"{total}개", "limit": f"{limit}개", "state": "정상"}])

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_only_highest_priority_message(self):
        DailyCapacity.objects.create(store=self.store, product=self.walnut, daily_limit=12)
        rows = [  # 순서: 수량, 날짜 범위, 휴무, 영업시간, 2시간, 한도 (제약 1)
            ("2026-12-02", "19:45", 11, [], MSG_QUANTITY),  # 수량 + 영업시간
            ("2026-12-09", "11:00", 11, [], MSG_QUANTITY),  # 수량 + 날짜 범위
            ("2026-12-07", "11:00", 11, [], MSG_QUANTITY),  # 수량 + 휴무(월요일)
            ("2026-12-09", "07:59", 2, [], MSG_DAYS),  # 날짜 범위 + 영업시간
            ("2026-12-14", "11:00", 2, [], MSG_DAYS),  # 날짜 범위 + 휴무(13일 뒤 월요일)
            ("2026-12-01", "07:59", 2, [], MSG_HOURS),  # 영업시간 + 2시간
            ("2026-12-02", "19:45", 3, [("2026-12-02 19:45", 10)], MSG_HOURS),  # 영업시간 + 한도
            ("2026-12-01", "15:00", 3, [("2026-12-01 15:00", 10)], MSG_LEAD),  # 2시간 + 한도
        ]
        for day, time, quantity, prior, expected in rows:
            with self.subTest(day=day, time=time, quantity=quantity):
                before = given_reservations(self.store, self.walnut, prior)  # Given
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, self.walnut.slug, quantity, day, time)  # When
                assert_result(self, result, before, expected)  # Then: 문구 하나만, 저장 0건
