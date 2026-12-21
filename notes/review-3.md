# 문제 3 코드 리뷰 (review-diff)

비교 기준: `fixed-2` 태그가 아직 없어 `git diff -- reservations/views.py`(HEAD)와 `git diff baseline-3`으로 대신 봤다 · 검증 기준: `harness/CONTRACT-3.md` · 원인 분석: `notes/analysis-3.md`

**결론: 필수 수정 없음. 참고 2건.**

| 확인 | 결과 | 근거 |
|---|---|---|
| 약속한 범위 | 통과 | `git diff baseline-3`을 `reservations` · `harness` · `bakery` · `docs`로 좁히면 `reservations/views.py` 한 파일(2 insertions, 2 deletions)만 바뀜. `reservations/tests` · `harness`는 `baseline-3`과 같음 |
| 앱 폴더 밖 변경 | 통과 | 앱 파일이 아닌 변경은 `notes/review-2.md`뿐 |
| 문제 2 변경과 섞임 | 해당 없음 | 문제 2의 4개 파일은 이번 리뷰에서 보지 않음 |
| 제약 1: 우선순위 순서 | 통과 | `views.py:46-70` `if/elif` 순서 그대로. 회귀 PRIO 통과 |
| 제약 2: 저장·알림 | 통과 | `views.py:78-84` diff에 없음. 회귀 OK 통과 |
| 제약 3: 문구·숫자 | 통과 | 안내 문구와 상수는 diff에 없음 |
| 휴무 요일 비교 | 통과 | `views.py:51` `pickup_date.weekday()`(월=0)와 `closed_weekday`(`models.py:14`, 0=월)가 같은 체계. 재현 C1 통과 |
| `pickup_at__date`가 서울 날짜 기준인가 | 통과 | `bakery/settings.py:59,61` `TIME_ZONE="Asia/Seoul"` · `USE_TZ=True`, `__date`는 현재 시간대로 변환해 비교. 재현 C2 통과 |
| 값에 맞춘 분기 | 통과 | 특정 요일 · 수량 · 날짜 분기나 상수 없음 |
| 영향 범위 기능 | 통과 | `[회귀 테스트] 7개 중 7개 통과` · 테스트 없는 기능 0개 |
| 완료 조건 | 통과 | `[재현 테스트] 2개 중 2개 통과` · `check.py all` 통과 |

## 지적

**필수 수정**: 없음

**참고**
1. `reservations/views.py:66` — 자정 근처(00:30 · 23:30) 예약으로 날짜 경계를 검증하는 테스트는 없다(추측). 영업시간이 08:00~20:00라 지금 데이터에서는 걸리지 않는다. 자정을 넘기는 매장이 생기면 경계 테스트를 더한다.
2. 작업 트리 — `fixed-2` 태그가 없어 `[범위]`를 공식 출력으로 확인하지 못했다. 문제 2를 커밋하고 `fixed-2`를 단 뒤 `check.py 3 --label after --base fixed-2`로 다시 확인한다.
   - (해결) 커밋을 문제 2 `5e2b953`(`fixed-2`)와 문제 3 `7ef2aa2`로 나눠 다시 만들었고, `[범위] 통과 — fixed-2 뒤 수정 파일 1개 중 1개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로`를 확인했다.

---

# 두 번째 리뷰 — requesting-code-review (범위: fixed-2 `5e2b953` ~ `7ef2aa2`)

**결론: 문제 3 수정은 명세 · 제약과 맞고 결함을 찾지 못했다. 필수 수정: 없음. Ready to merge: Yes.** (담당이 실행한 검사: `check.py 3` 회귀 7/7 · 재현 2/2 · ids 6/6 통과. `check.py all`은 담당이 실행하지 않았다.)

### Strengths
- 변경은 `reservations/views.py` 두 줄뿐이고 승인된 수정 파일 하나다.
- 휴무 비교(`views.py:51`)가 `pickup_date.weekday()`(월=0)라 `models.py:14`의 `closed_weekday`(0=월…6=일)와 체계가 같고, 안내 문구의 `WEEKDAYS[setting.closed_weekday]`(`views.py:52`)와도 맞는다.
- 한도 합계(`views.py:66`)는 `pickup_at__date=pickup_date`로 바뀌었고 `store` · `product` 필터를 그대로 둬 다른 매장 · 상품이 섞이지 않는다.
- 시간대가 일관된다: `bakery/settings.py:59,61` `TIME_ZONE="Asia/Seoul"` · `USE_TZ=True`, `__date`는 현재 시간대 기준. `reservations/status.py:25`도 `localtime(pickup_at).date()`로 묶어 예약 현황과 한도 합계의 「그날」이 같다.
- 규칙 판단 순서(RP5→RP4→RP1→RP2→RP3→RP6), 안내 문구, 숫자, 저장 · 알림 코드(`views.py:78,82`)는 diff에 없고 값에 맞춘 분기나 상수도 없다.
- 영향 범위 테스트가 이 코드를 실제로 실행한다: `test_c1`(월요일 거절 · 일요일 접수 · 휴무 안내 우선), `test_c2`(같은 날 다른 시각 합산 · 한도 딱 채움 · 다른 날 제외), 회귀 `test_rp6` · `test_prio`.

### Issues
#### Critical (Must Fix)
없음.
#### Important (Should Fix)
없음.
#### Minor (Nice to Have)
1. `reservations/views.py:66` — 한 줄이 길고 날짜 기준을 설명하는 주석이 없다(51행에는 있다). 가독성뿐이다.
2. `reservations/tests/test_3_problem.py:50-52` — 자정 경계(23:59 / 00:00)와 다른 매장 · 다른 상품이 합계에 안 섞이는지는 테스트가 직접 보호하지 않는다. 영업시간이 08~20시라 지금은 걸리지 않는다. 베이스라인 뒤에는 테스트를 고치지 않으므로 이번 범위에서 고칠 것이 아니라 참고다.

### Recommendations
- 이대로 병합해도 된다. 경계 테스트 공백은 다음 베이스라인을 만들 때 고려한다.

### Declined to judge
- 동시 요청에서 한도를 초과하는 경쟁 상태: 규칙 · 명세가 다루지 않고 이번 수정 범위 밖(기존 구조 그대로).
- 검증 가드 `views.py:49`와 `now = localtime()`(`views.py:41`): 문제 3 원인이 아니고 수정 대상도 아니다.
- `notes/review-3.md` · 「문제 기록」 절 변경: 지시에 따라 위반으로 보지 않았다.
- 취소된 예약의 합계 제외: `Reservation`에 취소 상태 필드가 없고 명세도 다루지 않는다(추측: 취소 기능이 없다).

### Assessment
**Ready to merge? Yes** — 두 줄 수정이 RP1(월=0 체계)과 RP6(그날 전체 합계)을 정확히 구현했고, 제약 1~3과 수정 파일 범위를 지켰다.
