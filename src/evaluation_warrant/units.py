"""The paper's audit format: every scored unit in one file, under the paper's codes.

A :class:`~evaluation_warrant.models.Scorecard` codes one claim per file in the
lattice's status vocabulary. The paper's audit, ``scorecards/v9/units.yaml``,
codes all of its claims in one file and separates three things a comparison cell
can say: whether a comparison is documented, the form it is documented in, and
what it found. This module reads that file, checks the one rule that relates its
cells, and recomputes the counts the paper reports. ``tools/render_v9.py``
applies the same codes and the same rule when it writes the paper's tables.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Final

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from .errors import UnitsFileError
from .lattice import DIMENSION_IDS, DIMENSION_TITLES, DIMENSIONS

DECLARE_CODES: Final[dict[str, str]] = {
    "S": "stated",
    "P": "partial",
    "N": "not stated",
    "NA": "not applicable",
}
"""Every code a declaration cell may carry. A partial declaration names the condition
without the rule that decides membership."""

COMPARE_CODES: Final[dict[str, str]] = {
    "r+": "documented in a report or prose; held",
    "r-": "documented in a report or prose; failed",
    "r~": "documented in a report or prose; mixed",
    "r?": "documented in a report or prose; unresolved",
    "x+": "documented as an executable record; held",
    "x-": "documented as an executable record; failed",
    "x~": "documented as an executable record; mixed",
    "x?": "documented as an executable record; unresolved",
    "A": "not documented, and every input it needs is public at the record's date",
    "U": "not documented, and at least one input is not public at the documentation tier",
    "B": "blocked: the declaration is N, so there is nothing to compare",
    "NA": "the dimension does not apply to this claim",
}
"""Every code a consistency or transport cell may carry."""

BLOCKED: Final[str] = "B"
"""The comparison code that belongs exactly where the declaration is not stated."""

NOT_STATED: Final[str] = "N"
"""The declaration code that blocks both comparisons below it."""

COMPARISONS: Final[tuple[str, ...]] = ("check", "verify")
"""The two comparison operations, consistency and transport, as the file keys them."""


class UnitCell(BaseModel):
    """One dimension of one unit: a declaration, two comparisons, and the note behind them."""

    model_config = ConfigDict(extra="forbid")

    declare: str
    """Whether the record states the condition."""

    check: str
    """Consistency: whether the record compares the condition with the artifacts that produced the evidence."""

    verify: str
    """Transport: whether the record compares the condition with the setting where the result is used."""

    note: str
    """What the record says, quoted or summarized; LaTeX, printed in the paper's appendix."""

    @field_validator("declare")
    @classmethod
    def _known_declaration(cls, v: str) -> str:
        if v not in DECLARE_CODES:
            raise ValueError(f"unknown declaration code {v!r}; expected one of {sorted(DECLARE_CODES)}")
        return v

    @field_validator("check", "verify")
    @classmethod
    def _known_comparison(cls, v: str) -> str:
        if v not in COMPARE_CODES:
            raise ValueError(f"unknown comparison code {v!r}; expected one of {sorted(COMPARE_CODES)}")
        return v


class Unit(BaseModel):
    """One published claim, with what identifies it and a cell per dimension."""

    model_config = ConfigDict(extra="forbid")

    id: str
    short: str
    claim: str
    claimant: str
    date: str
    decision: str
    source: str
    destination: str
    cells: dict[str, UnitCell]

    @field_validator("id", "short", "claim", "claimant", "date", "decision", "source", "destination")
    @classmethod
    def _not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be empty")
        return v

    @field_validator("cells")
    @classmethod
    def _every_dimension_once(cls, v: dict[str, UnitCell]) -> dict[str, UnitCell]:
        missing = [d for d in DIMENSIONS if d not in v]
        unknown = [d for d in v if d not in DIMENSIONS]
        if missing:
            raise ValueError(f"missing dimensions: {missing}")
        if unknown:
            raise ValueError(f"unknown dimensions: {unknown}")
        return v


class UnitsFile(BaseModel):
    """The whole audit: every unit, each with a distinct id."""

    model_config = ConfigDict(extra="forbid")

    units: list[Unit]

    @field_validator("units")
    @classmethod
    def _distinct_ids(cls, v: list[Unit]) -> list[Unit]:
        ids = [u.id for u in v]
        repeated = sorted({i for i in ids if ids.count(i) > 1})
        if repeated:
            raise ValueError(f"repeated unit ids: {repeated}")
        if not v:
            raise ValueError("no units")
        return v


def is_units_file(path: Path) -> bool:
    """Whether a path holds the paper's format rather than a single scorecard.

    A file that cannot be read or parsed is not claimed here, so the scorecard
    loader reports it in its own terms.
    """
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return False
    return isinstance(data, dict) and "units" in data


def load_units(path: Path) -> list[Unit]:
    """Read the paper's audit file, or raise :class:`UnitsFileError` naming the field."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise UnitsFileError(f"{path}: cannot read: {exc}") from exc
    except yaml.YAMLError as exc:
        raise UnitsFileError(f"{path}: not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise UnitsFileError(f"{path}: expected a mapping, found {type(data).__name__}")
    try:
        return UnitsFile.model_validate(data).units
    except ValidationError as exc:
        raise UnitsFileError(f"{path}: {exc}") from exc


def blocked_problems(unit: Unit) -> list[str]:
    """Return every place the unit breaks the blocking rule.

    ``B`` belongs exactly where the declaration is ``N``: a condition that is not
    stated leaves nothing to compare, and ``B`` anywhere else hides a comparison
    that could have been coded. Both directions are checked, at both comparisons.
    """
    problems: list[str] = []
    for dim in DIMENSIONS:
        cell = unit.cells[dim]
        label = f"{unit.id}/{DIMENSION_IDS[dim]} {DIMENSION_TITLES[dim]}"
        for op in COMPARISONS:
            code = getattr(cell, op)
            if cell.declare == NOT_STATED and code != BLOCKED:
                problems.append(f"{label}: declaration is {NOT_STATED!r} but {op} is {code!r}, expected {BLOCKED!r}")
            if cell.declare != NOT_STATED and code == BLOCKED:
                problems.append(f"{label}: {op} is {BLOCKED!r} but the declaration is {cell.declare!r}, not {NOT_STATED!r}")
    return problems


def _comparison_totals(codes: Counter[str]) -> dict[str, int]:
    documented = {k: v for k, v in codes.items() if k[0] in "rx"}
    return {
        "cells": sum(codes.values()),
        "documented": sum(documented.values()),
        "documented_report": sum(v for k, v in documented.items() if k[0] == "r"),
        "documented_executable": sum(v for k, v in documented.items() if k[0] == "x"),
        "outcome_held": sum(v for k, v in documented.items() if k[1] == "+"),
        "outcome_failed": sum(v for k, v in documented.items() if k[1] == "-"),
        "outcome_mixed": sum(v for k, v in documented.items() if k[1] == "~"),
        "outcome_unresolved": sum(v for k, v in documented.items() if k[1] == "?"),
        "absent_inputs_public": codes.get("A", 0),
        "unobservable": codes.get("U", 0),
        "blocked": codes.get("B", 0),
        "not_applicable": codes.get("NA", 0),
    }


def tally(units: list[Unit]) -> dict[str, Any]:
    """Recompute the counts the paper reports, in the layout of ``scorecards/v9/totals.json``.

    The counts do not check the blocking rule; :func:`blocked_problems` does, and
    ``tools/render_v9.py`` refuses a file that breaks it.
    """
    declare = Counter(u.cells[d].declare for u in units for d in DIMENSIONS)
    out: dict[str, Any] = {
        "units": [u.id for u in units],
        "declare": {"cells": sum(declare.values()), "codes": dict(sorted(declare.items()))},
    }
    both: Counter[str] = Counter()
    for op in COMPARISONS:
        codes = Counter(getattr(u.cells[d], op) for u in units for d in DIMENSIONS)
        both.update(codes)
        out[op] = {"cells": sum(codes.values()), "codes": dict(sorted(codes.items())), **_comparison_totals(codes)}
    out["comparisons"] = _comparison_totals(both)
    out["absent_by_unit"] = {
        u.id: sum(getattr(u.cells[d], op) == "A" for d in DIMENSIONS for op in COMPARISONS) for u in units
    }
    return out


def format_tally(t: dict[str, Any]) -> list[str]:
    """Render the counts as the rows of the paper's comparison table, after the declarations."""
    declare = t["declare"]
    parts = [f"{declare['codes'][c]} {label}" for c, label in DECLARE_CODES.items() if c in declare["codes"]]
    lines = [f"  Declaration    {declare['cells']} cells: " + ", ".join(parts), ""]
    columns = [
        ("Cells", "cells"),
        ("Documented", "documented"),
        ("Executable", "documented_executable"),
        ("Held", "outcome_held"),
        ("Failed", "outcome_failed"),
        ("Mixed", "outcome_mixed"),
        ("Unres.", "outcome_unresolved"),
        ("Inputs public", "absent_inputs_public"),
        ("Unobs.", "unobservable"),
    ]
    # Blocked and N/A are shown only when they occur, as the scorecard table shows only codes in use.
    columns += [(c, k) for c, k in (("Blocked", "blocked"), ("N/A", "not_applicable")) if t["comparisons"][k]]
    header = f"  {'Comparison':<14}" + "".join(f"{title:>{len(title) + 2}}" for title, _ in columns)
    lines += [header, "  " + "-" * (len(header) - 2)]
    for title, key in (("Consistency", "check"), ("Transport", "verify"), ("Both", "comparisons")):
        row = t[key]
        lines.append(f"  {title:<14}" + "".join(f"{row[k]:>{len(c) + 2}}" for c, k in columns))
    return lines
