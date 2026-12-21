"""문제 2 ID 검사 — 기능 · 테스트 ID의 형식 · 중복, 매핑과 테스트 주석의 어긋남(공통 로직: catalog/tests/ids.py)."""

from pathlib import Path

from django.test import SimpleTestCase

from catalog.tests.ids import IdCheckMixin


class Problem2IdTest(IdCheckMixin, SimpleTestCase):
    problem = 2
    domains = ("PRICING",)
    test_dir = Path(__file__).resolve().parent
