"""문제 3 재현 테스트 — 받으면 안 되는 픽업 예약이 들어온다(고치기 전에는 실패가 정상).

맞다고 볼 값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다. 지금 화면의 결과(월요일 예약 완료 · 한도를 넘긴 예약 완료)를 정답으로 옮기지 않는다.
지금 시각 = 2026-12-01(화) 14:00 서울 시각, 본점 08:00~20:00 월요일 휴무, 상품 호두 깜빠뉴(본점 하루 한도 12개).
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
CLOSED_MSG = "선택한 날(월요일)은 본점 휴무일입니다."


class ProblemTestCase(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.walnut = make_product("호두 깜빠뉴", make_category("빵", "bread"), price=4350, slug=SLUG)
        DailyCapacity.objects.create(store=self.store, product=self.walnut, daily_limit=12)

    def book(self, quantity, day, time):
        return reserve(self.client, self.store, SLUG, quantity, day, time)


class ClosedWeekdayTest(ProblemTestCase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_is_rejected_and_other_days_are_accepted(self):
        # (픽업 날짜, 시각, 보이는 결과, 저장되는 예약 수) — 월요일은 휴무 안내가 영업시간 안내보다 먼저다
        rows = (
            ("2026-12-07", "11:00", CLOSED_MSG, 0),  # 월요일 → 휴무 안내, 저장 0건
            ("2026-12-07", "19:45", CLOSED_MSG, 0),  # 월요일 + 영업시간 밖 → 순서상 휴무 안내
            ("2026-12-06", "11:00", "예약 완료: 확인 번호 P00001", 1),  # 일요일은 휴무가 아니다
        )
        for day, time, shown, saved in rows:
            with self.subTest(day=day, time=time):
                with frozen_now(NOW):  # Given: 본점은 월요일 휴무
                    result = self.book(2, day, time)  # When
                self.assertEqual(result["message"], shown)  # Then: 화면 문구
                self.assertEqual(saved_counts()["reservations"], saved)  # Then: 저장된 수


class SameDayLimitTest(ProblemTestCase):
    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_the_whole_day(self):
        # (먼저 있는 예약 날짜 · 시각 · 수량, 이번 날짜 · 시각 · 수량, 보이는 결과). 줄마다 다른 날짜를 쓴다.
        rows = (
            (("2026-12-02", "11:00", 10), ("2026-12-02", "12:00", 3), "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."),
            (("2026-12-03", "11:00", 10), ("2026-12-03", "12:00", 2), None),  # 10 + 2 = 12 한도를 딱 채움 → 예약 완료
            (("2026-12-05", "11:00", 10), ("2026-12-04", "12:00", 10), None),  # 다른 날 예약은 세지 않는다 → 예약 완료
        )
        for (e_day, e_time, e_qty), (day, time, quantity), shown in rows:
            with self.subTest(earlier=f"{e_day} {e_time} {e_qty}개", now=f"{day} {time} {quantity}개"):
                with frozen_now(NOW):  # Given: 이미 있는 예약
                    self.assertTrue(self.book(e_qty, e_day, e_time)["ok"])
                    before = saved_counts()["reservations"]
                    result = self.book(quantity, day, time)  # When
                if shown:  # Then: 거절 안내가 보이고 저장하지 않는다
                    self.assertEqual(result["message"], shown)
                    self.assertEqual(saved_counts()["reservations"], before)
                else:  # Then: 예약 완료가 보이고 1건이 저장된다
                    self.assertTrue(result["ok"], result["message"])
                    self.assertEqual(saved_counts()["reservations"], before + 1)
