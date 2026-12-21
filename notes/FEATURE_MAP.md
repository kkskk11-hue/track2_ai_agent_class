# 기능 · 코드 · 테스트 매핑

파일을 고쳤을 때 그 영향 범위의 테스트만 먼저 골라 돌리려고 기능 · 코드 · 테스트를 잇는 표다. 선별 규칙과 유지 규칙은 `CLAUDE.md` 「공통 규칙」을 따른다. ID 형식은 「이름 규칙」의 「ID 규칙」을 따른다.

- 쓰는 사람: 메인 대화가 두 담당(문제 2 · 3)의 보고를 받아 한 번에 적는다. 담당은 직접 쓰지 않는다.
- 테스트 칸의 `T-… → 이름`에서 이름은 테스트 함수 이름이다. 파일은 회귀 `<앱>/tests/test_N_features.py`, 재현 `<앱>/tests/test_N_problem.py`다. 이름 하나만 돌릴 때는 `manage.py test <앱> -k <이름>`을 쓴다.
- 테스트 칸이 빈 행은 아직 테스트를 만들기 전인 기능이다(ID 검사 테스트가 건너뛴다).
- 문제 1의 ID는 이 표에서 처음 붙였다. 문제 1의 체크리스트 · 테스트 주석은 베이스라인 뒤라 고치지 않으므로 거기에는 ID가 없다(ID 검사 테스트는 문제 2 · 3의 테스트 주석만 본다).

## 공용 코드 — 바뀌면 테스트를 전부 돌린다

모든 화면이 실행하는 코드다. 아래 파일이 바뀌면 영향 범위를 가리지 않고 전부 돌린다.

| 코드 | 이유 |
|---|---|
| bakery/settings.py · bakery/urls.py | 모든 요청이 거친다 |
| templates/base.html · templates/partials/header_extra.html · templates/partials/nav_extra.html | 모든 화면의 머리글 · 메뉴(`base.html:55-57`이 넣는다) |
| catalog/context_processors.py:member | 모든 화면의 템플릿에 회원 등급 · 장바구니 수를 넘긴다(`bakery/settings.py:43`) |

## 기능 매핑

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-001-FUNC-001 → test_r1_inactive_product_is_hidden<br>T-CATALOG-001-FUNC-002 → test_r1_inactive_product_is_hidden_in_category_filter | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name_order | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/models.py:Product.ingredient_names · catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-003-FUNC-001 → test_r3_three_ingredients_are_all_shown<br>T-CATALOG-003-FUNC-002 → test_r3_four_ingredients_show_three_and_rest_count<br>T-CATALOG-003-FUNC-003 → test_r3_five_ingredients_show_three_and_rest_count<br>T-CATALOG-003-FUNC-004 → test_r3_ingredients_are_sorted_by_name<br>T-CATALOG-003-FUNC-005 → test_r3_no_ingredients_shows_nothing | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/models.py:Product.stock_total · catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-004-FUNC-001 → test_r4_stock_zero_is_soldout<br>T-CATALOG-004-FUNC-002 → test_r4_stock_one_is_not_soldout<br>T-CATALOG-004-FUNC-003 → test_r4_no_stock_rows_is_soldout<br>T-CATALOG-004-FUNC-004 → test_r4_sums_open_stores_and_skips_closed_store<br>T-CATALOG-004-FUNC-005 → test_r4_only_closed_store_stock_is_soldout<br>T-CATALOG-004-FUNC-006 → test_r4_open_zero_and_closed_five_is_soldout<br>T-CATALOG-004-FUNC-007 → test_r4_stock_is_not_inflated_by_reviews<br>T-CATALOG-004-FUNC-008 → test_r4_each_product_shows_its_own_stock | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | catalog/models.py:Product.rating_summary · catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-005-FUNC-001 → test_r5_average_excludes_hidden_and_rounds_half_up<br>T-CATALOG-005-FUNC-002 → test_r5_average_just_below_tie_is_not_rounded_up<br>T-CATALOG-005-FUNC-003 → test_r5_no_reviews<br>T-CATALOG-005-FUNC-004 → test_r5_only_hidden_reviews_is_no_reviews<br>T-CATALOG-005-FUNC-005 → test_r5_single_review_shows_one_decimal<br>T-CATALOG-005-FUNC-006 → test_r5_each_product_shows_its_own_rating | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | templates/catalog/product_list.html · catalog/urls.py · catalog/shop_views.py:product_detail | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail_page | R6 |
| F-CATALOG-007 | 재고나 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list · catalog/models.py:Product.stock_total · catalog/models.py:Product.rating_summary | T-CATALOG-007-FUNC-001 → test_r7_stock_change_shows_on_next_request<br>T-CATALOG-007-FUNC-002 → test_r7_review_change_shows_on_next_request | R7 |
| F-CATALOG-008 | 상품마다 자기 종류 이름이 종류 칸에 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-008-FUNC-001 → test_c1_each_row_shows_its_own_category | C1 |
| F-CATALOG-009 | 상품 상세의 별점은 목록과 같게 보인다 | catalog/models.py:Product.rating_summary · catalog/shop_views.py:product_detail · templates/catalog/product_detail.html | T-CATALOG-009-FUNC-001 → test_d1_detail_rating_matches_list | D1 |
| F-CATALOG-010 | 목록을 여는 쿼리 수가 상품 수와 무관하다(재현) | catalog/views.py:product_list · catalog/models.py:Product.ingredient_names · catalog/models.py:Product.stock_total · catalog/models.py:Product.rating_summary | T-CATALOG-010-REG-001 → test_g1_query_count_does_not_grow_with_products | G1 |
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/pricing.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/templatetags/member.py:member_price | T-PRICING-001-FUNC-001 → test_p1_basic_tier_sees_list_price_everywhere | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/pricing.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/templatetags/member.py:member_price · templates/catalog/product_list.html | T-PRICING-002-FUNC-001 → test_p2_gold_price_drops_under_ten_won | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/pricing.py:member_price · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/cart.html · templates/catalog/order_complete.html | T-PRICING-003-FUNC-001 → test_p3_line_is_unit_times_quantity_and_total_is_sum | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | templates/partials/header_extra.html (공용) · catalog/pricing.py:discount_rate · catalog/templatetags/member.py:discount_rate | T-PRICING-004-FUNC-001 → test_p4_banner_shows_applied_rate | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다(재현) | catalog/pricing.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create | T-PRICING-005-REG-001 → test_c1_cart_unit_matches_detail_price | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다(재현) | catalog/pricing.py:member_price · catalog/pricing.py:discount_rate · catalog/templatetags/member.py:discount_rate · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/templatetags/member.py:member_price · templates/partials/header_extra.html (공용) | T-PRICING-006-REG-001 → test_g1_screens_follow_the_rate_setting | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다(재현) | catalog/pricing.py:discount_rate(설정을 읽는 유일한 곳) · catalog/shop_views.py · catalog/templatetags/member.py · templates/partials/header_extra.html (공용) | T-PRICING-007-REG-001 → test_g2_rate_is_read_from_setting_only | G2 |
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_is_saved_with_notification | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_hours_until_30_min_before_closing | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new | T-PICKUP-003-FUNC-001 → test_rp3_pickup_from_two_hours_after_now | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new | T-PICKUP-006-FUNC-001 → test_rp6_same_time_bookings_over_daily_limit_are_rejected_with_remaining | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | reservations/views.py:reservation_new | T-PICKUP-007-FUNC-001 → test_prio_highest_priority_message_only | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다(재현) | reservations/views.py:reservation_new | T-PICKUP-008-REG-001 → test_c1_closed_weekday_is_rejected_and_other_days_are_accepted | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다(재현) | reservations/views.py:reservation_new | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_the_whole_day | C2 |

## 번호 미정 후보

- 「예약 현황」 표가 날짜 · 매장 · 상품별 예약 합계와 한도 초과를 보인다 — `reservations/status.py:daily_status`. `notes/keep-3.md`와 「지킬 기능」 표에 없는 새 기능이다. 지킬 기능에 넣기로 정하면 다음 번호 F-PICKUP-010을 붙인다(정하기 전에는 ID를 쓰지 않는다. 한 번 붙인 ID는 다시 쓰지 못한다).

## 수정 이력

고친 뒤 위 「기능 매핑」 표의 코드 칸을 고쳐 적는다. 상태가 「수정 예정」이면 아직 고치지 않은 것이다.

| 문제 | 수정 파일 | 이 표에서 영향받는 기능 | 상태 |
|---|---|---|---|
| 2 | catalog/pricing.py(새 파일) · catalog/shop_views.py · catalog/templatetags/member.py · templates/partials/header_extra.html(공용) | F-PRICING-001~007 | 수정함(`fixed-2`) — 위 표의 F-PRICING 코드 칸에 `catalog/pricing.py:member_price` · `discount_rate`와 `templatetags/member.py:discount_rate`를 더했다 |
| 3 | reservations/views.py | F-PICKUP-001 · 002 · 003 · 004 · 005 · 006 · 007 · 008 · 009 | 수정함(`reservations/views.py:reservation_new` 두 줄: 휴무 요일 비교 · 하루 한도 합계). 파일 · 함수가 그대로라 위 표의 F-PICKUP 코드 칸은 바뀌지 않았다 |
