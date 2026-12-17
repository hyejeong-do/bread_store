# 문제 2 원인 분석 - 골드 회원 금액이 화면마다 다르다

근거: `docs/request-2.md`, `docs/rules-2.md`, `notes/problems.md` 「요청 2」, `notes/keep-2.md`, `harness/CONTRACT-2.md` 「문제 기록」, `harness/results/2/measure-repro.json`, 직접 연 코드. 잰 숫자는 1단계 측정 기록(커밋 3d69aef, 지금 HEAD와 같다)에서 옮겼다. `git status --short`로 보면 그 뒤 앱 코드 변경이 없어 다시 재지 않았다. 이 분석에서 직접 실행한 명령은 `git status --short`와 `harness/check.py 2`(영향 범위 표 읽기 확인)뿐이다.

## 1. 잰 숫자 (골드, 호두 깜빠뉴 4,350원 2개)

| 화면 | 보인 값(측정) | 규칙(P2, P3)으로 계산한 값 |
|---|---|---|
| 목록 | 3,910원 | 4,350 x 90 / 100 = 3,915 -> 3,910원 |
| 상세 | 3,910원 | 3,910원 |
| 장바구니 단가 / 합계 | 3,920원 / 7,840원 | 3,910원 / 7,820원 |
| 주문 완료 단가 / 금액 | 3,910원 / 7,820원 | 3,910원 / 7,820원 |
| 헤더 배너 | 골드 회원 10% 할인 | 설정 10%면 같음(P4) |

- 할인율을 15%로 덮어쓰면 목록과 상세만 3,690원으로 따라가고, 장바구니(3,920원), 주문(3,910원), 배너(10%)는 그대로다(설정 반영 화면 2/5).
- 설정 참조 2곳(`catalog/shop_views.py:17`, `catalog/templatetags/member.py:16`), 하드코딩 3곳(`catalog/shop_views.py:70`, `:92`, `templates/partials/header_extra.html:11`), 15%로 바꿀 곳 4곳.

## 2. 코드 따라가기

| 화면 | 코드 경로 | 할인율을 얻는 법 | 끝자리 처리 |
|---|---|---|---|
| 목록 `/products/` | `catalog/urls.py:9` -> `catalog/views.py:27` product_list -> `templates/catalog/product_list.html:2` load, `:22` member_price 필터 | `catalog/templatetags/member.py:16` 설정 참조 | `member.py:17-18` 정수식, 10원 미만 버림 |
| 상세 `/products/<slug>/` | `catalog/urls.py:10` -> `catalog/shop_views.py:14` product_detail -> `templates/catalog/product_detail.html:9` | `shop_views.py:17` 설정 참조 | `shop_views.py:18-19` 정수식, 버림 |
| 장바구니 `/cart/` | `catalog/urls.py:12` -> `shop_views.py:59` cart_view -> `templates/catalog/cart.html:13,15,20` | 설정을 읽지 않는다. `shop_views.py:70`에 `0.9` | `shop_views.py:70` Decimal(price * 0.9).quantize(1E1, ROUND_HALF_UP), 반올림 |
| 주문 `POST /order/` -> `/order/<번호>/` | `catalog/urls.py:15` -> `shop_views.py:78` order_create(OrderLine, Order 저장 `:96-99`) -> `catalog/urls.py:16` -> `shop_views.py:104` order_complete -> `templates/catalog/order_complete.html:12,14,19` | 설정을 읽지 않는다. `shop_views.py:92`에 `0.9` | `shop_views.py:92` int(price * 0.9) // 10 * 10, 버림 |
| 헤더 배너(모든 화면) | `templates/base.html:57` include -> `templates/partials/header_extra.html:11` | 설정을 읽지 않는다. 문구 `10%`를 직접 적음 | 해당 없음 |

- 등급은 세션 `member_tier`에서 읽는다(`shop_views.py:16,60,80`, `catalog/context_processors.py:7`). 목록의 회원가 칸을 보일지는 컨텍스트 프로세서의 `show_member_price`(`context_processors.py:11`)가 정한다.
- 템플릿마다 회원가를 한 번씩만 찍는다(목록 `:22`, 상세 `:9`, 장바구니 `:13`, 주문 `:12`).

## 3. 계산과 잰 값 대조

| 화면 | 코드대로 한 계산 | 결과 | 측정값 | 맞나 |
|---|---|---|---|---|
| 상세 | `shop_views.py:18` 4350 x 90 // 100 = 3915, `:19` 3915 - 3915 % 10 = 3910 | 3,910원 | 3,910원 | 맞다 |
| 목록 | `member.py:17-18` 같은 식 | 3,910원 | 3,910원 | 맞다 |
| 장바구니 | `shop_views.py:70` 4350 x 0.9 = 3915.0, 10원 단위 ROUND_HALF_UP -> 3920, `:73` x 2 = 7840 | 3,920원 / 7,840원 | 3,920원 / 7,840원 | 맞다 |
| 주문 | `shop_views.py:92` int(3915.0) // 10 x 10 = 3910, `:95` x 2 = 7820 | 3,910원 / 7,820원 | 3,910원 / 7,820원 | 맞다 |
| 15%일 때 | 목록, 상세는 설정을 읽어 4350 x 85 // 100 = 3697 -> 3690. 장바구니, 주문, 배너는 숫자를 직접 적어 그대로 | 2/5 | 2/5 | 맞다 |

- 모든 화면의 측정값이 「규칙이 다섯 곳에 흩어져 있고 장바구니만 반올림한다」는 한 원인으로 설명된다.
- float 곱 4350 x 0.9가 정확히 3915.0인지는 실행해 보지 않았다(코드에서 계산한 예상). 실측 3,920과 맞는다.

## 4. 원인

회원가 규칙(할인율 읽기와 10원 미만 버림)이 한 곳에 없고 화면 코드 다섯 곳에 따로 적혀 있다. 상세 뷰와 목록 필터는 설정을 읽어 버림하는 같은 식을 각자 적었고, 장바구니 뷰와 주문 뷰는 설정을 읽지 않고 0.9를 적었으며, 헤더 배너는 문구 10%를 적었다. 장바구니만 끝자리 처리가 반올림(ROUND_HALF_UP)이라 끝자리가 5인 3,915가 3,920이 된다. 같은 이유로 할인율 설정을 바꾸면 설정을 읽는 두 화면만 따라간다.

제약 2는 끝자리 처리 규칙도 화면 코드에 적지 말라고 한다. 지금 상세 뷰(`shop_views.py:18-19`)와 목록 필터(`member.py:17-18`)에도 버림 식이 적혀 있으니, 이 둘도 고칠 대상이다.

## 5. 15%로 바꿀 곳 (지금 코드)

| 곳 | 이유 |
|---|---|
| `bakery/settings.py:69` | 할인율 설정. 목록(`member.py:16`)과 상세(`shop_views.py:17`)는 이것만 바꾸면 따라간다 |
| `catalog/shop_views.py:70` | 장바구니가 `0.9`를 직접 쓴다. 0.85로만 바꾸면 3,697.5가 반올림되어 3,700원이 되므로 반올림 방식도 고쳐야 한다(예상, 실행하지 않음) |
| `catalog/shop_views.py:92` | 주문이 `0.9`를 직접 쓴다 |
| `templates/partials/header_extra.html:11` | 배너 문구 `10%`를 직접 적었다 |

4곳. 측정 기록의 「15%로 바꿀 곳」 4와 맞다. 주석의 「10%」(`shop_views.py:69`, `:92` 줄 끝)는 동작과 무관해 세지 않았다.

## 6. 고칠 방법 두 가지 비교

| 항목 | 방법 A(추천): 공용 계산 파일 `catalog/pricing.py`를 새로 만든다 | 방법 B: 새 파일 없이 `member.py` 필터를 규칙의 한 곳으로 쓴다 |
|---|---|---|
| 내용 | `pricing.py`에 할인율 읽기(설정 참조 1곳)와 회원가 계산(정수식, 10원 미만 버림)을 둔다. 상세, 장바구니, 주문 뷰와 `member_price` 필터는 이 계산을 부른다. `member.py`에 배너용 할인율 필터를 더하고, `header_extra.html`은 그 필터로 문구의 숫자를 만든다 | `shop_views.py`가 `catalog.templatetags.member`의 `member_price`를 가져다 상세, 장바구니, 주문에서 쓴다. `member.py`에 할인율 필터를 더해 배너가 쓴다 |
| 바꾸는 파일 | 4개: `catalog/pricing.py`(새), `catalog/shop_views.py`, `catalog/templatetags/member.py`, `templates/partials/header_extra.html` | 3개: `catalog/shop_views.py`, `catalog/templatetags/member.py`, `templates/partials/header_extra.html` |
| 화면 값이 바뀔 여지 | 장바구니 단가 3,920원 -> 3,910원, 합계 7,840원 -> 7,820원(규칙대로). 나머지는 그대로 | 같다 |
| 같은 규칙이 여러 곳에 남나 | 설정 참조 1곳, 버림 규칙 1곳(`pricing.py`) | 설정 참조 1곳, 버림 규칙 1곳(`member.py`) |
| 제약 1(설정 한 곳) | 지킨다 | 지킨다(상세의 설정 참조를 지우면) |
| 제약 2(화면 코드에 숫자, 버림 규칙 금지) | 지킨다. 뷰, 템플릿, 템플릿 필터에 숫자와 버림 식이 없다 | 버림 식이 템플릿 필터(템플릿이 부르는 화면 코드)에 남는다. 필터를 화면 코드로 보면 어긋난다 |
| 제약 3, 4 | 설정값 그대로, 표시 형식 그대로 | 같다 |
| 구조 | 뷰와 필터가 같은 계산 모듈을 부른다 | 뷰가 템플릿 필터 모듈에 기댄다(층이 거꾸로) |
| 15%로 바꿀 곳 | 설정 1곳 | 설정 1곳 |

추천: 방법 A. B가 파일이 하나 적지만, 제약 2를 확실히 지키는 쪽은 A다(절차 4: 제약을 지키는 방법만 후보). 화면 값은 두 방법이 같다.

함께 본 변형: 배너 할인율을 `catalog/context_processors.py`가 넘기게 하는 길(이전 추천안, 파일 5개)도 있다. 하지만 모든 요청이 지나는 공용 파일을 하나 더 바꾸게 되어 고르지 않았다. 배너는 템플릿 필터로 받으면 컨텍스트 프로세서를 건드리지 않아도 된다.

세부 설계(함수 이름, 시그니처)는 수정 단계에서 codebase-design으로 정한다. 이 분석은 「할인율 읽기와 계산을 한 파일로 모은다, 계산은 float 없는 정수식으로 10원 미만을 버린다」까지만 정한다.

## 7. 범위 근거: 이름 검색 결과 (저장소 전체, .venv 제외)

| 바꿀 코드 | 쓰는 곳 |
|---|---|
| `member_price` 필터 | 정의 `catalog/templatetags/member.py:14`. 사용 `templates/catalog/product_list.html:22` 한 곳. `{% load ... member %}`가 있는 템플릿도 `product_list.html:2` 하나뿐 |
| `shop_views.product_detail` | `catalog/urls.py:10`. 결과는 `templates/catalog/product_detail.html:9`가 보인다 |
| `shop_views.cart_view` | `catalog/urls.py:12`. `templates/catalog/cart.html:13,15,20` |
| `shop_views.order_create` | `catalog/urls.py:15`. 저장한 값을 `shop_views.py:104` order_complete -> `templates/catalog/order_complete.html:12,14,19`가 보인다 |
| `templates/partials/header_extra.html` | `templates/base.html:57` include. base.html을 확장하는 화면: `templates/catalog/home.html:1`, `product_list.html:1`, `product_detail.html:1`, `cart.html:1`, `order_complete.html:1`, `templates/reservations/new.html:1`, `done.html:1` |
| 설정 `MEMBER_DISCOUNT_RATES` | 정의 `bakery/settings.py:69`(값은 바꾸지 않는다). 읽는 곳 `catalog/shop_views.py:17`, `catalog/templatetags/member.py:16` |
| 문자 `0.9`, `10%`(코드) | `catalog/shop_views.py:70`, `:92`, `templates/partials/header_extra.html:11` |
| `catalog.context_processors.member` | `bakery/settings.py:43` 등록. 할인율은 다루지 않는다(`context_processors.py:6-13`) |

- 수정 파일이 이 넷인 이유: 계산식이나 할인 숫자, 문구가 실제로 적힌 곳이 `shop_views.py`, `member.py`, `header_extra.html`이고, 계산을 모을 새 파일이 `catalog/pricing.py`다. 하네스의 앱 코드 목록에도 `catalog/pricing.py`가 있다(`harness/problems/p2_member_price.py:26-27`).
- 다른 파일이 아닌 이유: 목록, 상세, 장바구니, 주문 완료 템플릿은 계산된 값을 won 필터로 찍기만 한다(제약 4로 표시 형식은 그대로). `catalog/models.py`는 단가를 저장만 한다(`models.py:101`). `catalog/views.py`는 회원가를 계산하지 않는다(필터를 쓰는 곳은 템플릿뿐). `catalog/context_processors.py`는 등급만 넘긴다. `bakery/settings.py`는 제약 3 때문에 그대로 둔다.

## 8. 영향 범위와 체크리스트 대조

| 영향을 받는 기능(화면의 말) | 검증 기준 번호 | 체크리스트 `notes/keep-2.md` |
|---|---|---|
| 상품 목록에서 골드 회원가를 보여 주는 부분 | P2 | 없음 |
| 상품 상세에서 회원가를 보여 주는 부분 | P2 | 없음 |
| 장바구니의 단가, 줄 금액, 합계 | P1, P2, P3(단가는 지금 틀려 재현 C1이 맡는다) | 없음 |
| 주문 완료의 단가, 줄 금액, 주문 금액과 저장되는 단가 | P1, P2, P3 | 없음 |
| 헤더의 골드 할인 배너(모든 화면) | P4 | 없음 |
| 일반 등급에 모든 화면에서 정가가 보이는 부분 | P1 | F-PRICING-001 있음 |
| 픽업 예약 화면 헤더의 할인 배너 | 새 기능 | 없음 |

- 고친 뒤에는 `header_extra.html`이 `member.py`와 `pricing.py`를 불러, 두 파일이 모든 화면에서 로드된다.
- 경계 데이터 후보(규칙으로 계산): 할인율 10%에서 4,350 -> 3,915 -> 3,910원(끝자리 5, 버림과 반올림이 갈림), 5,000 -> 4,500원(버릴 끝자리 없음), 2,990 -> 2,691 -> 2,690원(규칙 예시). 할인율 15%에서 4,350 -> 3,697 -> 3,690원, 배너 「골드 회원 15% 할인」. 일반 등급 4,350 -> 4,350원.

## 9. 직접 확인하지 못한 것(추측)

- 추측: float 곱 4350 x 0.9, 4350 x 0.85의 정확한 값(3915.0, 3697.5)은 실행하지 않고 계산했다. 3,920은 실측과 맞는다.
- 추측: 장바구니에서 0.9만 0.85로 바꾸면 3,700원이 된다(실행하지 않음).
- 추측: 고친 뒤 `shop_views.py`의 `Decimal`, `ROUND_HALF_UP`, `settings` import가 쓰이지 않게 되어 지울 수 있다(수정 단계에서 확인).
- 추측: 공용 헤더에 필터 load가 하나 더해져도 다른 화면의 동작은 바뀌지 않는다(골드일 때 배너 문구 숫자만 설정을 따른다).
