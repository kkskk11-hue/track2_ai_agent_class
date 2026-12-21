"""문제 1 재현 테스트 — 상품 목록을 여는 쿼리 수가 상품 수에 따라 는다(고치기 전에는 실패가 정상)."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_products, make_store

QUERY_LIMIT = 8


def query_count(client, url="/products/"):
    with CaptureQueriesContext(connection) as captured:
        response = client.get(url)
    assert response.status_code == 200
    return len(captured.captured_queries)


class QueryCountTest(TestCase):
    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow_with_products(self):
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, stores=stores)
        few = query_count(self.client)
        make_products(20, stores=stores)  # 합쳐서 25개
        many = query_count(self.client)
        self.assertEqual(many, few, f"상품 5개 → 쿼리 {few}개, 상품 25개 → 쿼리 {many}개({many - few}개 증가)")
        self.assertLessEqual(many, QUERY_LIMIT, f"상품 25개 → 쿼리 {many}개(기준 {QUERY_LIMIT}개 이하)")
