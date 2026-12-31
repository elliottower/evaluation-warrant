"""The ``evaluation-warrant`` command.

Two operations over a scope declaration.  ``check`` runs the pre-run comparisons
between a run's own declarations and the task it was given.  ``score`` reads a
set of audit scorecards, checks them against the lattice invariants, and
recomputes the per-stage totals; given the paper's audit file, it recomputes the
counts the paper reports.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import __version__
from .check import check_manifest, satisfiable, unchecked
from .errors import EvaluationWarrantError
from .lattice import DIMENSION_TITLES, OPERATIONS, STATUSES
from .models import Manifest, Scorecard, load_manifest, load_scorecard
from .render import matrix
from .score import audit, format_totals, totals
from .units import blocked_problems, format_tally, is_units_file, load_units, tally

__all__ = ["main", "build_parser"]

_YAML_SUFFIXES = (".yaml", ".yml")


def resolve(paths: list[str]) -> list[Path]:
    """Expand each argument to the YAML files it names.

    A directory contributes every YAML file directly inside it, sorted, so a
    caller can pass a directory of scorecards without depending on the shell to
    expand a glob in a stable order.
    """
    out: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            found = sorted(
                p for p in path.iterdir() if p.suffix.lower() in _YAML_SUFFIXES
            )
            if not found:
                raise EvaluationWarrantError(f"{path}: no .yaml or .yml files in directory")
            out.extend(found)
        else:
            out.append(path)
    if not out:
        raise EvaluationWarrantError("no input files")
    return out


def _check_payload(manifest: Manifest) -> dict[str, object]:
    findings = check_manifest(manifest)
    return {
        "run_id": manifest.run_id,
        "satisfiable": satisfiable(findings),
        "findings": [
            {
                "kind": f.kind,
                "subject": f.subject,
                "satisfiable": f.satisfiable,
                "reason": f.reason,
            }
            for f in findings
        ],
        "unchecked": unchecked(manifest),
    }


def cmd_check(paths: list[str], as_json: bool) -> int:
    """Compare each manifest's own declarations against its task."""
    payloads = [_check_payload(load_manifest(p)) for p in resolve(paths)]
    if as_json:
        print(json.dumps(payloads, indent=2))
    else:
        width = max((len(str(p["run_id"])) for p in payloads), default=0)
        for payload in payloads:
            run = str(payload["run_id"])
            findings = payload["findings"]
            if not isinstance(findings, list):
                raise EvaluationWarrantError(f"{run}: malformed findings")
            for finding in findings:
                verdict = "pass" if finding["satisfiable"] else "FAIL"
                print(f"  {run:<{width}}  {finding['kind']:<14} {verdict}  {finding['reason']}")
            notes = payload["unchecked"]
            if not isinstance(notes, list):
                raise EvaluationWarrantError(f"{run}: malformed unchecked list")
            for note in notes:
                print(f"  {run:<{width}}  {'unchecked':<14} ----  {note}")
    return 1 if any(not p["satisfiable"] for p in payloads) else 0


def cmd_score_units(path: Path, as_json: bool) -> int:
    """Check the paper's audit file against the blocking rule, then report its counts."""
    units = load_units(path)
    problems = {u.id: blocked_problems(u) for u in units}
    counts = tally(units)
    if as_json:
        print(json.dumps({"source": str(path), "problems": problems, **counts}, indent=2))
    else:
        for unit in units:
            found = problems[unit.id]
            print(f"  {unit.short:<8} {'PROBLEMS' if found else 'ok'}")
            for problem in found:
                print(f"      - {problem}")
        bad = sum(1 for f in problems.values() if f)
        print(f"\n  {len(units)} unit(s), {bad} with problems\n")
        for line in format_tally(counts):
            print(line)
    return 1 if any(problems.values()) else 0


def cmd_score(paths: list[str], as_json: bool) -> int:
    """Check each scorecard against the invariants, then report the totals."""
    files = resolve(paths)
    if any(is_units_file(p) for p in files):
        if len(files) > 1:
            raise EvaluationWarrantError("score the paper's audit file on its own, not with scorecards")
        return cmd_score_units(files[0], as_json)
    cards = [load_scorecard(p) for p in files]
    problems = {card.short: audit(card) for card in cards}
    stages = totals(cards)

    if as_json:
        print(
            json.dumps(
                {
                    "scorecards": [
                        {
                            "claim": c.claim,
                            "short": c.short,
                            "tier": c.tier,
                            "source": c.source,
                            "problems": problems[c.short],
                        }
                        for c in cards
                    ],
                    "stages": {
                        op: {
                            "cells": stages[op].cells,
                            "satisfied": stages[op].satisfied,
                            "counts": dict(stages[op].counts),
                        }
                        for op in OPERATIONS
                    },
                },
                indent=2,
            )
        )
    else:
        for card in cards:
            found = problems[card.short]
            if found:
                print(f"  {card.short:<8} [{card.tier}]  PROBLEMS")
                for problem in found:
                    print(f"      - {problem}")
            else:
                print(f"  {card.short:<8} [{card.tier}]  ok")
        bad = sum(1 for f in problems.values() if f)
        print(f"\n  {len(cards)} scorecard(s), {bad} with problems\n")
        for line in format_totals(stages):
            print(line)
    return 1 if any(problems.values()) else 0


def cmd_table(paths: list[str]) -> int:
    """Emit the matrix as LaTeX, read out of the scorecards."""
    print(matrix([load_scorecard(p) for p in resolve(paths)]))
    return 0


def cmd_lattice() -> int:
    """Print the dimensions, operations, and status vocabulary."""
    print("  Dimensions")
    for key, title in DIMENSION_TITLES.items():
        print(f"    {key:<22} {title}")
    print("\n  Operations")
    for op in OPERATIONS:
        print(f"    {op}")
    print("\n  Statuses")
    for code, meaning in STATUSES.items():
        print(f"    {code:<5} {meaning}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evaluation-warrant",
        description="What a claim declares about its own boundary, and whether it holds up.",
    )
    parser.add_argument("--version", action="version", version=f"evaluation-warrant {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser(
        "check",
        help="before a run: do its own declarations contradict each other?",
        description=(
            "Compare a run's declared boundary and configuration against the task it "
            "was given. Exits 1 when any predicate is unsatisfiable."
        ),
    )
    p.add_argument("manifest", nargs="+", help="run manifest YAML, or a directory of them")
    p.add_argument("--json", action="store_true", help="emit findings as JSON")
    p.set_defaults(func=lambda a: cmd_check(a.manifest, a.json))

    p = sub.add_parser(
        "score",
        help="check audit scorecards against the lattice invariants",
        description=(
            "Check each scorecard for structure and reachability, then recompute the "
            "satisfied count per stage. Given the paper's audit file (a mapping with a "
            "units key), check it and recompute the counts the paper reports. Exits 1 "
            "when any scorecard or unit has a problem."
        ),
    )
    p.add_argument("card", nargs="+", help="scorecard YAML, a directory of them, or the paper's units file")
    p.add_argument("--json", action="store_true", help="emit statuses and totals as JSON")
    p.set_defaults(func=lambda a: cmd_score(a.card, a.json))

    p = sub.add_parser("table", help="emit the scorecard matrix as a LaTeX tabular")
    p.add_argument("card", nargs="+", help="scorecard YAML, or a directory of them")
    p.set_defaults(func=lambda a: cmd_table(a.card))

    p = sub.add_parser("lattice", help="print the dimensions, operations and statuses")
    p.set_defaults(func=lambda a: cmd_lattice())

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except EvaluationWarrantError as exc:
        print(f"error: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
