"""The MCP tools without a server, against their contract in docs/mcp-tools.md."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

import pytest

from benchmarks.goldens import FIXTURES_DIR
from codeblueprint.render import to_text
from codeblueprint.scan import scan
from codeblueprint.tools import (
    MAX_TOKENS,
    ToolError,
    estimate_tokens,
    find_symbol,
    get_outline,
    get_overview,
)

CONTRACT = Path(__file__).resolve().parent.parent / "docs" / "mcp-tools.md"
PART = re.compile(r"^(.+) · (\d+) files? · ~(\d+) tokens$", re.MULTILINE)


@pytest.fixture
def acme(tmp_path: Path) -> Path:
    return shutil.copytree(FIXTURES_DIR / "projects" / "monorepo", tmp_path / "acme")


def write(root: Path, files: dict[str, str]) -> Path:
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    return root


def functions(count: int, prefix: str = "work") -> str:
    """Python source whose outline takes about 10 tokens per function."""
    return "".join(f"def {prefix}_{i:04}(value): ...\n" for i in range(count))


def parts(index: str) -> dict[str, tuple[int, int]]:
    """Target -> files and tokens."""
    return {target: (int(files), int(tokens)) for target, files, tokens in PART.findall(index)}


def test_the_examples_in_the_contract_are_real_answers(acme: Path) -> None:
    examples = re.findall(r"```text\n(.*?)```", CONTRACT.read_text(encoding="utf-8"), re.DOTALL)
    assert examples == [get_overview(acme), find_symbol(acme, "progress")]


@pytest.fixture
def large(tmp_path: Path) -> Path:
    """Two packages, one inside a folder of the other, with folders above the limit."""
    return write(
        tmp_path / "large",
        {
            "pyproject.toml": "",
            "main.py": functions(3),
            "core/a/one.py": functions(300),
            "core/a/two.py": functions(300),
            "core/b/one.py": functions(200),
            "core/base.py": functions(200),
            "core/big.py": functions(900),
            "tools/run.py": functions(5),
            "tools/web/package.json": "{}",
            "tools/web/app/[id]/page.js": "function Page() {}\n",
        },
    )


def test_an_index_line_says_what_the_answer_costs(large: Path) -> None:
    index = parts(get_overview(large))
    pending = dict(index)
    while pending:
        target, (_, tokens) = pending.popitem()
        answer = get_outline(large, target)
        if tokens <= MAX_TOKENS:
            assert estimate_tokens(answer) == tokens, target
        else:
            assert estimate_tokens(answer) <= MAX_TOKENS
            assert parts(answer) or "more symbols" in answer
            pending.update(parts(answer))


def test_every_file_is_in_one_part_and_no_part_mixes_packages(large: Path) -> None:
    index = parts(get_overview(large))
    assert set(index) == {
        "./*", "core/*", "core/a", "core/b", "tools/*", "tools/web",
    }  # fmt: skip
    assert sum(files for files, _ in index.values()) == len(scan(large).files)


def test_a_small_repository_is_one_part_and_its_outline_is_the_one_of_scan(tmp_path: Path) -> None:
    write(tmp_path, {"a.py": functions(2), "b/c.py": functions(2)})
    assert list(parts(get_overview(tmp_path))) == ["."]
    assert get_outline(tmp_path, ".") == to_text(scan(tmp_path))


def test_an_index_that_does_not_fit_says_how_many_parts_are_missing(tmp_path: Path) -> None:
    write(tmp_path, {f"services/service_{i:03}/package.json": "{}" for i in range(300)})
    write(tmp_path, {f"services/service_{i:03}/main.py": functions(1) for i in range(300)})
    index = get_overview(tmp_path)
    assert estimate_tokens(index) <= MAX_TOKENS
    left = re.search(r"^\.\.\. (\d+) more parts\. Call get_outline with a folder", index, re.M)
    assert left
    assert len(parts(index)) + int(left[1]) == 300


def test_folders_stay_whole_when_splitting_them_would_not_fit(tmp_path: Path) -> None:
    names = [f"area_{i:02}/{sub}/main.py" for i in range(20) for sub in ("a", "b", "c", "d")]
    write(tmp_path, {name: functions(20) for name in names})
    index = get_outline(tmp_path, ".", max_tokens=500)
    assert estimate_tokens(index) <= 500
    assert "more parts" not in index
    assert sum(files for files, _ in parts(index).values()) == len(names)


def test_a_large_folder_without_subfolders_lists_its_files(tmp_path: Path) -> None:
    write(tmp_path, {f"flat/module_{i:03}.py": functions(5) for i in range(400)})
    assert list(parts(get_overview(tmp_path))) == ["flat"]
    answer = get_outline(tmp_path, "flat")
    assert estimate_tokens(answer) <= MAX_TOKENS
    assert re.match(
        r"# .+/flat · 400 files · python 400 · too large \(~\d+ tokens\): ask for a part\n", answer
    )
    left = re.search(r"^\.\.\. (\d+) more files\. Use find_symbol", answer, re.M)
    assert left
    assert len(parts(answer)) + int(left[1]) == 400


def test_a_large_file_shows_its_first_symbols_and_where_to_go_on(large: Path) -> None:
    answer = get_outline(large, "core/big.py", max_tokens=500)
    assert estimate_tokens(answer) <= 500
    shown = answer.count("  fn work_")
    assert shown > 0
    assert answer.endswith(
        f"... {900 - shown} more symbols from line {shown + 1}. Read the file from there.\n"
    )


def test_max_tokens_is_also_the_size_of_the_parts(large: Path) -> None:
    assert "too large" in get_outline(large, "core/a")
    assert "too large" not in get_outline(large, "core/a", max_tokens=20_000)


def test_the_forms_of_a_target(acme: Path) -> None:
    folder = get_outline(acme, "apps/api")
    for same in ("apps/api/", "./apps/api", str(acme / "apps" / "api")):
        assert get_outline(acme, same) == folder
    assert get_outline(acme, str(acme)) == get_outline(acme, ".") == get_outline(acme, "")
    assert folder.startswith("# acme/apps/api · 1 file · typescript 1\n\n## apps/api (typescript")
    assert "fn buildServer()" in get_outline(acme, "apps/api/src/server.ts")


def test_loose_files_and_literal_brackets(large: Path) -> None:
    assert get_outline(large, "*") == get_outline(large, "./*")
    assert "main.py" in get_outline(large, "./*")
    assert "tools/run.py" not in get_outline(large, "./*")
    assert "tools/web" not in get_outline(large, "tools/*")
    assert "fn Page()" in get_outline(large, "tools/web/app/[id]")


def test_packages_without_an_outline_are_shown_in_their_folder(acme: Path) -> None:
    assert "## apps/mobile (Flutter) · not outlined: dart 1" in get_outline(acme, "apps")
    assert "apps/mobile" not in get_outline(acme, "apps/api")


@pytest.mark.parametrize(
    "target",
    ["nope", "apps/ap", "apps/*", "apps/mobile", "..", "/", "/etc", "apps/../apps/api", "*.ts"],
)
def test_a_target_without_files_is_an_error_that_says_what_to_do(acme: Path, target: str) -> None:
    with pytest.raises(ToolError, match=r"^No outlined files at .* Call get_overview"):
        get_outline(acme, target)


def test_nothing_outside_the_root_can_be_reached(acme: Path) -> None:
    secret = write(acme.parent, {"outside/secret.py": "def secret(): ...\n"}) / "outside"
    try:
        (acme / "link").symlink_to(secret, target_is_directory=True)
        (acme / "link.py").symlink_to(secret / "secret.py")
    except OSError:
        pytest.skip("symbolic links are not allowed here")
    for target in ("../outside", str(secret), "link", "link/secret.py", "link.py"):
        with pytest.raises(ToolError, match="No outlined files"):
            get_outline(acme, target)
    assert find_symbol(acme, "secret").startswith('# 0 symbols match "secret"')


@pytest.fixture
def users(tmp_path: Path) -> Path:
    source = """\
class UsersService:
    def get_user(self): ...

class Users:
    def GetUser(self): ...

def forget_user(): ...
def getUserById(id): ...
def getUser(): ...
def user_get(): ...
"""
    return write(tmp_path / "users", {"users.py": source})


def found(answer: str) -> list[str]:
    return [line.split(" ", 1)[1] for line in answer.splitlines()[1:]]


def test_the_best_matches_go_first(users: Path) -> None:
    assert found(find_symbol(users, "getUser")) == [
        "fn getUser()",  # as written
        "UsersService.get_user(self)",  # other case or "_"
        "Users.GetUser(self)",
        "fn getUserById(id)",  # starts with it
        "fn forget_user()",  # the rest
    ]


def test_words_and_containers(users: Path) -> None:
    assert "fn user_get()" in found(find_symbol(users, "get user"))
    assert found(find_symbol(users, "usersservice.getuser")) == ["UsersService.get_user(self)"]
    assert found(find_symbol(users, "Users.getuser"))[0] == "Users.GetUser(self)"
    assert found(find_symbol(users, "user", kind="class")) == ["class UsersService", "class Users"]


def test_the_header_says_what_is_not_shown(users: Path, acme: Path) -> None:
    assert find_symbol(users, "getUser", limit=2).startswith(
        '# 5 symbols match "getUser", showing 2\n'
    )
    assert find_symbol(users, "getUserById").startswith('# 1 symbol matches "getUserById"\n')
    assert find_symbol(users, "nope") == '# 0 symbols match "nope"\n'
    assert find_symbol(acme, "progress", limit=1).startswith(
        '# 2 symbols match "progress", showing 1 · not searched: dart 1\n'
    )
    assert find_symbol(acme, "nope") == '# 0 symbols match "nope" · not searched: dart 1\n'


def test_a_search_also_has_a_token_limit(tmp_path: Path) -> None:
    write(
        tmp_path, {"a.py": f"def work({', '.join(f'argument_{i}' for i in range(300))}): ...\n" * 9}
    )
    answer = find_symbol(tmp_path, "work", limit=100)
    assert estimate_tokens(answer) <= MAX_TOKENS
    assert re.match(r'# 9 symbols match "work", showing [1-8]\n', answer)


def test_a_search_always_shows_one_symbol(tmp_path: Path) -> None:
    arguments = ", ".join(f"argument_{i}" for i in range(1500))
    write(tmp_path, {"a.py": f"def work({arguments}): ...\n" * 2})
    assert find_symbol(tmp_path, "work").startswith('# 2 symbols match "work", showing 1\na.py:1 ')


@pytest.mark.parametrize("query", ["", "  ", ".", "__"])
def test_an_empty_query_is_an_error(users: Path, query: str) -> None:
    with pytest.raises(ToolError, match="The query is empty"):
        find_symbol(users, query)


def test_changes_are_seen_at_once(users: Path) -> None:
    write(users, {"new.py": "def fresh(): ...\n"})
    assert found(find_symbol(users, "fresh")) == ["fn fresh()"]


@pytest.mark.skipif(os.name == "nt", reason="file names are always text on Windows")
def test_file_names_that_are_not_text_can_be_sent_and_asked_for(tmp_path: Path) -> None:
    try:
        Path(os.fsdecode(os.fsencode(tmp_path) + b"/caf\xe9.py")).write_text("def coffee(): ...\n")
    except OSError:
        pytest.skip("this file system only accepts text")
    [line] = find_symbol(tmp_path, "coffee").splitlines()[1:]
    path = line.split(":")[0]
    line.encode()
    assert "fn coffee()" in get_outline(tmp_path, path)
