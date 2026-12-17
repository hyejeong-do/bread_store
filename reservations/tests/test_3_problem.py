"""문제 3 픽업 예약 재현 테스트: 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.

맞다고 볼 결과는 docs/rules-3.md의 RP1, RP6, 제약 1, 2로 정한 결과다. 지금 화면의 결과(월요일 예약 완료,
한도를 넘긴 예약 완료)를 정답으로 옮기지 않았다. 지금 시각은 frozen_now로 2026-12-01(화) 14:00(서울)에 고정한다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve
from reservations.tests.test_3_features import DONE, NOW, assert_result, given_reservations, msg_over


class PickupProblemTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)  # 08:00~20:00, 월요일 휴무
        self.walnut = make_product("호두 깜빠뉴", make_category(), slug="walnut-campagne")

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_rejected_other_days_accepted(self):
        gangnam = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=6)  # 일요일 휴무
        rows = [
            (self.store, "2026-12-07", "11:00", "선택한 날(월요일)은 본점 휴무일입니다."),  # E2 월요일
            (self.store, "2026-12-06", "11:00", DONE),  # E3 일요일은 본점 휴무가 아니다
            (self.store, "2026-12-07", "07:59", "선택한 날(월요일)은 본점 휴무일입니다."),  # 휴무가 영업시간보다 먼저(제약 1)
            (gangnam, "2026-12-06", "11:00", "선택한 날(일요일)은 강남점 휴무일입니다."),  # 일요일 휴무 매장의 일요일
            (gangnam, "2026-12-05", "11:00", DONE),  # 일요일 휴무 매장의 토요일
        ]
        for store, day, time, expected in rows:
            with self.subTest(store=store.name, day=day, time=time):
                before = given_reservations(store, self.walnut)  # Given
                with frozen_now(NOW):
                    result = reserve(self.client, store, self.walnut.slug, 2, day, time)  # When
                assert_result(self, result, before, expected)  # Then

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_whole_day(self):
        DailyCapacity.objects.create(store=self.store, product=self.walnut, daily_limit=12)
        rows = [  # (먼저 있던 예약, 이번 픽업 날짜, 시각, 수량, 결과) 호두 깜빠뉴 본점 하루 한도 12
            ([("2026-12-02 11:00", 10)], "2026-12-02", "12:00", 3, msg_over(2)),  # E8 10 + 3 = 13 > 12
            ([("2026-12-02 11:00", 10)], "2026-12-02", "12:00", 2, DONE),  # E9 10 + 2 = 12
            ([("2026-12-02 11:00", 10)], "2026-12-02", "12:00", 10, msg_over(2)),  # 시각만 바꿔 20개까지 받아지던 경우
            ([("2026-12-03 11:00", 10)], "2026-12-02", "12:00", 10, DONE),  # 다른 날은 세지 않는다
            ([("2026-12-02 08:00", 10)], "2026-12-02", "19:30", 3, msg_over(2)),  # 서울 08:00(UTC 전날)도 같은 날
            ([("2026-12-02 19:30", 10)], "2026-12-03", "08:00", 3, DONE),  # 다음 날 08:00(UTC 12-02)은 다른 날
        ]
        for prior, day, time, quantity, expected in rows:
            with self.subTest(prior=prior, day=day, time=time, quantity=quantity):
                before = given_reservations(self.store, self.walnut, prior)  # Given
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, self.walnut.slug, quantity, day, time)  # When
                assert_result(self, result, before, expected)  # Then
