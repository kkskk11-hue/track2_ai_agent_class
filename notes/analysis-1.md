# 문제 1 원인 분석 — 상품 목록이 상품 수만큼 느려진다

분석만 했고 코드는 고치지 않았다. 근거는 `notes/problems.md` · `harness/CONTRACT-1.md` 「문제 기록」 · `docs/rules-1.md` · 직접 읽은 코드다.

## 1. 코드를 따라간 길 (요청 → 뷰 → 템플릿 → 모델)

| 단계 | 위치 | 하는 일 |
|---|---|---|
| 요청 | `catalog/urls.py:9` | `/products/` → `catalog.views.product_list` (서버 창 `[디버그]` 줄의 뷰 이름과 같다) |
| 뷰 | `catalog/views.py:29-34` | `Product.objects.filter(is_active=True).order_by("category__display_order", "name")` — **지연 쿼리셋**이다. `select_related` · `prefetch_related`가 없다. `?category=`가 있으면 `get_object_or_404(Category)` 1회 |
| 뷰 | `catalog/views.py:37` · `9-13` | `category_nav()` — 종류별 판매 중 상품 수를 `annotate`로 한 번에 센다(쿼리 1번, 문제 없음) |
| 템플릿 | `templates/catalog/product_list.html:17-28` | 상품마다 한 줄. 줄 안에서 모델 속성을 읽는다 |
| 모델 | `catalog/models.py:51-72` | 읽는 속성이 쿼리를 보낸다(아래 표) |
| 공용 | `catalog/context_processors.py` · 세션 | 세션은 서명 쿠키(`bakery/settings.py:31`)라 쿼리 없음 |

## 2. 왜 느린가 — N+1 쿼리

상품 한 줄을 그릴 때마다 쿼리가 5번 나간다.

| 템플릿 줄 | 읽는 것 | 쿼리 | 근거 |
|---|---|---|---|
| `product_list.html:20` | `product.category.name` | 1 — 종류를 상품마다 따로 읽음(`select_related` 없음) | `views.py:29` |
| `product_list.html:23` | `product.ingredient_names` | 1 — `self.ingredients.order_by("name")` | `models.py:54` |
| `product_list.html:24` | `product.stock_total` | 1 — `self.stocks.filter(...).aggregate(...)` | `models.py:62` |
| `product_list.html:27` | `product.rating_summary` (두 번 씀: `muted` 판단 + 글자) | 2 — 속성이라 값을 저장하지 않아 두 번 계산 | `models.py:68` |

고정 쿼리: 상품 목록 1 + `category_nav` 1 = 2, 종류를 고르면 `get_object_or_404`로 +1.
(`{{ products|length }}`가 쿼리셋을 한 번 읽어 캐시하므로 상품 목록 쿼리는 늘지 않는다.)

### 계산한 값과 잰 값 (`harness/CONTRACT-1.md` 재현 표)

| 화면 | 상품 수 | 읽은 대로 계산 | 잰 쿼리 수 | 맞나 |
|---|---|---|---|---|
| `?category=cake` | 20 | 20 × 5 + 2 + 1 = 103 | 103 | 맞다 |
| `?category=bread` | 120 | 120 × 5 + 2 + 1 = 603 | 603 | 맞다 |
| 전체 | 600 | 600 × 5 + 2 = 3,002 | 3,002 | 맞다 |

세 화면 모두 계산과 측정이 정확히 같다 → 원인으로 본다. 시간(40.8 / 228.9 / 1,127.7ms)도 상품 수에 비례해 는다.

## 3. 어떻게 고치나 — 두 방법

| | 방법 A — 쿼리셋에서 값을 미리 계산해 템플릿이 새 필드를 읽는다 | 방법 B — 뷰가 관련 데이터를 한꺼번에 가져오고(`select_related` · `prefetch_related`), 모델 속성이 가져온 값을 쓴다 |
|---|---|---|
| 내용 | 뷰에서 재고 합 · 별점 합 · 리뷰 수를 `annotate`, 재료는 prefetch. 템플릿이 `product.stock_sum` 같은 새 이름을 읽는다. 별점 글자(반올림)는 템플릿 필터나 속성이 따로 필요 | 뷰에서 `select_related("category")` + 재료 · 재고(영업 매장만) · 리뷰(숨김 제외)를 `Prefetch(..., to_attr=...)`로 가져온다. `ingredient_names` · `stock_total` · `rating_summary`가 가져온 값이 있으면 그것으로 계산하고, 없으면 지금처럼 쿼리한다 |
| 바꾸는 파일 | `catalog/views.py` · `templates/catalog/product_list.html` · 반올림 계산을 둘 곳(`catalog/models.py` 또는 템플릿 태그) = **3개** | `catalog/views.py` · `catalog/models.py` = **2개** (템플릿은 그대로) |
| 화면 값 | 템플릿 · 반올림 계산을 새로 쓰므로 R3 · R5 글자가 달라질 위험이 있다 | 글자를 만드는 코드(`", ".join`, `ROUND_HALF_UP`)를 그대로 두고 입력만 바꾼다 → 위험이 작다 |
| 쿼리 수(상품 수와 무관) | 약 4~5 | 상품 목록 1 + `category_nav` 1 + 재료 1 + 재고 1 + 리뷰 1 = **5**(종류 선택 시 6) |
| 단점 | 파일이 많고 상세 화면의 `rating_summary`와 계산이 둘로 갈린다 | 보이는 상품의 리뷰 행을 메모리로 읽는다(600개 상품 × 리뷰 수). 이 앱 규모에서는 문제없다 |

**추천: 방법 B.** 화면에 보이는 값을 만드는 코드를 그대로 두고, 바꾸는 파일이 2개로 더 적다.
제약 1 · 2: 페이지를 나누지 않고 판매 중 상품을 모두 보인다. 결과를 저장하지 않는다(요청마다 새로 읽는다) → R7도 그대로다.

고칠 때 지킬 점(분석에서 확인한 것):
- 재고 prefetch는 `store__is_open=True`만, 리뷰 prefetch는 `is_hidden=False`만 가져와야 R4 · R5가 유지된다.
- 재료 prefetch는 `order_by("name")`을 유지한다(R3 가나다순).
- 별점 반올림은 `ROUND_HALF_UP` 그대로(`round()`로 바꾸면 4.25 → 4.2가 되어 R5가 깨진다).
- prefetch한 값이 없을 때(상세 화면) 지금 쿼리 방식으로 돌아가야 상세가 그대로다.
- `category_nav()`는 홈 화면(`views.py:22`)도 쓰므로 건드리지 않는다.

## 4. 영향 범위

| 바꿀 코드 | 이 코드를 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `catalog/views.py:product_list` | `catalog/urls.py:9` (이 화면만) | 목록의 판매 중 상품 줄(R1) · 나열 순서(R2) · 상품명 링크(R6) · 재고·리뷰 최신 반영(R7) · 종류 칸 |
| `catalog/models.py:Product.ingredient_names` | `product_list.html:23` 한 곳 (상세는 `shop_views.py:24`가 재료를 직접 읽음) | 목록의 주요 재료 칸(R3) |
| `catalog/models.py:Product.stock_total` | `product_list.html:24` 한 곳 (상세는 `shop_views.py:25`가 재고를 직접 읽음) | 목록의 재고 칸(R4) |
| `catalog/models.py:Product.rating_summary` | `product_list.html:27`(두 번) **과 `product_detail.html:21`** | 목록의 별점 칸(R5) · **상품 상세의 리뷰 평균 표시** |

### 함께 영향받는 화면
- **상품 상세 `/products/<slug>/`**: `rating_summary`를 공유한다. 방법 B는 가져온 값이 없으면 지금 방식으로 계산하므로 값이 같아야 하는데, 이 기능은 지킬 기능 표에 없다 → 새로 테스트로 지킨다.
- 홈(`/`): `category_nav()`를 쓰지만 바꾸지 않는다. 영향 없음.
- 목록 표의 회원가 칸(`show_member_price`)과 픽업 예약 화면(`reservations/new.html:15`의 `product.category.name`)은 바꾸는 코드를 쓰지 않는다. 영향 없음(요청 2 · 3 범위).

## 5. 파일 정리

| 구분 | 파일 |
|---|---|
| 수정 파일 | `catalog/views.py` · `catalog/models.py` |
| 건드리지 않을 파일 | `templates/catalog/product_list.html` · `templates/catalog/product_detail.html` · `catalog/shop_views.py` · `catalog/templatetags/*` · `catalog/context_processors.py` · `catalog/seeding.py` · `bakery/diagnostics.py` · `harness/` · `docs/` · 테스트 · 요청 2 · 3의 파일(`reservations/`) |

## 6. 지킬 기능 후보

| 기능 | 체크리스트(`notes/keep-1.md`)에 | 비고 |
|---|---|---|
| R1~R7 일곱 개 | 예시 한 줄만 있고 나머지 없음 | 검증 기준 「지킬 기능」 표에는 있다 |
| ★ 목록의 재료 · 재고 · 별점 칸(R3 · R4 · R5) | 없음 | 바꿀 속성이 직접 계산하는 값 — 핵심 |
| 목록의 종류 칸(`product.category.name`) | 없음 | `select_related`로 바뀐다. 새 기능 |
| **상품 상세의 리뷰 평균 표시** | 없음 | `rating_summary` 공유. 새 기능 |
| 상품 수가 늘어도 쿼리 수가 같다(G1) | 재현 테스트 | |
