"""문제 2 재현 테스트 — 골드 회원 금액이 화면마다 다르다(고치기 전에는 실패가 정상).

맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 할인율을 바꿔 보는 것은 테스트 안의 override_settings뿐이다.
테스트 이름의 첫 토막이 검증 기준(harness/CONTRACT-2.md)의 번호다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class MemberPriceProblemTest(TestCase):
    def setUp(self):
        self.bread = make_category("빵", "bread")
        make_product("호두 깜빠뉴", self.bread, price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_matches_detail_price(self):
        # Given: 골드 등급, 정가 4,350원 호두 깜빠뉴 2개(회원가 3,910원 · 2개 7,820원)
        # When: 상세 → 장바구니 → 주문을 따라 한다
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        # Then: 장바구니 단가 = 상세 회원가, 장바구니 합계 = 주문 금액
        self.assertEqual(seen["cart_unit"], seen["detail"], "장바구니 단가 ≠ 상세 회원가")
        self.assertEqual(seen["cart_total"], seen["order_total"], "장바구니 합계 ≠ 주문 금액")

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_screens_follow_the_rate_setting(self):
        # Given: 테스트 안에서만 골드 할인율을 15%로 덮어쓴다(4,350 × 85 ÷ 100 = 3,697.5 → 3,690원)
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            # When: 골드 등급으로 다섯 화면을 따라 한다
            report = follow_report(screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold"))
        # Then: 목록 · 상세 · 장바구니 · 주문 · 헤더 배너가 모두 15%를 따른다(5/5)
        self.assertTrue(all(ok for ok, _ in report.values()), describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_is_read_from_setting_only(self):
        # Given: 앱 코드(catalog/ · templates/)  When: 설정 참조와 할인 숫자 · 문구를 찾는다
        found = source_report()
        # Then: 설정 참조 1곳, 하드코딩 0곳
        self.assertEqual(len(found["setting_reads"]), 1, f"설정 참조 {len(found['setting_reads'])}곳: {found['setting_reads']}")
        self.assertEqual(found["literals"], [], f"하드코딩 {len(found['literals'])}곳: {found['literals']}")
