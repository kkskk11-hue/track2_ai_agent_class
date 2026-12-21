"""문제 3 회귀 테스트 — 픽업 예약의 지킬 기능(고치기 전후 모두 통과).

맞다고 볼 값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다. 화면에 보이는 글자와 저장된 수로만 확인한다.
테스트 이름의 첫 토막이 검증 기준(harness/CONTRACT-3.md)의 번호다.
공통 조건: 본점 08:00~20:00 월요일 휴무, 상품 호두 깜빠뉴, 지금 = 2026-12-01(화) 14:00 서울 시각.
픽업 날짜는 화~토요일로 잡는다(월 · 일은 재현 테스트 C1이 맡는다).
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
TIME_MSG = "픽업 시각은 08:00~19:30 사이여야 합니다."
LEAD_MSG = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
DAYS_MSG = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
QTY_MSG = "한 번에 1~10개까지 예약할 수 있습니다."


def left_msg(n):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {n}개)."


class PickupTestCase(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.walnut = make_product("호두 깜빠뉴", make_category("빵", "bread"), price=4350, slug=SLUG)

    def book(self, quantity, day, time):
        return reserve(self.client, self.store, SLUG, quantity, day, time)

    def assertRejected(self, result, message):
        """거절이면 업무 규칙의 안내 문구 그대로 보이고 아무것도 저장하지 않는다(제약 2)."""
        before = saved_counts()
        self.assertEqual(result["message"], message)
        self.assertFalse(result["ok"])
        self.assertEqual(saved_counts(), before)


class AcceptTest(PickupTestCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_is_saved_with_notification(self):
        for day, time, quantity in (("2026-12-02", "11:00", 2),):  # 수요일 11:00, 2개
            with self.subTest(day=day, time=time, quantity=quantity):
                with frozen_now(NOW):  # Given: 본점 · 호두 깜빠뉴 · 지금 12-01 14:00
                    result = self.book(quantity, day, time)  # When: 예약 화면에 요청
                self.assertEqual(result["message"], "예약 완료: 확인 번호 P00001")  # Then: 화면 문구
                self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})  # Then: 저장된 수


class BusinessHoursTest(PickupTestCase):
    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_hours_until_30_min_before_closing(self):
        rows = (("19:30", None), ("19:31", TIME_MSG), ("08:00", None), ("07:59", TIME_MSG))  # 정답 데이터셋 한 줄 = subTest 한 행
        for time, rejected in rows:
            with self.subTest(time=time):
                with frozen_now(NOW):  # Given
                    result = self.book(2, "2026-12-02", time)  # When
                if rejected:  # Then
                    self.assertRejected(result, rejected)
                else:
                    self.assertTrue(result["ok"], result["message"])


class LeadTimeTest(PickupTestCase):
    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_after_now(self):
        rows = (("16:00", None), ("15:59", LEAD_MSG))  # 지금 14:00 → 정확히 2시간 뒤는 받고 1분 앞은 거절
        for time, rejected in rows:
            with self.subTest(time=time):
                with frozen_now(NOW):  # Given: 오늘(12-01) 픽업
                    result = self.book(2, "2026-12-01", time)  # When
                if rejected:  # Then
                    self.assertRejected(result, rejected)
                else:
                    self.assertTrue(result["ok"], result["message"])


class DateRangeTest(PickupTestCase):
    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        rows = (("2026-12-08", None), ("2026-12-09", DAYS_MSG))  # 7일째(화)는 받고 8일째(수)는 거절
        for day, rejected in rows:
            with self.subTest(day=day):
                with frozen_now(NOW):  # Given
                    result = self.book(2, day, "11:00")  # When
                if rejected:  # Then
                    self.assertRejected(result, rejected)
                else:
                    self.assertTrue(result["ok"], result["message"])


class QuantityTest(PickupTestCase):
    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        rows = ((1, None), (10, None), (0, QTY_MSG), (11, QTY_MSG))  # 경계 1 · 10은 받고 0 · 11은 거절
        for quantity, rejected in rows:
            with self.subTest(quantity=quantity):
                with frozen_now(NOW):  # Given: 한도(20)에 걸리지 않는 수량 합
                    result = self.book(quantity, "2026-12-02", "11:00")  # When
                if rejected:  # Then
                    self.assertRejected(result, rejected)
                else:
                    self.assertTrue(result["ok"], result["message"])


class DailyLimitTest(PickupTestCase):
    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_bookings_over_daily_limit_are_rejected_with_remaining(self):
        DailyCapacity.objects.create(store=self.store, product=self.walnut, daily_limit=12)  # 호두 깜빠뉴 본점 하루 한도 12개
        # (먼저 있던 11:00 예약 수량들, 이번 11:00 수량, 거절 문구). 줄마다 다른 날짜를 쓴다.
        rows = (((10,), 2, None), ((10,), 3, left_msg(2)), ((10, 2), 1, left_msg(0)))
        for index, (earlier, quantity, rejected) in enumerate(rows):
            day = f"2026-12-0{2 + index}"
            with self.subTest(earlier=sum(earlier), quantity=quantity):
                with frozen_now(NOW):  # Given: 같은 날 같은 시각에 이미 있는 예약
                    for each in earlier:
                        self.assertTrue(self.book(each, day, "11:00")["ok"])
                    result = self.book(quantity, day, "11:00")  # When
                if rejected:  # Then
                    self.assertRejected(result, rejected)
                else:
                    self.assertTrue(result["ok"], result["message"])  # 10 + 2 = 12 한도를 딱 채움


class PriorityTest(PickupTestCase):
    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_highest_priority_message_only(self):
        DailyCapacity.objects.create(store=self.store, product=self.walnut, daily_limit=12)
        # (픽업 날짜, 시각, 수량, 함께 어긴 규칙, 보이는 안내) — 순서: 수량 → 날짜 범위 → 휴무 → 영업시간 → 2시간 → 한도
        rows = (
            ("2026-12-09", "07:00", 11, "RP5+RP4+RP2", QTY_MSG),
            ("2026-12-09", "07:00", 2, "RP4+RP2", DAYS_MSG),
            ("2026-12-14", "11:00", 2, "RP4+RP1(월요일)", DAYS_MSG),
            ("2026-12-01", "07:30", 2, "RP2+RP3", TIME_MSG),
            ("2026-12-01", "15:00", 3, "RP3+RP6", LEAD_MSG),
        )
        for day, time, quantity, broken, shown in rows:
            with self.subTest(broken=broken):
                with frozen_now(NOW):  # Given: RP3+RP6 줄에는 오늘 16:00에 이미 10개가 있다
                    if broken == "RP3+RP6":
                        self.assertTrue(self.book(10, "2026-12-01", "16:00")["ok"])
                    result = self.book(quantity, day, time)  # When
                self.assertRejected(result, shown)  # Then: 가장 높은 순위의 안내 하나
