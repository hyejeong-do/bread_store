"""기능 ID, 테스트 ID 검사의 공통 로직.

notes/FEATURE_MAP.md의 기능 행과 테스트 파일의 주석을 읽어 ID 형식, 중복, 어긋남을 찾는다.
문제마다의 검사 테스트(catalog/tests/test_2_ids.py, reservations/tests/test_3_ids.py)가 이 파일의 함수를 부른다.
ID 규칙은 CLAUDE.md 「ID 규칙」을 따른다.
"""

import re
from collections import namedtuple
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP_PATH = ROOT / "notes" / "FEATURE_MAP.md"

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")

_DOMAIN_ALT = "|".join(DOMAINS)
_TYPE_ALT = "|".join(TYPES)
FEATURE_RE = re.compile(rf"F-({_DOMAIN_ALT})-(\d{{3}})")
TEST_RE = re.compile(rf"T-({_DOMAIN_ALT})-(\d{{3}})-({_TYPE_ALT})-(\d{{3}})")
# 테스트 바로 위 주석의 끝: 기능 ID, 구분 기호, 테스트 ID 순서. 형식이 틀린 ID도 잡도록 느슨하게 읽는다.
COMMENT_RE = re.compile(r"(F-[A-Z]+-\d+)\W+(T-[A-Z]+-\d+-[A-Z]+-\d+)\s*$")

MapRow = namedtuple("MapRow", "problem line cell_count feature_id tests")
TestComment = namedtuple("TestComment", "file line name feature_id test_id")


def _parse_tests_cell(cell):
    """테스트 칸을 [(테스트 ID, 이름 또는 None)]로 읽는다. 빈 칸은 빈 목록이다."""
    if cell in ("", "-"):
        return []
    entries = []
    for part in cell.split("<br>"):
        test_id, arrow, name = part.partition("→")
        entries.append((test_id.strip(), name.strip() if arrow else None))
    return entries


def parse_map(text):
    """매핑 문서에서 「기능 ID」 머리말의 표 행을 읽는다. 절 제목 「## 문제 N …」로 문제 번호를 정한다."""
    rows = []
    problem = None
    in_feature_table = False
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("#"):
            heading = re.match(r"##\s+문제\s+(\d+)", line)
            problem = int(heading.group(1)) if heading else None
            in_feature_table = False
            continue
        if not line.startswith("|"):
            in_feature_table = False
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] == "기능 ID":
            in_feature_table = True
            continue
        if not in_feature_table or set(cells[0]) <= set("-: "):
            continue
        tests = _parse_tests_cell(cells[3]) if len(cells) > 3 else []
        rows.append(MapRow(problem, number, len(cells), cells[0], tests))
    return rows


def parse_test_text(text, label):
    """테스트 파일에서 test_ 메서드마다 바로 위 주석 끝의 ID를 읽는다. ID가 없으면 None이다."""
    lines = text.splitlines()
    found = []
    for index, line in enumerate(lines):
        match = re.match(r"\s*def (test_\w+)\(", line)
        if not match:
            continue
        above = lines[index - 1].strip() if index else ""
        ids = COMMENT_RE.search(above) if above.startswith("#") else None
        found.append(
            TestComment(label, index + 1, match.group(1), ids.group(1) if ids else None, ids.group(2) if ids else None)
        )
    return found


def parse_test_files(problem, root=ROOT):
    """문제 N의 테스트 파일(앱마다 tests/test_N_features.py, test_N_problem.py)을 읽는다."""
    found = []
    for kind in ("features", "problem"):
        for path in sorted(root.glob(f"*/tests/test_{problem}_{kind}.py")):
            found += parse_test_text(path.read_text(encoding="utf-8"), path.relative_to(root).as_posix())
    return found


def _duplicates(values):
    seen, repeated = set(), []
    for value in values:
        if value in seen and value not in repeated:
            repeated.append(value)
        seen.add(value)
    return repeated


def check_map(rows):
    """매핑의 ID 형식, 기능과 테스트 번호의 일치, 중복을 본다. 문제 목록(문자열)을 돌려준다."""
    problems = []
    for row in rows:
        where = f"FEATURE_MAP.md {row.line}행"
        if row.cell_count != 5:
            problems.append(f"{where}: 칸이 {row.cell_count}개다(5개여야 한다)")
        feature = FEATURE_RE.fullmatch(row.feature_id)
        if not feature:
            problems.append(f"{where}: 기능 ID 형식이 틀렸다 ({row.feature_id})")
        for test_id, name in row.tests:
            test = TEST_RE.fullmatch(test_id)
            if not test:
                problems.append(f"{where}: 테스트 ID 형식이 틀렸다 ({test_id})")
            elif feature and test.group(1, 2) != feature.group(1, 2):
                problems.append(f"{where}: 테스트 ID {test_id}의 영역 또는 번호가 기능 ID {row.feature_id}와 다르다")
            if not name:
                problems.append(f"{where}: {test_id}에 「→ 테스트 이름」이 없다")
    for feature_id in _duplicates(row.feature_id for row in rows):
        problems.append(f"FEATURE_MAP.md: 기능 ID가 겹친다 ({feature_id})")
    for test_id in _duplicates(test_id for row in rows for test_id, _ in row.tests):
        problems.append(f"FEATURE_MAP.md: 테스트 ID가 겹친다 ({test_id})")
    return problems


def check_comments(comments):
    """테스트 주석 끝의 ID가 있는지, 형식이 맞는지, 겹치지 않는지 본다."""
    problems = []
    for comment in comments:
        where = f"{comment.file}:{comment.line} {comment.name}"
        if not comment.test_id:
            problems.append(f"{where}: 바로 위 주석 끝에 「기능 ID, 테스트 ID」가 없다")
            continue
        feature = FEATURE_RE.fullmatch(comment.feature_id)
        test = TEST_RE.fullmatch(comment.test_id)
        if not feature:
            problems.append(f"{where}: 기능 ID 형식이 틀렸다 ({comment.feature_id})")
        if not test:
            problems.append(f"{where}: 테스트 ID 형식이 틀렸다 ({comment.test_id})")
        if feature and test and test.group(1, 2) != feature.group(1, 2):
            problems.append(f"{where}: 테스트 ID의 영역 또는 번호가 기능 ID와 다르다")
    for test_id in _duplicates(c.test_id for c in comments if c.test_id):
        problems.append(f"테스트 주석: 테스트 ID가 겹친다 ({test_id})")
    return problems


def check_against_map(problem, rows, comments):
    """문제 N의 매핑 행과 테스트 주석이 서로 맞는지 본다. 테스트 칸이 빈 행은 건너뛴다."""
    listed = {}
    for row in rows:
        if row.problem == problem:
            for test_id, name in row.tests:
                listed[test_id] = (name, row.feature_id)
    by_id = {comment.test_id: comment for comment in comments if comment.test_id}
    problems = []
    for test_id, (name, feature_id) in listed.items():
        comment = by_id.get(test_id)
        if comment is None:
            problems.append(f"매핑의 {test_id}({name})를 테스트 주석에서 찾지 못했다")
        elif comment.name != name:
            problems.append(f"{comment.file}:{comment.line}: {test_id}의 이름이 매핑({name})과 다르다 ({comment.name})")
        elif comment.feature_id != feature_id:
            problems.append(f"{comment.file}:{comment.line}: {test_id}의 기능 ID가 매핑({feature_id})과 다르다 ({comment.feature_id})")
    for test_id, comment in by_id.items():
        if test_id not in listed:
            problems.append(f"{comment.file}:{comment.line}: {comment.name}의 {test_id}가 매핑 문제 {problem} 절에 없다")
    return problems


def check_problem(problem):
    """문제 N의 ID 검사 전체. 어긋난 곳의 설명 목록을 돌려주고, 비어 있으면 통과다."""
    rows = parse_map(MAP_PATH.read_text(encoding="utf-8"))
    comments = parse_test_files(problem)
    return check_map(rows) + check_comments(comments) + check_against_map(problem, rows, comments)
