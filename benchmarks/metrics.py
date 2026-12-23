"""Benchmark B1: match reported symbols against the ground truth.

A reported ``(name, line)`` matches an expected symbol with the same name whose
line is at most ``LINE_WINDOW`` lines *after* the reported one (v1 reports the
start of its regex match, which can sit on a decorator or a preceding blank
line). Each expected symbol matches at most once; the closest one wins.
Exact-line accuracy is reported separately, so the window only decides
"found or not", never "correct line".
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from benchmarks.goldens import ExpectedSymbol
from benchmarks.v1 import Reported
from codeblueprint.models import CALLABLE_KINDS

LINE_WINDOW = 5


@dataclass
class Score:
    expected: int = 0
    expected_callables: int = 0
    reported: int = 0
    matched: int = 0
    matched_callables: int = 0
    exact_line: int = 0
    false_positives: list[str] = field(default_factory=list)  # "name:line"
    missed: list[str] = field(default_factory=list)  # "name:line"

    def __iadd__(self, other: Score) -> Score:
        self.expected += other.expected
        self.expected_callables += other.expected_callables
        self.reported += other.reported
        self.matched += other.matched
        self.matched_callables += other.matched_callables
        self.exact_line += other.exact_line
        self.false_positives += other.false_positives
        self.missed += other.missed
        return self

    @property
    def precision(self) -> float | None:
        return _ratio(self.matched, self.reported)

    @property
    def recall(self) -> float | None:
        return _ratio(self.matched, self.expected)

    @property
    def recall_callables(self) -> float | None:
        return _ratio(self.matched_callables, self.expected_callables)

    @property
    def line_accuracy(self) -> float | None:
        return _ratio(self.exact_line, self.matched)

    def as_dict(self) -> dict:
        return {
            "expected": self.expected,
            "expected_callables": self.expected_callables,
            "reported": self.reported,
            "matched": self.matched,
            "matched_callables": self.matched_callables,
            "exact_line": self.exact_line,
            "precision": self.precision,
            "recall": self.recall,
            "recall_callables": self.recall_callables,
            "line_accuracy": self.line_accuracy,
            "false_positives": self.false_positives,
            "missed": self.missed,
        }


def score_file(expected: Sequence[ExpectedSymbol], reported: Iterable[Reported]) -> Score:
    reported = sorted(reported, key=lambda r: r.line)
    unmatched = list(expected)
    score = Score(
        expected=len(expected),
        expected_callables=sum(s.kind in CALLABLE_KINDS for s in expected),
        reported=len(reported),
    )
    for item in reported:
        candidates = [
            s for s in unmatched if s.name == item.name and 0 <= s.line - item.line <= LINE_WINDOW
        ]
        if not candidates:
            score.false_positives.append(f"{item.name}:{item.line}")
            continue
        best = min(candidates, key=lambda s: s.line - item.line)
        unmatched.remove(best)
        score.matched += 1
        score.matched_callables += best.kind in CALLABLE_KINDS
        score.exact_line += best.line == item.line
    score.missed = [f"{s.name}:{s.line}" for s in unmatched]
    return score


def _ratio(num: int, den: int) -> float | None:
    return num / den if den else None
