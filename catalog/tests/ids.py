"""ID 검사의 공통 로직 — 기능 · 테스트 ID의 형식 · 중복과, 매핑(notes/FEATURE_MAP.md)과 테스트 주석의 어긋남을 잡는다.

ID 규칙은 CLAUDE.md 「이름 규칙」의 「ID 규칙」이다. 이 파일은 `test*.py`가 아니라서 혼자 실행되지 않고,
`catalog/tests/test_2_ids.py` · `reservations/tests/test_3_ids.py`가 `IdCheckMixin`을 이어받아 쓴다.
테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다.
"""

import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
MAP_PATH = BASE_DIR / "notes" / "FEATURE_MAP.md"

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")

FEATURE_ID = re.compile(r"F-(?:%s)-\d{3}" % "|".join(DOMAINS))
TEST_ID = re.compile(r"T-(?:%s)-\d{3}-(?:%s)-\d{3}" % ("|".join(DOMAINS), "|".join(TYPES)))
# ID처럼 보이는 토큰 전부(형식이 틀린 것까지 잡으려고 넓게 읽는다)
FEATURE_TOKEN = re.compile(r"\bF-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
TEST_TOKEN = re.compile(r"\bT-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
TEST_CELL_ITEM = re.compile(r"(T-[A-Za-z0-9-]+)\s*→\s*([A-Za-z_][A-Za-z0-9_]*)")

# 테스트 주석: `# 기능: <기능 이름> (<번호>) · F-… · T-…`
COMMENT_LINE = re.compile(r"^\s*#\s*기능:")
COMMENT_IDS = re.compile(r"·\s*(F-\S+)\s*·\s*(T-\S+)\s*$")
DEF_LINE = re.compile(r"^\s*def\s+(test_\w+)\s*\(")


def read_map():
    """매핑의 「기능 매핑」 표를 읽어 행 목록으로 돌려준다. 행 = 기능 ID · 기능 · 코드 · 테스트 칸 · 검증 기준 번호 · 줄 번호."""
    rows = []
    in_table = False
    for number, line in enumerate(MAP_PATH.read_text(encoding="utf-8").splitlines(), start=1):
        if line.startswith("## "):
            in_table = line.strip() == "## 기능 매핑"
            continue
        if not in_table or not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 5 or cells[0] == "기능 ID" or set(cells[0]) <= set("-: "):
            continue
        rows.append(
            {"feature": cells[0], "name": cells[1], "code": cells[2], "tests": cells[3], "criteria": cells[4], "line": number}
        )
    return rows


def mapped_tests(row):
    """행의 테스트 칸에서 (테스트 ID, 테스트 이름) 목록을 읽는다. 칸이 비었거나 「—」이면 빈 목록."""
    return TEST_CELL_ITEM.findall(row["tests"])


def read_comments(paths):
    """테스트 파일들에서 「# 기능:」 주석과 바로 아래 테스트 함수를 읽는다.

    돌려주는 것: (ID가 있는 주석 목록, ID가 빠진 주석 목록). 항목은 (파일 이름, 줄, 기능 ID, 테스트 ID, 함수 이름).
    """
    found, missing = [], []
    for path in paths:
        lines = path.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            if not COMMENT_LINE.match(line):
                continue
            func = None
            for follow in lines[index + 1 : index + 4]:
                match = DEF_LINE.match(follow)
                if match:
                    func = match.group(1)
                    break
            ids = COMMENT_IDS.search(line)
            if ids:
                found.append((path.name, index + 1, ids.group(1), ids.group(2), func))
            else:
                missing.append((path.name, index + 1, func))
    return found, missing


class IdCheckMixin:
    """이어받는 쪽이 problem(번호) · domains(그 문제의 업무 영역) · test_dir(테스트 폴더)을 정한다."""

    problem = None
    domains = ()
    test_dir = None

    def problem_files(self):
        return sorted(
            path for path in Path(self.test_dir).glob(f"test_{self.problem}_*.py") if path.stem in (f"test_{self.problem}_features", f"test_{self.problem}_problem")
        )

    # ---- 매핑 전체(문제 번호와 무관): 형식 · 중복 ----

    def test_map_exists_and_has_rows(self):
        self.assertTrue(MAP_PATH.exists(), "notes/FEATURE_MAP.md가 없다")
        self.assertTrue(read_map(), "notes/FEATURE_MAP.md 「기능 매핑」 표에 행이 없다")

    def test_feature_ids_have_valid_format_and_are_unique(self):
        seen = {}
        for row in read_map():
            feature = row["feature"]
            self.assertRegex(feature, r"^%s$" % FEATURE_ID.pattern, f"기능 ID 형식이 틀리다({MAP_PATH.name}:{row['line']}줄): {feature}")
            self.assertNotIn(feature, seen, f"기능 ID가 겹친다: {feature}({seen.get(feature)}줄 · {row['line']}줄)")
            seen[feature] = row["line"]

    def test_test_ids_have_valid_format_and_are_unique(self):
        seen = {}
        for row in read_map():
            cell = row["tests"]
            if not cell.strip(" —-"):
                continue  # 테스트 칸이 빈 행은 건너뛴다
            tokens = TEST_TOKEN.findall(cell)
            items = mapped_tests(row)
            self.assertEqual(len(tokens), len(items), f"테스트 칸은 `T-… → 이름` 꼴이어야 한다({row['line']}줄 {row['feature']}): {cell}")
            for test_id, name in items:
                self.assertRegex(test_id, r"^%s$" % TEST_ID.pattern, f"테스트 ID 형식이 틀리다({row['line']}줄): {test_id}")
                self.assertTrue(
                    test_id.startswith("T-" + row["feature"][2:] + "-"),
                    f"테스트 ID의 영역 · 앞 번호가 기능 ID와 다르다({row['line']}줄): {row['feature']} ↔ {test_id}",
                )
                self.assertNotIn(test_id, seen, f"테스트 ID가 겹친다: {test_id}({seen.get(test_id)}줄 · {row['line']}줄)")
                seen[test_id] = row["line"]

    def test_mapped_test_names_are_unique_per_row_set(self):
        names = {}
        for row in read_map():
            for test_id, name in mapped_tests(row):
                self.assertNotIn(name, names, f"같은 테스트 이름이 두 ID에 걸려 있다: {name}({names.get(name)} · {test_id})")
                names[name] = test_id

    # ---- 이 문제의 테스트 주석 ↔ 매핑 ----

    def test_comment_ids_match_the_map(self):
        rows = {row["feature"]: row for row in read_map()}
        found, missing = read_comments(self.problem_files())
        for file_name, line, func in missing:
            self.fail(f"「# 기능:」 주석에 ` · F-… · T-…` ID가 없다: {file_name}:{line}줄({func})")
        tests = {test_id: (row["feature"], name) for row in rows.values() for test_id, name in mapped_tests(row)}
        for file_name, line, feature, test_id, func in found:
            self.assertRegex(feature, r"^%s$" % FEATURE_ID.pattern, f"주석의 기능 ID 형식이 틀리다: {file_name}:{line}줄 {feature}")
            self.assertRegex(test_id, r"^%s$" % TEST_ID.pattern, f"주석의 테스트 ID 형식이 틀리다: {file_name}:{line}줄 {test_id}")
            self.assertIn(feature, rows, f"주석의 기능 ID가 매핑에 없다: {file_name}:{line}줄 {feature}")
            self.assertIn(test_id, tests, f"주석의 테스트 ID가 매핑에 없다: {file_name}:{line}줄 {test_id}")
            self.assertEqual(tests[test_id][0], feature, f"주석의 기능 ID와 매핑이 다르다: {file_name}:{line}줄 {test_id}는 매핑에서 {tests[test_id][0]}")
            self.assertEqual(tests[test_id][1], func, f"주석 아래 테스트 이름이 매핑과 다르다: {file_name}:{line}줄 {test_id} 매핑 {tests[test_id][1]} ↔ 코드 {func}")

    def test_mapped_tests_of_this_problem_exist_with_the_comment(self):
        found, _ = read_comments(self.problem_files())
        commented = {test_id: (feature, func) for _, _, feature, test_id, func in found}
        defined = set()
        for path in self.problem_files():
            defined.update(re.findall(r"^\s*def\s+(test_\w+)\s*\(", path.read_text(encoding="utf-8"), re.M))
        for row in read_map():
            if row["feature"].split("-")[1] not in self.domains:
                continue
            for test_id, name in mapped_tests(row):
                self.assertIn(name, defined, f"매핑의 테스트가 코드에 없다: {test_id} → {name}")
                self.assertIn(test_id, commented, f"매핑의 테스트에 주석 ID가 없다: {test_id} → {name}")
