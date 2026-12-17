"""문제 2 ID 검사: 매핑(notes/FEATURE_MAP.md)과 test_2_*.py 주석의 ID가 맞는지 본다. 공통 로직은 ids.py."""

from django.test import SimpleTestCase

from catalog.tests import ids

SAMPLE_MAP = """\
## 문제 2 회원가

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급은 정가다 | a.py:f | T-PRICING-001-FUNC-001 → test_p1_a<br>T-PRICING-001-FUNC-002 → test_p1_b | P1 |
| F-PRICING-002 | 골드 회원가 | a.py:g | | P2 |
"""


class FeatureIdsTest(SimpleTestCase):
    # ID 형식, 중복, 매핑과 테스트 주석의 어긋남을 잡는다 (문제 2)
    def test_ids_match_map_and_comments(self):
        problems = ids.check_problem(2)
        self.assertEqual([], problems, "\n" + "\n".join(problems))


class IdCheckerSelfTest(SimpleTestCase):
    # 검사 로직이 어긋남을 실제로 잡는지 본다: 맞는 짝은 통과하고 테스트 칸이 빈 행은 건너뛴다
    def test_matching_pair_passes_and_empty_row_is_skipped(self):
        rows = ids.parse_map(SAMPLE_MAP)
        comments = ids.parse_test_text(
            "    # 기능: x (P1) / F-PRICING-001 / T-PRICING-001-FUNC-001\n    def test_p1_a(self):\n        pass\n"
            "    # 기능: y (P1) / F-PRICING-001 / T-PRICING-001-FUNC-002\n    def test_p1_b(self):\n        pass\n",
            "x.py",
        )
        self.assertEqual([], ids.check_map(rows) + ids.check_comments(comments) + ids.check_against_map(2, rows, comments))

    # 형식이 틀린 ID, 겹친 ID, 기능과 다른 번호의 테스트 ID를 잡는다
    def test_bad_format_duplicate_and_number_mismatch_are_caught(self):
        text = SAMPLE_MAP + (
            "| F-PRICING-001 | 겹친 기능 | a.py:f | T-PRICING-009-FUNC-001 → test_x<br>T-PRICING-001-BAD-001 → test_y | P3 |\n"
            "| F-PRICE-003 | 틀린 영역 | a.py:f | | P4 |\n"
        )
        problems = "\n".join(ids.check_map(ids.parse_map(text)))
        self.assertIn("기능 ID가 겹친다 (F-PRICING-001)", problems)
        self.assertIn("T-PRICING-009-FUNC-001의 영역 또는 번호가 기능 ID F-PRICING-001와 다르다", problems)
        self.assertIn("테스트 ID 형식이 틀렸다 (T-PRICING-001-BAD-001)", problems)
        self.assertIn("기능 ID 형식이 틀렸다 (F-PRICE-003)", problems)

    # 매핑과 테스트 주석이 어긋나면(주석 없음, 이름 다름, 매핑에 없음) 잡는다
    def test_map_and_comment_drift_is_caught(self):
        rows = ids.parse_map(SAMPLE_MAP)
        comments = ids.parse_test_text(
            "# 기능: x (P1) / F-PRICING-001 / T-PRICING-001-FUNC-001\ndef test_renamed(self):\n    pass\n"
            "# 기능: z (P2)\ndef test_p2_no_id(self):\n    pass\n"
            "# 기능: w (P2) / F-PRICING-002 / T-PRICING-002-FUNC-001\ndef test_p2_unmapped(self):\n    pass\n",
            "x.py",
        )
        problems = "\n".join(ids.check_comments(comments) + ids.check_against_map(2, rows, comments))
        self.assertIn("test_p2_no_id: 바로 위 주석 끝에 「기능 ID, 테스트 ID」가 없다", problems)
        self.assertIn("T-PRICING-001-FUNC-001의 이름이 매핑(test_p1_a)과 다르다 (test_renamed)", problems)
        self.assertIn("매핑의 T-PRICING-001-FUNC-002(test_p1_b)를 테스트 주석에서 찾지 못했다", problems)
        self.assertIn("test_p2_unmapped의 T-PRICING-002-FUNC-001가 매핑 문제 2 절에 없다", problems)
