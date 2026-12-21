"""문제 2 회귀 테스트 — 회원가의 지킬 기능(고치기 전후 모두 통과).

맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 화면에 보이는 글자로만 확인한다.
테스트 이름의 첫 토막이 검증 기준(harness/CONTRACT-2.md)의 번호다. 지금 틀리게 나오는 장바구니의 골드 단가(알려진 버그)는
재현 테스트(test_2_problem.py)가 맡으므로, 골드 4,350원 행은 장바구니를 읽지 않는다.
"""

from django.test import TestCase

from catalog.models import Product
from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _text, screen_prices, set_tier


class PricingFeatureTest(TestCase):
    def setUp(self):
        self.bread = make_category("빵", "bread")

    def product(self, price):
        """같은 정가의 상품은 한 번만 만든다(정답 데이터셋의 두 행이 같은 상품을 쓴다)."""
        return Product.objects.filter(slug=f"p{price}").first() or make_product(
            f"빵{price}", self.bread, price=price, slug=f"p{price}"
        )

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_tier_sees_list_price_everywhere(self):
        # 정답 데이터셋 한 줄 = subTest 한 행: (정가, 수량, 등급, 화면 → 정답)
        rows = (
            (4350, 1, "basic", {"list": "4,350원", "detail": "4,350원", "cart_unit": "4,350원", "order_unit": "4,350원", "banner": ""}),
            (4350, 1, "gold", {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원"}),  # 장바구니는 C1이 맡는다
            (2995, 3, "basic", {"list": "2,995원", "detail": "2,995원", "cart_unit": "2,995원", "cart_line": "8,985원",
                                "cart_total": "8,985원", "order_unit": "2,995원", "order_total": "8,985원", "banner": ""}),
        )
        for price, quantity, tier, expected in rows:
            with self.subTest(price=price, quantity=quantity, tier=tier):
                # Given: 정가가 price인 상품
                self.product(price)
                # When: 등급을 고르고 목록 → 상세 → 장바구니 → 주문을 따라 한다
                seen = screen_prices(self.client, f"p{price}", quantity=quantity, tier=tier)
                # Then: 화면마다 보이는 금액 · 문구
                for screen, shown in expected.items():
                    self.assertEqual(seen[screen], shown, f"{screen} 화면")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_drops_under_ten_won(self):
        # 4,350 × 90 ÷ 100 = 3,915 → 3,910원 / 5,000 × 90 ÷ 100 = 4,500원(버릴 끝자리 없음)
        rows = (
            (4350, {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원"}),  # 장바구니 3,910원은 C1이 맡는다
            (5000, {"list": "4,500원", "detail": "4,500원", "cart_unit": "4,500원", "order_unit": "4,500원"}),
        )
        for price, expected in rows:
            with self.subTest(price=price):
                # Given: 정가가 price인 상품
                self.product(price)
                # When: 골드 등급으로 화면을 따라 한다
                seen = screen_prices(self.client, f"p{price}", quantity=1, tier="gold")
                # Then: 화면에 보이는 회원가
                for screen, shown in expected.items():
                    self.assertEqual(seen[screen], shown, f"{screen} 화면")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_is_unit_times_quantity_and_total_is_sum(self):
        # Given: 회원가 3,910원(정가 4,350원) 상품과 4,500원(정가 5,000원) 상품
        self.product(4350)
        self.product(5000)
        # When(줄 금액): 골드로 3,910원 상품 2개를 주문한다
        with self.subTest(case="3,910원 × 2개"):
            seen = screen_prices(self.client, "p4350", quantity=2, tier="gold")
            # Then: 주문 금액 = 줄 금액 3,910 × 2 = 7,820원
            self.assertEqual(seen["order_total"], "7,820원")
        # When(합계): 골드로 3,910원 2개 + 4,500원 1개를 담아 주문한다
        with self.subTest(case="3,910원 2개 + 4,500원 1개"):
            set_tier(self.client, "gold")
            self.client.post("/cart/clear/")
            self.client.post("/cart/add/p4350/", {"quantity": 2})
            self.client.post("/cart/add/p5000/", {"quantity": 1})
            page = self.client.post("/order/", follow=True).content.decode("utf-8")
            # Then: 주문 금액 = 7,820 + 4,500 = 12,320원
            self.assertEqual(_text(page, "order-total"), "12,320원")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_shows_applied_rate(self):
        # Given: 할인율 10%(설정 그대로)에서 정가 4,350원 상품
        self.product(4350)
        # When: 골드 등급으로 화면을 따라 한다
        seen = screen_prices(self.client, "p4350", quantity=1, tier="gold")
        # Then: 배너 문구
        self.assertEqual(seen["banner"], "골드 회원 10% 할인")
