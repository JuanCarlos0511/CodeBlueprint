from __future__ import annotations

from benchmarks.goldens import ExpectedSymbol
from benchmarks.metrics import LINE_WINDOW, score_file
from benchmarks.v1 import Reported


def fn(name: str, line: int, kind: str = "function") -> ExpectedSymbol:
    return ExpectedSymbol(
        kind, name, None, line, f"class {name}" if kind == "class" else f"{name}()"
    )


def test_exact_match() -> None:
    score = score_file([fn("a", 3)], [Reported("a", 3)])
    assert (score.precision, score.recall, score.line_accuracy) == (1.0, 1.0, 1.0)


def test_report_a_few_lines_early_matches_but_is_not_exact() -> None:
    score = score_file([fn("a", 10)], [Reported("a", 10 - LINE_WINDOW)])
    assert score.matched == 1
    assert score.exact_line == 0


def test_report_too_early_or_after_the_symbol_is_a_false_positive() -> None:
    score = score_file([fn("a", 10)], [Reported("a", 10 - LINE_WINDOW - 1), Reported("a", 11)])
    assert score.matched == 0
    assert score.false_positives == [f"a:{10 - LINE_WINDOW - 1}", "a:11"]
    assert score.missed == ["a:10"]


def test_same_name_symbols_match_one_to_one_by_proximity() -> None:
    expected = [fn("parse", 4), fn("parse", 5), fn("parse", 6)]
    score = score_file(expected, [Reported("parse", 6), Reported("parse", 4)])
    assert score.matched == 2
    assert score.exact_line == 2
    assert score.missed == ["parse:5"]


def test_recall_counts_callables_separately_from_all_symbols() -> None:
    expected = [fn("User", 1, kind="class"), fn("save", 2, kind="method")]
    score = score_file(expected, [Reported("save", 2), Reported("if", 3)])
    assert score.recall_callables == 1.0
    assert score.recall == 0.5
    assert score.precision == 0.5


def test_empty_inputs_have_no_ratios() -> None:
    score = score_file([], [])
    assert score.precision is None and score.recall is None and score.line_accuracy is None
