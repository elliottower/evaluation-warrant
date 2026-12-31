"""Render the v9 audit tables and totals from scorecards/v9/units.yaml.

The v9 scheme separates three things a comparison cell can say: whether a comparison is
documented, the form it is documented in, and what it found. The tables in the paper and
every count its prose states come from this file, so a code changed in the YAML changes
the paper on the next build and nowhere else.

    uv run --with pyyaml python tools/render_v9.py

Writes paper/tex/generated_v9/*.tex and scorecards/v9/totals.json.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scorecards" / "v9" / "units.yaml"
OUT = ROOT / "paper" / "tex" / "generated_v9"
TOTALS = ROOT / "scorecards" / "v9" / "totals.json"

DIMENSIONS = [
    ("referent", "S1 Referent"),
    ("claim_form_and_unit", "S2 Claim form and unit"),
    ("population", "S3 Population"),
    ("operating_envelope", "S4 Operating envelope"),
    ("version", "S5 Version"),
    ("measurement_relation", "S6 Measurement relation"),
]
OPS = [("declare", "Declaration"), ("check", "Consistency"), ("verify", "Transport")]

DECLARE_CODES = {"S", "P", "N", "NA"}
COMPARE_CODES = {"r+", "r-", "r~", "r?", "x+", "x-", "x~", "x?", "A", "U", "B", "NA"}

TEX = {
    "S": r"\dS", "P": r"\dP", "N": r"\dN",
    "r+": r"\cH", "r-": r"\cF", "r~": r"\cM", "r?": r"\cQ",
    "x+": r"\xH", "x-": r"\xF", "x~": r"\xM", "x?": r"\xQ",
    "A": r"\cA", "U": r"\cU", "B": r"\cB", "NA": r"\cNA",
}


def validate(units: list[dict]) -> None:
    seen = set()
    for u in units:
        if u["id"] in seen:
            raise SystemExit(f"duplicate unit id {u['id']}")
        seen.add(u["id"])
        for key in ("claim", "claimant", "date", "decision", "source", "destination"):
            if not str(u.get(key, "")).strip():
                raise SystemExit(f"{u['id']}: unit field {key!r} is empty")
        for dim, _ in DIMENSIONS:
            cell = u["cells"][dim]
            if cell["declare"] not in DECLARE_CODES:
                raise SystemExit(f"{u['id']}/{dim}: bad declaration code {cell['declare']!r}")
            for op in ("check", "verify"):
                if cell[op] not in COMPARE_CODES:
                    raise SystemExit(f"{u['id']}/{dim}/{op}: bad comparison code {cell[op]!r}")
                # Blocked is the only code allowed below an unstated declaration, and only there.
                if (cell["declare"] == "N") != (cell[op] == "B"):
                    raise SystemExit(f"{u['id']}/{dim}/{op}: B must appear exactly where declaration is N")


def tally(units: list[dict]) -> dict:
    declare = Counter(u["cells"][d]["declare"] for u in units for d, _ in DIMENSIONS)
    per_op = {}
    for op in ("check", "verify"):
        codes = Counter(u["cells"][d][op] for u in units for d, _ in DIMENSIONS)
        documented = {k: v for k, v in codes.items() if k[0] in "rx"}
        per_op[op] = {
            "cells": sum(codes.values()),
            "codes": dict(sorted(codes.items())),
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
    both = {k: per_op["check"][k] + per_op["verify"][k] for k in per_op["check"] if k != "codes"}
    absent_by_unit = {
        u["id"]: sum(u["cells"][d][op] == "A" for d, _ in DIMENSIONS for op in ("check", "verify"))
        for u in units
    }
    return {
        "source": str(SRC.relative_to(ROOT)),
        "units": [u["id"] for u in units],
        "declare": {"cells": sum(declare.values()), "codes": dict(sorted(declare.items()))},
        "check": per_op["check"],
        "verify": per_op["verify"],
        "comparisons": both,
        "absent_by_unit": absent_by_unit,
    }


def matrix(units: list[dict]) -> str:
    n = len(units)
    cols = "l " + " ".join(["c" * n] * 3)
    head_units = " & ".join(rf"\textit{{{u['short']}}}" for u in units)
    lines = [
        rf"\begin{{tabular}}{{@{{}}{cols}@{{}}}}",
        r"\toprule",
        "& " + " & ".join(rf"\multicolumn{{{n}}}{{c}}{{\textbf{{{t}}}}}" for _, t in OPS) + r" \\",
        "".join(rf"\cmidrule(lr){{{2 + i * n}-{1 + (i + 1) * n}}}" for i in range(3)),
        r"\textbf{Dimension} & " + " & ".join([head_units] * 3) + r" \\",
        r"\midrule",
    ]
    for dim, label in DIMENSIONS:
        row = [TEX[u["cells"][dim][op]] for op, _ in OPS for u in units]
        lines.append(f"{label} & " + " & ".join(row) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def stages(t: dict) -> str:
    if t["comparisons"]["blocked"] or t["comparisons"]["not_applicable"]:
        raise SystemExit("stages table omits Blocked and N/A columns; add them before rendering")
    rows = [
        r"\begin{tabular}{@{}lrrrrrrrrr@{}}",
        r"\toprule",
        r"& & \multicolumn{6}{c}{\textbf{Comparison documented}} & \multicolumn{2}{c}{\textbf{Not documented}} \\",
        r"\cmidrule(lr){3-8}\cmidrule(lr){9-10}",
        r"\textbf{Operation} & \textbf{Cells} & \textbf{All} & \textbf{Executable} & \textbf{Held} & "
        r"\textbf{Failed} & \textbf{Mixed} & \textbf{Unres.} & \textbf{Inputs public} & \textbf{Unobs.} \\",
        r"\midrule",
    ]

    def row(title: str, o: dict) -> str:
        return (
            f"{title} & {o['cells']} & {o['documented']} & {o['documented_executable']} & "
            f"{o['outcome_held']} & {o['outcome_failed']} & {o['outcome_mixed']} & "
            f"{o['outcome_unresolved']} & {o['absent_inputs_public']} & {o['unobservable']} \\\\"
        )

    rows.append(row("Consistency", t["check"]))
    rows.append(row("Transport", t["verify"]))
    rows.append(r"\midrule")
    rows.append(row("Both", t["comparisons"]))
    rows += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(rows)


def units_table(units: list[dict]) -> str:
    lines = [
        r"\begin{tabularx}{\linewidth}{@{}>{\raggedright\arraybackslash}p{0.11\linewidth}"
        r">{\raggedright\arraybackslash}X>{\raggedright\arraybackslash}p{0.2\linewidth}"
        r">{\raggedright\arraybackslash}p{0.12\linewidth}>{\raggedright\arraybackslash}p{0.2\linewidth}@{}}",
        r"\toprule",
        r"\textbf{Unit} & \textbf{Claim} & \textbf{Claimant} & \textbf{Date} & \textbf{Decision named} \\",
        r"\midrule",
    ]
    for u in units:
        cites = ",".join(s.strip() for s in u["source"].split(";"))
        lines.append(
            f"{u['short']} & {u['claim'].strip()} \\citep{{{cites}}} & {u['claimant']} & {u['date']} & "
            f"{u['decision']} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabularx}", ""]
    return "\n".join(lines)


def scorecard(u: dict) -> str:
    lines = [
        r"\begin{tabularx}{\linewidth}{@{}>{\raggedright\arraybackslash}p{0.2\linewidth}"
        r">{\centering\arraybackslash}p{0.06\linewidth}>{\centering\arraybackslash}p{0.06\linewidth}"
        r">{\centering\arraybackslash}p{0.06\linewidth}>{\raggedright\arraybackslash}X@{}}",
        r"\toprule",
        r"\textbf{Dimension} & \textbf{Decl.} & \textbf{Cons.} & \textbf{Transp.} & \textbf{Record} \\",
        r"\midrule",
    ]
    for dim, label in DIMENSIONS:
        c = u["cells"][dim]
        lines.append(
            f"{label} & {TEX[c['declare']]} & {TEX[c['check']]} & {TEX[c['verify']]} & "
            f"{c['note'].strip()} \\\\"
        )
    lines += [
        r"\midrule",
        rf"\multicolumn{{5}}{{@{{}}p{{\linewidth}}@{{}}}}{{\textit{{Destination:}} {u['destination']}.}} \\",
        r"\bottomrule",
        r"\end{tabularx}",
        "",
    ]
    return "\n".join(lines)


def counts(t: dict) -> str:
    c, k, v, d = t["comparisons"], t["check"], t["verify"], t["declare"]
    m = {
        "nUnits": len(t["units"]),
        "declCells": d["cells"],
        "declStated": d["codes"].get("S", 0),
        "declPartial": d["codes"].get("P", 0),
        "declMissing": d["codes"].get("N", 0),
        "cmpCells": c["cells"],
        "cmpDocumented": c["documented"],
        "cmpExecutable": c["documented_executable"],
        "cmpAbsent": c["absent_inputs_public"],
        "cmpUnobservable": c["unobservable"],
        "cmpHeld": c["outcome_held"],
        "cmpFailed": c["outcome_failed"],
        "cmpMixed": c["outcome_mixed"],
        "cmpUnresolved": c["outcome_unresolved"],
        "consCells": k["cells"],
        "consDocumented": k["documented"],
        "consAbsent": k["absent_inputs_public"],
        "consUnobservable": k["unobservable"],
        "transCells": v["cells"],
        "transDocumented": v["documented"],
        "transUnobservable": v["unobservable"],
        "transAbsent": v["absent_inputs_public"],
    }
    lines = [r"% Written by tools/render_v9.py from scorecards/v9/units.yaml. Do not edit."]
    lines += [rf"\newcommand{{\{name}}}{{{value}}}" for name, value in m.items()]
    return "\n".join(lines) + "\n"


def main() -> int:
    units = yaml.safe_load(SRC.read_text())["units"]
    validate(units)
    t = tally(units)
    TOTALS.write_text(json.dumps(t, indent=2) + "\n", encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "counts.tex").write_text(counts(t), encoding="utf-8")
    (OUT / "matrix.tex").write_text(matrix(units), encoding="utf-8")
    (OUT / "stages.tex").write_text(stages(t), encoding="utf-8")
    (OUT / "units.tex").write_text(units_table(units), encoding="utf-8")
    for u in units:
        (OUT / f"scorecard_{u['id']}.tex").write_text(scorecard(u), encoding="utf-8")
    print(json.dumps({k: t[k] for k in ("declare", "comparisons", "absent_by_unit")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
