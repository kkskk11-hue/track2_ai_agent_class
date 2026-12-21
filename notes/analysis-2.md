# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

분석 도구: `diagnosing-bugs`(CLAUDE.md 「이번 작업」). 코드는 고치지 않았다. 결과의 요약은 `harness/CONTRACT-2.md` 「문제 기록」의 「원인 분석 추천안」과 「영향 범위」 표의 앞 세 칸에 있다.

## 읽은 것
- `docs/request-2.md` · `docs/rules-2.md`(P1~P4, 제약 1~4) · `notes/problems.md` 「요청 2」 · `harness/CONTRACT-2.md` 「문제 기록」 · `notes/keep-2.md` · `harness/results/2/measure-repro.json`
- 코드: `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` · `templates/catalog/{product_list,product_detail,cart,order_complete}.html` · `bakery/settings.py:69` · `harness/problems/p2_member_price.py`

## 피드백 루프 (diagnosing-bugs Phase 1)
- 명령 하나: `.\.venv\Scripts\python.exe harness\measure.py 2 --label <이름>` (몇 초, 매번 같은 값, 에이전트가 혼자 실행)
- 증상을 그대로 낸다: 상세 3,910원 · 장바구니 단가 3,920원 / 합계 7,840원 · 주문 7,820원 · 배너 「골드 회원 10% 할인」
- 15%로 덮어쓰면 따르는 화면이 2/5라서, 두 번째 증상(고칠 곳 수)도 이 명령으로 잰다.
- 결과: `harness/results/2/measure-repro.json`(재현), `measure-diag-a.json`(분석 중 다시 잰 값, 같음)

## 따라간 경로
| 화면 | 코드 | 계산 | 설정을 읽나 |
|---|---|---|---|
| 상세 | `catalog/shop_views.py:17-19` | 정가×(100−율)//100, 10원 미만 버림 | 읽음 |
| 목록 | `catalog/templatetags/member.py:16-18`(`product_list.html:22`) | 상세와 같은 식(복사본) | 읽음 |
| 장바구니 | `catalog/shop_views.py:68-70` | `Decimal(정가*0.9).quantize(1E1, ROUND_HALF_UP)` | 안 읽음, `0.9` 직접 적음 |
| 주문 | `catalog/shop_views.py:91-92` | `int(정가*0.9)//10*10` | 안 읽음, `0.9` 직접 적음 |
| 배너 | `templates/partials/header_extra.html:11` | 문구 「10%」 직접 적음 | 안 읽음 |

## 후보와 계산 (원인의 기준: 3,910원과 3,920원이 모두 나와야 한다)
| 후보 | 계산 | 3,910원 · 3,920원이 나오나 | 판정 |
|---|---|---|---|
| 장바구니 반올림 vs 주문 · 상세 · 목록 버림 | 4,350×0.9=3,915 → 장바구니 반올림 3,920원, 나머지 버림 3,910원. 2개면 7,840원 / 7,820원 | 둘 다 나온다 | **원인** |
| 설정값이 잘못됨 | 설정 10 → 상세 4,350×90÷100=3,915 → 3,910원 | 3,920원은 안 나온다 | 버림 |
| 템플릿 필터와 상세 뷰의 식이 다름 | 둘 다 같은 식 → 3,910원 | 3,920원은 안 나온다 | 버림 |

- 주문 금액이 7,820원(= 3,910×2)이라 주문 쪽은 규칙(P2)과 같다. 규칙과 어긋나는 곳은 장바구니 하나다.
- 근본 원인은 계산식이 5곳에 따로 있다는 점이다(상세 · 목록은 설정을 읽는 복사본 둘, 장바구니 · 주문 · 배너는 `0.9`/`10%`를 직접 적음). 그래서 반올림/버림이 어긋나고, 할인율을 바꿔도 따라가지 않는다.

## 할인율을 15%로 바꾸려면 (지금 코드 기준)
| 구분 | 곳 | 파일:줄 |
|---|---|---|
| 설정 | 할인율 | `bakery/settings.py:69` |
| 화면 코드 | 장바구니 단가 | `catalog/shop_views.py:70` |
| 화면 코드 | 주문 단가 | `catalog/shop_views.py:92` |
| 템플릿 | 헤더 배너 문구 | `templates/partials/header_extra.html:11` |

- 합계 4곳. 측정 도구 출력 「15%로 바꿀 곳: 4곳 (설정 1 + 설정을 반영하지 않는 화면 3)」과 같다.
- 15%로 덮어쓴 결과: 목록 · 상세는 따라가고(O) 장바구니 3,920원 · 주문 3,910원 · 배너 「10%」는 따라가지 않는다(X) → 2/5.
- 고친 뒤 목표: 설정 참조 1곳, 하드코딩 0곳, 15%로 바꿀 곳 1곳.

## 방법 견주기
| | A. 회원가 함수 `catalog/pricing.py` 신설 | B. `member.py`의 템플릿 필터를 뷰도 씀 | C. 세 곳 제자리 수정 | D. 설정값만 바꿈 |
|---|---|---|---|---|
| 내용 | 설정을 읽고 10원 미만 버림 하는 함수 하나. 상세 · 장바구니 · 주문 · 목록 필터가 부름. 배너는 같은 파일의 할인율을 필터로 받음 | 뷰가 `member.py`의 함수를 가져다 씀. 배너용 필터도 `member.py`에 추가 | 장바구니 · 주문 식을 상세 식으로 고치고 배너를 문맥 변수로 받음 | `MEMBER_DISCOUNT_RATES` 조정 |
| 바꾸는 파일 수 | 4개(새 파일 1 포함): pricing.py · shop_views.py · member.py · header_extra.html | 3개: shop_views.py · member.py · header_extra.html | 3개: shop_views.py · header_extra.html · context_processors.py(공용) | — |
| 화면 값이 달라질 위험 | 장바구니 3,920→3,910원으로만 달라짐(규칙대로). 일반 등급은 할인율 0이면 정가를 돌려줘야 함 | A와 같음 | 계산식이 3곳에 남아 다시 어긋날 수 있음 | — |
| 효과 | 계산 1곳 · 설정 참조 1곳 · 하드코딩 0곳 | 같음 | 하드코딩 0곳이 되지만 설정 참조가 3곳 이상, 식이 중복 | 효과 없음 |
| 단점 | 파일 하나 늘어남 | 뷰가 템플릿 필터 모듈에 기대는 구조 | 중복이 그대로라 원인(식이 여러 곳)이 남음 | 제약 3 위반 · 화면이 안 따라감 |
| 판정 | **추천** | 차선 | 비추천 | 버림(제약 3) |

## 결론
- 추천: 방법 A. 수정 파일 `catalog/pricing.py` · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `templates/partials/header_extra.html`.
- 건드리지 않을 파일: `bakery/settings.py`(제약 3) · `catalog/context_processors.py` · `catalog/views.py` · `catalog/models.py` · `templates/catalog/` · `templates/base.html` · seed · `bakery/diagnostics.py` · `reservations/` · `harness/` · 테스트.
- 영향 화면: 상세 · 목록의 회원가, 장바구니 · 주문 완료의 금액, 모든 화면 헤더 배너. `header_extra.html`은 모든 화면이 실행하는 공용 파일이다.
- 고친 뒤 확인: `check.py 2 --label after`에서 장바구니 단가 3,910원 · 설정 반영 5/5 · 설정 참조 1곳 · 하드코딩 0곳.
- 주의: 새 함수는 할인율 0(일반 등급)이면 정가를 그대로 돌려줘야 한다. 같은 식을 쓰면 정가 4,355원이 4,350원으로 깎여 P1을 어긴다.
- 한계: 코드와 측정으로 확인했고 수정은 하지 않았다. 새 함수가 일반 등급에 정가를 돌려주는지는 수정 단계에서 테스트로 확인한다(추측).
- 체크리스트: `notes/keep-2.md`에는 F-PRICING-001 예시 한 줄뿐이라 영향받는 기능 대부분이 없다. 테스트 단계에서 ★ 줄로 더해야 한다.
