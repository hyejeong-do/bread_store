# 문제 1 상품 목록 - 원인 분석

이번 단계에서는 코드를 고치지 않았다. 요청 주소에서 시작해 뷰, 템플릿, 모델 순서로 따라갔다.

## 1. 왜 느린가

### 코드 따라가기

| 순서 | 위치 | 하는 일 | 쿼리 |
|---|---|---|---|
| 요청 | `catalog/urls.py:9` | `/products/`를 `views.product_list`로 보낸다 | |
| 뷰 | `catalog/views.py:29` | `Product.objects.filter(is_active=True).order_by(...)` 쿼리셋만 만든다. `select_related` · `prefetch_related` 없음 | 템플릿이 처음 훑을 때 1개 |
| 뷰 | `catalog/views.py:33` | `?category=` 가 있으면 종류를 조회한다 | 종류 선택 시 1개 |
| 뷰 | `catalog/views.py:37` | `category_nav()`는 `annotate(Count)`로 한 번에 센다 | 1개 |
| 템플릿 | `product_list.html:5` | `products\|length`가 쿼리셋을 한 번 평가한다(결과는 캐시된다) | 위 1개에 포함 |
| 템플릿 | `product_list.html:20` | `product.category.name` - 종류가 미리 안 읽혀서 상품마다 조회 | 상품당 1개 |
| 템플릿, 모델 | `product_list.html:23`, `models.py:54` | `ingredient_names`가 `self.ingredients.order_by("name")`를 부른다. `order_by`는 새 쿼리를 만들어서 미리 읽어 둔 값이 있어도 못 쓴다 | 상품당 1개 |
| 템플릿, 모델 | `product_list.html:24`, `models.py:62` | `stock_total`이 `self.stocks.filter(...).aggregate(...)` | 상품당 1개 |
| 템플릿, 모델 | `product_list.html:27`, `models.py:68` | `rating_summary`가 `self.reviews.filter(...).aggregate(...)`. 같은 줄에서 두 번 부른다(`== '리뷰 없음'` 비교, 표시) | 상품당 2개 |

상품 1개당 1 + 1 + 1 + 2 = 5개다.

### 계산한 쿼리 수와 잰 숫자(`harness/CONTRACT-1.md` 「재현」)

| 화면 | 상품 수 | 계산 | 계산 값 | 잰 값 |
|---|---|---|---|---|
| 케이크 | 20 | 20 x 5 + 목록 1 + 종류 조회 1 + 종류 필터 1 | 103 | 103 |
| 식빵 · 하드빵 | 120 | 120 x 5 + 3 | 603 | 603 |
| 전체 | 600 | 600 x 5 + 목록 1 + 종류 필터 1 | 3,002 | 3,002 |

세 화면 모두 계산 값과 잰 값이 같다. 그래서 원인은 상품 한 줄마다 종류 · 재료 · 재고 · 별점(두 번)을 DB에서 따로 읽는 N+1이다. 시간(98.3 / 517.1 / 2,455.7ms)도 상품 수에 거의 비례해 늘어난다.

## 2. 어떻게 고치나 - 두 방법 비교

| | 방법 A: 뷰에서 값까지 계산해 넘긴다 | 방법 B: 한꺼번에 미리 읽고 모델 속성이 읽어 둔 값을 쓴다 |
|---|---|---|
| 뷰 | `select_related("category")` + 재료 `prefetch_related` + 재고 합 · 별점 합 · 개수를 `annotate`(서브쿼리) | `select_related("category")` + `prefetch_related("ingredients", "stocks__store", "reviews")` |
| 모델 | 그대로 | `ingredient_names` · `stock_total` · `rating_summary`가 `.all()`로 읽어 파이썬에서 거르고 정렬한다 |
| 템플릿 | 속성 이름이 `stock_total` · `rating_summary`와 겹치면 대입이 안 되어서 다른 이름으로 바꾸고, 별점 글자도 따로 만들어야 한다 | 그대로 |
| 바꾸는 파일 | `views.py` + `product_list.html` (2개) | `views.py` + `models.py` (2개) |
| 쿼리 수(예상) | 3~4개 | 목록 1 + 재료 1 + 재고 1 + 매장 1 + 리뷰 1 + 종류 필터 1 = 6개(종류 선택 시 7개) |
| 화면 값 | 별점 반올림 규칙(R5)을 모델과 뷰 두 곳에 쓰게 된다. 한쪽만 고치면 화면마다 값이 달라질 수 있다 | 규칙이 모델 한 곳에만 있다 |
| 제약 | 지킨다(페이지 나누기 없음, 저장해 두기 없음) | 지킨다 |

추천은 방법 B다. 바꾸는 파일 수는 같지만, 템플릿 글자 형식과 R3 · R4 · R5 계산이 지금 모델 한 곳에 그대로 있어서 화면에 보이는 값이 바뀔 여지가 가장 적다. 단점은 모델 속성을 상품 상세도 쓴다는 점이다(아래 3).

방법 B에서 지킬 점:
- 재고는 영업 중인 매장만 더한다(R4). 읽어 둔 재고의 `store.is_open`으로 거른다.
- 별점은 숨김 리뷰를 뺀 평균이고 반올림은 `ROUND_HALF_UP`이다(R5). `round()`를 쓰지 않는다.
- 재료는 이름 가나다순 3개와 「외 N개」(R3)다. 정렬을 파이썬에서 한다.
- 읽어 두는 것은 한 번의 요청 안에서만 쓴다. 요청이 끝나면 사라지므로 다음 요청에는 새 값이 보인다(R7, 제약 2).
- 어떤 입력에도 맞게 고친다. 데이터 값에 맞춘 분기나 상수를 쓰지 않는다.

## 3. 고치면 어디까지 영향이 가나

| 바꿀 코드 | 함께 쓰는 곳(검색 결과) | 영향 |
|---|---|---|
| `views.py:product_list` | `urls.py:9`가 이 뷰 하나만 연결한다 | 목록 전체 행과 종류 필터 화면 |
| `models.py:Product.ingredient_names` | `product_list.html:23` 한 곳 | 목록의 주요 재료 칸 |
| `models.py:Product.stock_total` | `product_list.html:24` 한 곳 | 목록의 재고 칸 |
| `models.py:Product.rating_summary` | `product_list.html:27` 두 번, `product_detail.html:21` | 목록의 평균 별점 칸과 상품 상세의 리뷰 머리 별점 |

- 함께 바뀌는 화면은 상품 상세(`/products/<slug>/`)다. 상세는 미리 읽어 둔 것이 없으므로 `rating_summary`가 `.all()`로 리뷰를 읽어 거른다. 쿼리는 1개 그대로이고 값은 같아야 한다.
- 상세의 재료와 재고 목록(`shop_views.py:24-25`)은 모델 속성을 쓰지 않고 따로 조회하므로 영향이 없다.
- 홈 화면과 종류 필터 개수는 `category_nav()`를 쓰고, 이번에 바꾸지 않는다.
- 회원가 칸은 `show_member_price` 때만 나오고 DB를 읽지 않는다(`templatetags/member.py`). 별개 요청이라 건드리지 않는다.

### 건드리지 않을 파일

- `templates/catalog/product_list.html`, `templates/catalog/product_detail.html`
- `catalog/shop_views.py`, `catalog/templatetags/member.py`, `catalog/context_processors.py`
- `catalog/seeding.py`, `bakery/diagnostics.py`, `harness/` 아래 `.py`, 제공 테스트 도구

### 지킬 기능 후보

체크리스트(`notes/keep-1.md`)에는 지금 예시 한 줄(재고 「품절」)만 있다. 아래 기능을 더해야 한다.

| 기능 | 규칙 | keep-1에 있나 | 바뀌나 |
|---|---|---|---|
| 판매 중인 상품만 보인다 | R1 | 없음 | 뷰를 고치므로 ★ |
| 종류 순서, 상품명 가나다순 | R2 | 없음 | 뷰를 고치므로 ★ |
| 주요 재료 3개까지, 「외 N개」 | R3 | 없음 | 속성을 고치므로 ★ |
| 영업 매장만 더한 재고, 0이면 「품절」 | R4 | 있음(예시) | 속성을 고치므로 ★ |
| 숨김 리뷰를 뺀 별점과 리뷰 수, 없으면 「리뷰 없음」 | R5 | 없음 | 속성을 고치므로 ★ |
| 상품명을 누르면 상세로 간다 | R6 | 없음 | 영향 없음 |
| 재고 · 리뷰 변경이 다음 요청에 보인다 | R7 | 없음 | 읽어 두는 방식이 바뀌므로 ★ |
| 종류 칸에 종류 이름이 보인다 | 규칙 번호 없음 | 없음 | `select_related`로 바뀌므로 ★(새 기능) |
| 상품 상세의 리뷰 머리 별점 | R5(상세) | 없음 | 속성을 함께 쓰므로 ★(새 기능) |

경계 데이터로 넣을 만한 것: 재료 3개와 4개, 영업 매장 재고 0개와 1개, 휴업 매장 재고만 있는 상품, 별점 평균 4.25(4.3으로 올림), 보이는 리뷰 없이 숨김 리뷰만 있는 상품.

## 3-1. 수정 파일을 정한 근거 - 쓰는 곳 검색 결과

저장소 전체(`.venv` 제외)를 검색했다.

| 검색어 | 찾은 곳 | 뜻 |
|---|---|---|
| `ingredient_names` | 정의 `models.py:52`, 사용 `product_list.html:23` | 쓰는 곳이 목록 템플릿 한 곳뿐 |
| `stock_total` | 정의 `models.py:60`, 사용 `product_list.html:24` | 쓰는 곳이 목록 템플릿 한 곳뿐 |
| `rating_summary` | 정의 `models.py:66`, 사용 `product_list.html:27`, `product_detail.html:21` | 목록과 상세 두 화면 |
| `.ingredients` · `.stocks` · `.reviews` | 쿼리를 내는 줄: `models.py:54,62,68`(느린 원인), `shop_views.py:24-26`(상세가 자기 쿼리로 읽음) | 목록 경로에서는 모델 세 줄뿐 |
| `product_list.html` 렌더 | `views.py:40` 한 곳 | 이 템플릿을 쓰는 뷰는 `product_list` 하나 |
| `product_list` 뷰 연결 | `urls.py:9` 한 곳 | 이 뷰는 `/products/` 하나에만 연결 |
| `Product.objects` | `views.py:18,29`, `shop_views.py:62,82`, `reservations/views.py:21,32`, seed, 테스트 도구 | 위 세 속성을 쓰지 않는 곳은 목록 쿼리와 무관 |

이 결과로 정한 것:
- `catalog/models.py`: N+1의 쿼리 세 줄이 여기 있다. 쓰는 곳이 템플릿뿐이라 속성 안을 고치면 호출하는 쪽은 그대로 둘 수 있다. 안 고치면 뷰에서 미리 읽어도 속성이 새 쿼리를 내서 줄지 않는다.
- `catalog/views.py`: 미리 읽기(`select_related` · `prefetch_related`)를 걸 수 있는 자리는 쿼리셋을 만드는 `product_list`뿐이다. 이 뷰는 `/products/` 한 곳에만 연결되어서 다른 화면은 안 바뀐다.
- 템플릿은 수정 파일이 아니다. 방법 B에서는 속성 이름이 그대로라 템플릿을 안 고쳐도 된다.
- 방법 A였다면 같은 검색 결과 때문에 `product_list.html`도 바뀐다: 속성 이름이 겹쳐서 템플릿 23 · 24 · 27줄을 새 이름으로 바꿔야 한다.
- 영향이 번지는 곳은 `rating_summary`를 쓰는 `product_detail.html:21` 한 곳뿐이다(위 3절).

## 4. 근거로 읽은 것

`docs/request-1.md`, `docs/rules-1.md`, `notes/problems.md`, `harness/CONTRACT-1.md`, `catalog/urls.py`, `catalog/views.py`, `catalog/models.py`, `catalog/shop_views.py`, `catalog/templatetags/member.py`, `catalog/context_processors.py`, `templates/catalog/product_list.html`, `templates/catalog/product_detail.html`.

직접 실행으로 확인한 것은 `measure.py 1 --label repro`의 쿼리 수뿐이다. 방법 B의 쿼리 수(6~7개)는 코드에서 센 예상이다. 고친 뒤 `check.py 1 --label after`로 확인해야 한다.
