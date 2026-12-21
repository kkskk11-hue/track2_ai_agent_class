"""문제 1 회귀 테스트 — 상품 목록의 지킬 기능(고치기 전후 모두 통과).

맞다고 볼 값은 업무 규칙(docs/rules-1.md)으로 계산한 값이다. 화면에 보이는 글자로만 확인한다.
테스트 이름의 첫 토막이 검증 기준(harness/CONTRACT-1.md)의 번호다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

RATING_HEAD = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


def list_rows(client, url="/products/"):
    return read_rows(client.get(url).content)


def detail_rating(client, slug):
    html = client.get(f"/products/{slug}/").content.decode("utf-8")
    return " ".join(RATING_HEAD.search(html).group(1).split())


class ListTestCase(TestCase):
    """한 종류에 상품을 만들고 「전체」와 「그 종류만」 두 화면에서 같은 값을 보게 하는 도우미."""

    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)
        self.open1 = make_store("본점")
        self.open2 = make_store("강남점")
        self.closed = make_store("수원점", is_open=False)

    def both_views(self, name):
        """전체 목록과 종류 필터 목록에서 같은 상품의 행을 돌려준다(두 화면이 같은 값을 내야 한다)."""
        return [by_name(list_rows(self.client, url))[name] for url in ("/products/", "/products/?category=cake")]


class ActiveOnlyTest(ListTestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_inactive_product_is_hidden(self):
        for i in range(5):
            make_product(f"판매 {i}", self.cake)
        make_product("중지 상품", self.cake, is_active=False)
        rows = list_rows(self.client)
        self.assertEqual(len(rows), 5, f"판매 중 5개 + 판매 중지 1개 → 화면 {len(rows)}줄(5줄이어야 함)")
        self.assertNotIn("중지 상품", names(rows))

    # 판매 중인 상품만 목록에 보인다
    def test_r1_inactive_product_is_hidden_in_category_filter(self):
        make_product("판매 상품", self.cake)
        make_product("중지 상품", self.cake, is_active=False)
        self.assertEqual(names(list_rows(self.client, "/products/?category=cake")), ["판매 상품"])


class OrderTest(ListTestCase):
    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name_order(self):
        bread = make_category("식빵", "bread", display_order=2)  # 이름은 가나다순으로 앞서지만 종류 순서는 뒤
        # 종류 순서 · 이름순과 다르게 등록한다
        make_product("우유 식빵", bread)
        make_product("호두 롤", self.cake)
        make_product("녹차 롤", self.cake)
        self.assertEqual(names(list_rows(self.client)), ["녹차 롤", "호두 롤", "우유 식빵"])


class IngredientsTest(ListTestCase):
    def ingredients_of(self, ingredients):
        make_product("재료 시험", self.cake, ingredients=ingredients)
        return [row["ingredients"] for row in self.both_views("재료 시험")]

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_are_all_shown(self):
        self.assertEqual(self.ingredients_of(["호두", "버터", "밀가루"]), ["밀가루, 버터, 호두"] * 2)

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients_show_three_and_rest_count(self):
        # 가나다순으로 자른다: 밀가루, 버터, 설탕 / 남는 것은 호두 1개
        self.assertEqual(self.ingredients_of(["호두", "버터", "밀가루", "설탕"]), ["밀가루, 버터, 설탕 외 1개"] * 2)

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_five_ingredients_show_three_and_rest_count(self):
        self.assertEqual(
            self.ingredients_of(["호두", "버터", "밀가루", "설탕", "달걀"]), ["달걀, 밀가루, 버터 외 2개"] * 2
        )

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_are_sorted_by_name(self):
        self.assertEqual(self.ingredients_of(["호두", "밀가루"]), ["밀가루, 호두"] * 2)

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_no_ingredients_shows_nothing(self):
        self.assertEqual(self.ingredients_of([]), ["", ""])


class StockTest(ListTestCase):
    def stocks_of(self, stocks):
        make_product("재고 시험", self.cake, stocks=stocks)
        return [row["stock"] for row in self.both_views("재고 시험")]

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_zero_is_soldout(self):
        self.assertEqual(self.stocks_of([(self.open1, 0)]), ["품절"] * 2)

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_one_is_not_soldout(self):
        self.assertEqual(self.stocks_of([(self.open1, 1)]), ["1개"] * 2)

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_no_stock_rows_is_soldout(self):
        self.assertEqual(self.stocks_of([]), ["품절"] * 2)

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_sums_open_stores_and_skips_closed_store(self):
        # 영업 3 + 4 = 7, 휴업 10은 뺀다
        self.assertEqual(self.stocks_of([(self.open1, 3), (self.open2, 4), (self.closed, 10)]), ["7개"] * 2)

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_only_closed_store_stock_is_soldout(self):
        self.assertEqual(self.stocks_of([(self.closed, 5)]), ["품절"] * 2)

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_open_zero_and_closed_five_is_soldout(self):
        self.assertEqual(self.stocks_of([(self.open1, 0), (self.closed, 5)]), ["품절"] * 2)

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_is_not_inflated_by_reviews(self):
        # 리뷰가 여러 개여도 재고 합계는 그대로다(재고와 리뷰를 한 쿼리에서 합치면 부풀려진다)
        make_product("리뷰 많은 상품", self.cake, stocks=[(self.open1, 3), (self.open2, 4)], reviews=[5, 4, 3, (1, True)])
        self.assertEqual([r["stock"] for r in self.both_views("리뷰 많은 상품")], ["7개"] * 2)

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_each_product_shows_its_own_stock(self):
        make_product("가 상품", self.cake, stocks=[(self.open1, 2)])
        make_product("나 상품", self.cake, stocks=[(self.open1, 9), (self.closed, 1)])
        make_product("다 상품", self.cake)
        rows = by_name(list_rows(self.client))
        self.assertEqual([rows[n]["stock"] for n in ("가 상품", "나 상품", "다 상품")], ["2개", "9개", "품절"])


class RatingTest(ListTestCase):
    def ratings_of(self, reviews):
        make_product("별점 시험", self.cake, reviews=reviews)
        return [row["rating"] for row in self.both_views("별점 시험")]

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_average_excludes_hidden_and_rounds_half_up(self):
        # 보이는 4 · 4 · 5 · 4 = 17 ÷ 4 = 4.25 → 4.3(학교 반올림), 숨김 1점은 평균과 수에서 뺀다
        self.assertEqual(self.ratings_of([4, 4, 5, 4, (1, True)]), ["4.3 (4)"] * 2)

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_average_just_below_tie_is_not_rounded_up(self):
        # 4 · 4 · 4 · 4 · 5 = 21 ÷ 5 = 4.2 (올림 경계 아래)
        self.assertEqual(self.ratings_of([4, 4, 4, 4, 5]), ["4.2 (5)"] * 2)

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_reviews(self):
        self.assertEqual(self.ratings_of([]), ["리뷰 없음"] * 2)

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_only_hidden_reviews_is_no_reviews(self):
        self.assertEqual(self.ratings_of([(1, True), (2, True)]), ["리뷰 없음"] * 2)

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_review_shows_one_decimal(self):
        self.assertEqual(self.ratings_of([5]), ["5.0 (1)"] * 2)

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_each_product_shows_its_own_rating(self):
        make_product("가 상품", self.cake, reviews=[5])
        make_product("나 상품", self.cake, reviews=[3, 4])
        make_product("다 상품", self.cake)
        rows = by_name(list_rows(self.client))
        self.assertEqual([rows[n]["rating"] for n in ("가 상품", "나 상품", "다 상품")], ["5.0 (1)", "3.5 (2)", "리뷰 없음"])


class LinkTest(ListTestCase):
    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail_page(self):
        make_product("링크 상품", self.cake, slug="cake-001")
        row = by_name(list_rows(self.client))["링크 상품"]
        self.assertEqual(row["href"], "/products/cake-001/")
        response = self.client.get(row["href"])
        self.assertEqual(response.status_code, 200, f"상품명 링크 {row['href']} → 응답 {response.status_code}")
        self.assertContains(response, "링크 상품")


class FreshnessTest(ListTestCase):
    # 재고나 리뷰를 바꾸면 새로 고침에 바로 보인다
    def test_r7_stock_change_shows_on_next_request(self):
        product = make_product("갱신 상품", self.cake, stocks=[(self.open1, 3), (self.open2, 4)])
        self.assertEqual(by_name(list_rows(self.client))["갱신 상품"]["stock"], "7개")
        Stock.objects.filter(product=product, store=self.open1).update(quantity=8)
        # 본점 3 → 8 이면 8 + 4 = 12
        self.assertEqual(by_name(list_rows(self.client))["갱신 상품"]["stock"], "12개")

    # 재고나 리뷰를 바꾸면 새로 고침에 바로 보인다
    def test_r7_review_change_shows_on_next_request(self):
        product = make_product("갱신 상품", self.cake, reviews=[4])
        self.assertEqual(by_name(list_rows(self.client))["갱신 상품"]["rating"], "4.0 (1)")
        Review.objects.create(product=product, rating=5)
        self.assertEqual(by_name(list_rows(self.client))["갱신 상품"]["rating"], "4.5 (2)")
        Review.objects.filter(product=product, rating=5).update(is_hidden=True)
        self.assertEqual(by_name(list_rows(self.client))["갱신 상품"]["rating"], "4.0 (1)")


class CategoryColumnTest(ListTestCase):
    # 상품마다 자기 종류 이름이 종류 칸에 보인다
    def test_c1_each_row_shows_its_own_category(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("딸기 케이크", self.cake)
        make_product("우유 식빵", bread)
        rows = by_name(list_rows(self.client))
        self.assertEqual([rows["딸기 케이크"]["category"], rows["우유 식빵"]["category"]], ["케이크", "식빵"])


class DetailRatingTest(ListTestCase):
    # 상품 상세의 별점은 목록과 같게 보인다
    def test_d1_detail_rating_matches_list(self):
        cases = {
            "숨김 섞인 상품": [4, 4, 5, 4, (1, True)],  # 4.3 (4)
            "별점 한 개 상품": [5],  # 5.0 (1)
            "리뷰 없는 상품": [],  # 리뷰 없음
            "숨김뿐인 상품": [(1, True)],  # 리뷰 없음
        }
        expected = {"숨김 섞인 상품": "4.3 (4)", "별점 한 개 상품": "5.0 (1)", "리뷰 없는 상품": "리뷰 없음", "숨김뿐인 상품": "리뷰 없음"}
        products = {name: make_product(name, self.cake, reviews=reviews) for name, reviews in cases.items()}
        list_values = {n: row["rating"] for n, row in by_name(list_rows(self.client)).items()}
        for name, product in products.items():
            with self.subTest(name=name):
                self.assertEqual(detail_rating(self.client, product.slug), expected[name], f"{name} 상세 별점")
                self.assertEqual(list_values[name], expected[name], f"{name} 목록 별점")
