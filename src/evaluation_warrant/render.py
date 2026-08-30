"""Emit the scorecard set as the LaTeX matrix a report prints.

Rendering from the scorecards rather than maintaining the table by hand is what
keeps a status changed in an audit from disagreeing with the table that reports
it.
"""
from __future__ import annotations

from .lattice import DIMENSION_IDS, DIMENSIONS, DIMENSION_TITLES, LICENSE_FIELDS, OPERATIONS
from .models import Scorecard
from .score import totals


def matrix(cards: list[Scorecard]) -> str:
    """Return the dimension-by-claim matrix as a LaTeX tabular."""
    n = len(cards)
    colspec = "@{}l " + (("c" * n) + " c ") * 2 + ("c" * n) + "@{}"
    heads = " & ".join(rf"\textit{{{c.short}}}" for c in cards)
    stages = totals(cards)

    lines = [rf"\begin{{tabular}}{{{colspec}}}", r"\toprule"]
    lines.append(
        # The third column measures transport -- a measurement in the context of use. It does
        # not measure realization, which asks whether the run happened under the conditions it
        # declared; published records cannot answer that, so nothing here scores it.
        r"& \multicolumn{%d}{c}{\textbf{Declaration}} && \multicolumn{%d}{c}{\textbf{Consistency}} "
        r"&& \multicolumn{%d}{c}{\textbf{Transport}} \\" % (n, n, n)
    )
    lines.append(
        rf"\cmidrule{{2-{n + 1}}}\cmidrule{{{n + 3}-{2 * n + 2}}}"
        rf"\cmidrule{{{2 * n + 4}-{3 * n + 3}}}"
    )
    lines.append(rf"\textbf{{Dimension}} & {heads} && {heads} && {heads} \\")
    lines.append(r"\midrule")

    for dim in DIMENSIONS:
        row = [f"{DIMENSION_IDS[dim]} {DIMENSION_TITLES[dim]}"]
        for op in OPERATIONS:
            row.append(" & ".join(getattr(c.cells[dim], op) for c in cards))
        lines.append(f"{row[0]:<24}& " + " && ".join(row[1:]) + r" \\")

    lines.append(r"\midrule")
    sat = " && ".join(
        r"\multicolumn{%d}{c}{\textbf{%d of %d}}" % (n, stages[op].satisfied, stages[op].cells)
        for op in OPERATIONS
    )
    lines.append(rf"\textbf{{Satisfied}}  & {sat} \\")
    lines.append(r"\midrule")
    lines.append(r"\multicolumn{%d}{@{}l}{\emph{License fields}} \\" % (3 * n + 3))
    for name in LICENSE_FIELDS:
        cells = " & ".join(getattr(c, name) for c in cards)
        blanks = " & ".join(["---"] * n)
        lines.append(f"{name.title():<20}& {cells} && {blanks} && {blanks} " + r"\\")
    lines.append(r"\bottomrule")
    lines.append(r"\end{tabular}")
    return "\n".join(lines)
