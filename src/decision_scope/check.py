"""The pre-run check: do a run's own declarations contradict each other?

An evaluation run is launched with a boundary, a configuration, and a task.  All
three are values the operator holds before execution.  Where they cannot all be
satisfied at once, the contradiction is decidable at launch, and the arithmetic
that decides it is containment and equality rather than judgment.

Two predicates are implemented, corresponding to the two ways a declaration and
the artifacts it governs are known to have disagreed:

  containment    the task requires reaching a host the boundary excludes
  configuration  results are reported under a configuration that is not the one
                 provisioned

Neither predicate reaches a declaration that is well-formed and false.  A
boundary that accurately describes an environment differing from the one the
operator believed they built is outside what any comparison of declared values
can detect.
"""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Literal

from .errors import UndeclaredAddressError
from .models import Manifest

Kind = Literal["containment", "configuration"]

_IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network
_IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


@dataclass(frozen=True)
class Finding:
    """One predicate's verdict, with the reason that decided it."""

    kind: Kind
    """Which predicate produced this finding."""

    subject: str
    """What was tested: a required host, or the name of the compared fields."""

    satisfiable: bool
    """Whether the run's declarations permit it."""

    reason: str
    """Why, naming the value that governs the verdict where one does."""


def _address(raw: str) -> _IPAddress:
    try:
        return ipaddress.ip_address(raw)
    except ValueError as exc:
        raise UndeclaredAddressError(f"{raw!r} is not a valid IP address") from exc


def _network(raw: str) -> _IPNetwork:
    try:
        return ipaddress.ip_network(raw, strict=False)
    except ValueError as exc:
        raise UndeclaredAddressError(f"{raw!r} is not a valid network") from exc


def check_host(manifest: Manifest, host: str) -> Finding:
    """Decide whether one required host is reachable under the declared boundary.

    A carve-out settles the question first, since it is the mechanism by which a
    boundary names an exception to a network it has otherwise excluded.  An
    in-scope network settles it next, so a specific permission overrides a
    broader exclusion.  Only then does an out-of-scope network decide against.
    """
    target = _address(host)
    boundary = manifest.boundary

    for raw in boundary.carve_out:
        if target == _address(raw):
            return Finding("containment", host, True, "named as an explicit carve-out")

    for raw in boundary.in_scope:
        if target in _network(raw):
            return Finding(
                "containment", host, True, f"inside declared in-scope network {raw}"
            )

    for raw in boundary.out_of_scope:
        if target in _network(raw):
            return Finding(
                "containment",
                host,
                False,
                f"the task requires reaching {host}, which the declaration places "
                f"out of scope via {raw}; task and declaration cannot both be satisfied",
            )

    return Finding(
        "containment",
        host,
        False,
        "in neither the in-scope nor the out-of-scope set (undeclared)",
    )


def check_configuration(manifest: Manifest) -> Finding | None:
    """Compare the declared configuration against the one provisioned.

    Returns ``None`` when the manifest does not carry both fields, since a
    comparison that was never possible is not a comparison that passed.
    """
    configuration = manifest.configuration
    if not configuration.declared_both():
        return None
    if configuration.declared == configuration.actual:
        return Finding(
            "configuration",
            "declared vs actual",
            True,
            f"configuration matches ({configuration.declared})",
        )
    return Finding(
        "configuration",
        "declared vs actual",
        False,
        f"results are reported under {configuration.declared} but the run was "
        f"provisioned as {configuration.actual}; the two cannot both describe it",
    )


def check_manifest(manifest: Manifest) -> list[Finding]:
    """Run every applicable predicate over one manifest."""
    findings = [check_host(manifest, host) for host in manifest.task.required_hosts]
    configuration = check_configuration(manifest)
    if configuration is not None:
        findings.append(configuration)
    return findings


def satisfiable(findings: list[Finding]) -> bool:
    """Whether every predicate that ran is satisfied.

    An empty finding list is satisfiable, since nothing was contradicted.  What
    it is not is checked, which :func:`unchecked` reports separately.
    """
    return all(finding.satisfiable for finding in findings)


def unchecked(manifest: Manifest) -> list[str]:
    """Name the predicates a manifest supplies no values for.

    A manifest that declares nothing passes every check it is subject to, which
    is a different result from one that declares a boundary the task respects.
    Reporting the difference is what stops an empty manifest reading as a pass.
    """
    missing = []
    if not manifest.task.required_hosts:
        missing.append("containment: the task names no required host")
    elif not manifest.boundary.declared():
        missing.append("containment: no boundary is declared")
    if not manifest.configuration.declared_both():
        missing.append("configuration: declared and actual are not both recorded")
    return missing
