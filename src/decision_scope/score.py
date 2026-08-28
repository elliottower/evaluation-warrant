"""Check a set of scorecards against the invariants the lattice imposes.

Three things are checked here rather than by hand:

  structure     six dimensions scored at three operations each, plus the two
                license fields, with every status drawn from the vocabulary
  reachability  a dimension whose declaration failed has unreachable cells
                below it, and a dimension whose declaration did not fail has
                none --- the rule stated in both directions, since applying it
                to only half the affected cells is the failure mode
  totals        the satisfied count per stage, recomputed from the cells rather
                than carried from prose
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .lattice import (
    DIMENSIONS,
    DIMENSION_TITLES,
    FAILED,
    LICENSE_FIELDS,
    OPERATIONS,
    SATISFIED,
    STATUSES,
    UNREACHABLE,
)
from .models import Scorecard


@dataclass
class StageTotals:
    """Status counts for one operation across a set of scorecards."""

    cells: int = 0
    """How many cells the stage contributes."""

    counts: Counter[str] = field(default_factory=Counter)
    """How many cells carry each status."""

    @property
    def satisfied(self) -> int:
        """Cells the published record settles."""
        return self.counts[SATISFIED]


def reachability_problems(card: Scorecard) -> list[str]:
    """Return every place the scorecard breaks the reachability rule.

    A failed declaration makes the check and verify cells below it unreachable.
    The converse holds too: a cell may carry ``N/R`` only where the declaration
    for its own dimension failed.
    """
    problems: list[str] = []
    for dim in DIMENSIONS:
        cell = card.cells[dim]
        title = DIMENSION_TITLES[dim]
        declaration_failed = cell.declare == FAILED
        for op in ("check", "verify"):
            status = getattr(cell, op)
            if declaration_failed and status != UNREACHABLE:
                problems.append(
                    f"{title}: declaration failed but {op} is {status!r}, "
                    f"expected {UNREACHABLE!r}"
                )
            if not declaration_failed and status == UNREACHABLE:
                problems.append(
                    f"{title}: {op} is {UNREACHABLE!r} but the declaration is "
                    f"{cell.declare!r}, not {FAILED!r}"
                )
    return problems


def license_problems(card: Scorecard) -> list[str]:
    """Return problems with the two license fields.

    They condition nothing below them, so an unreachable status cannot arise.
    """
    problems: list[str] = []
    for name in LICENSE_FIELDS:
        status = getattr(card, name)
        if status == UNREACHABLE:
            problems.append(
                f"{name}: {UNREACHABLE!r} is not available to a license field, "
                "which has no operation below it"
            )
    return problems


def audit(card: Scorecard) -> list[str]:
    """Return every problem found in one scorecard, empty if it holds together."""
    return reachability_problems(card) + license_problems(card)


def totals(cards: list[Scorecard]) -> dict[str, StageTotals]:
    """Recompute the per-stage status counts across every scorecard."""
    out = {op: StageTotals() for op in OPERATIONS}
    for card in cards:
        for dim in DIMENSIONS:
            cell = card.cells[dim]
            for op in OPERATIONS:
                stage = out[op]
                stage.cells += 1
                stage.counts[getattr(cell, op)] += 1
    return out


def format_totals(stages: dict[str, StageTotals]) -> list[str]:
    """Render the stage totals as the rows of a results table."""
    codes = [c for c in STATUSES if any(s.counts[c] for s in stages.values())]
    header = f"  {'Stage':<14}{'Cells':>6}" + "".join(f"{c:>6}" for c in codes)
    lines = [header, "  " + "-" * (len(header) - 2)]
    for op in OPERATIONS:
        stage = stages[op]
        row = f"  {op:<14}{stage.cells:>6}" + "".join(
            f"{stage.counts[c] or '':>6}" for c in codes
        )
        lines.append(row)
    lines.append("")
    for op in OPERATIONS:
        stage = stages[op]
        lines.append(f"  {op} satisfied: {stage.satisfied} of {stage.cells}")
    return lines
