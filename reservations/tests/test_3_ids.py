"""문제 3 ID 검사: 매핑(notes/FEATURE_MAP.md)과 test_3_*.py 주석의 ID가 맞는지 본다. 공통 로직은 catalog/tests/ids.py."""

from django.test import SimpleTestCase

from catalog.tests import ids


class FeatureIdsTest(SimpleTestCase):
    # ID 형식, 중복, 매핑과 테스트 주석의 어긋남을 잡는다 (문제 3)
    def test_ids_match_map_and_comments(self):
        problems = ids.check_problem(3)
        self.assertEqual([], problems, "\n" + "\n".join(problems))
