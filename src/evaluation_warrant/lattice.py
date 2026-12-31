"""The scope lattice: six dimensions, three operations, and the status vocabulary.

A scope declaration states the conditions under which an evaluation result is
intended to hold.  The lattice separates that statement from two further
operations over it, so that a record which declares a condition and never
compares it against anything scores differently from one that does.

The three operations are ordered.  A *declaration* states the condition.  A
*check* compares the declaration against the artifacts that produced the
evidence.  A *verification* tests whether the condition holds in the setting
where the result is used.  Without a declaration there is nothing to check, and
without a check there is no established condition to transport, which is why a
dimension whose declaration failed has unreachable rather than failed cells
below it.
"""
from __future__ import annotations

from typing import Final

DIMENSIONS: Final[tuple[str, ...]] = (
    "referent",
    "claim_form_and_unit",
    "population",
    "operating_envelope",
    "version",
    "measurement_relation",
)
"""The six conditions a result is declared to hold under, in report order."""

DIMENSION_TITLES: Final[dict[str, str]] = {
    "referent": "Referent",
    "claim_form_and_unit": "Claim form and unit",
    "population": "Population",
    "operating_envelope": "Operating envelope",
    "version": "Version",
    "measurement_relation": "Measurement relation",
}
"""Display names, as the dimensions are titled in a report."""

DIMENSION_IDS: Final[dict[str, str]] = {
    "referent": "S1",
    "claim_form_and_unit": "S2",
    "population": "S3",
    "operating_envelope": "S4",
    "version": "S5",
    "measurement_relation": "S6",
}
"""Short identifiers, so a report can name a dimension in running prose and a reader can
carry it between a table and the sentence discussing it. S for scope; the letter does not
collide with any status code."""

OPERATIONS: Final[tuple[str, ...]] = ("declare", "check", "verify")
"""The three operations over each dimension, in dependency order."""

LICENSE_FIELDS: Final[tuple[str, ...]] = ("claimant", "decision")
"""Who asserts the claim, and which decision the evidence is meant to license.

These identify the claim rather than condition it, so they carry a declaration
status and no check or verify cell.
"""

STATUSES: Final[dict[str, str]] = {
    "D": "satisfied by the published record",
    "PD": "performed in prose, not recorded as a separable artifact",
    "DA": "the auditor's argument substitutes for the operation",
    "F": "nothing in the record performs the operation",
    "U": "unassessable at the audit's access tier",
    "N/A": "inapplicable to this claim type",
    "N/R": "unreachable, because the dimension's declaration failed",
}
"""Every status a cell may carry, with the condition that assigns it."""

SATISFIED: Final[str] = "D"
"""The only status that counts toward a stage's satisfied total."""

FAILED: Final[str] = "F"
"""The declaration status that makes the cells below it unreachable."""

UNREACHABLE: Final[str] = "N/R"
"""The status a check or verify cell carries when its declaration failed."""

TIERS: Final[tuple[str, ...]] = ("documentation", "evaluation", "internal")
"""Access tiers an audit can be conducted at, in increasing order of access."""
