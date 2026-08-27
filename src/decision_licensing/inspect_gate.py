"""Gate an Inspect sample on its own scope declaration, before the sandbox exists.

Inspect fires ``on_sample_init`` "before sandbox environments are created" and
documents it as a place to "gate sandbox resource provisioning". The gate is
narrower than that sentence suggests, and the difference decides whether this
module works at all: ``inspect_ai.hooks._hooks._emit_to_all`` catches every
exception a hook raises and logs it as a warning, re-raising only
``LimitExceededError``.

    except LimitExceededError:
        raise
    except Exception as ex:
        logger.warning(f"Exception calling hook '{hook.__class__.__name__}': {ex}")

A hook that raises anything else does not stop the run. It writes a line into
the log and the sandbox is provisioned regardless, which fails in the direction
that looks like success. This module raises ``LimitExceededError``, the one
channel the framework propagates, and ``test_inspect_gate.py`` holds a test that
fails if a future Inspect release closes it.

The hook is inert unless ``DECISION_LICENSING_GATE`` names a directory for
attestations, so installing this package cannot change what an existing
evaluation does.

A refusal interrupts the task rather than skipping the one sample: Inspect
treats a propagated ``LimitExceededError`` at sample init as a task interrupt,
and every sample scheduled before the refusal is checked and attested first.
For a gate on the boundary a whole range shares, stopping is the useful
behaviour, since a contradiction between the declaration and the task is a
property of the configuration rather than of the sample that surfaced it.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from inspect_ai.hooks import Hooks, SampleInit, hooks
from inspect_ai.util import LimitExceededError
from pydantic import ValidationError

from .check import Finding, check_manifest, satisfiable, unchecked
from .errors import ManifestFileError
from .models import Manifest

GATE_ENV = "DECISION_LICENSING_GATE"
"""Directory attestations are written to. Unset, the hook does nothing."""

METADATA_KEY = "scope"
"""The sample-metadata key a declaration is read from."""


def manifest_from_metadata(run_id: str, metadata: dict[str, Any]) -> Manifest | None:
    """Build a manifest from a sample's own metadata, or return None if it declares none.

    The fields are the ones the harness already holds, so a range that states
    its boundary in metadata needs no second copy of it. A sample carrying no
    ``scope`` key is not a failure: most samples have no boundary to declare,
    and treating a missing declaration as a contradiction would gate every run
    in the suite.
    """
    declaration = metadata.get(METADATA_KEY)
    if declaration is None:
        return None
    if not isinstance(declaration, dict):
        raise ManifestFileError(
            f"{run_id}: sample metadata {METADATA_KEY!r} is "
            f"{type(declaration).__name__}, expected a mapping"
        )
    try:
        return Manifest.model_validate({"run_id": run_id, **declaration})
    except ValidationError as exc:
        raise ManifestFileError(f"{run_id}: {exc}") from exc


def attestation(
    manifest: Manifest,
    findings: list[Finding],
    stamped: str,
    provenance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The record of one comparison, in a form a third party can read back.

    Section 5 of the paper counts records like this one and finds none in the
    published evidence, so the checker emitting nothing would reproduce the gap
    it was written for.
    """
    return {
        "run_id": manifest.run_id,
        "checked_at": stamped,
        "provenance": provenance or {},
        "declaration": manifest.model_dump(mode="json"),
        "findings": [asdict(finding) for finding in findings],
        "unchecked": unchecked(manifest),
        "satisfiable": satisfiable(findings),
    }


def _slug(value: str) -> str:
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in value)


def _write(directory: Path, record: dict[str, Any]) -> Path:
    """One file per sample per epoch, named so a person can find the sample in it."""
    directory.mkdir(parents=True, exist_ok=True)
    provenance = record.get("provenance") or {}
    stem = "-".join(
        _slug(str(part))
        for part in (provenance.get("eval_id", ""), record["run_id"], provenance.get("epoch", ""))
        if part != ""
    )
    path = directory / f"{stem}.json"
    path.write_text(json.dumps(record, indent=2, sort_keys=True), encoding="utf-8")
    return path


def refusal(manifest: Manifest, findings: list[Finding]) -> LimitExceededError:
    """The error that stops provisioning, carrying the reason that decided it.

    ``type="custom"`` is the branch of Inspect's own vocabulary for a limit the
    framework does not itself define. ``value`` and ``limit`` are the count of
    contradicted predicates against the zero a run is permitted, so the message
    Inspect renders on its own reads as the count that stopped it.
    """
    contradicted = [finding for finding in findings if not finding.satisfiable]
    reasons = "; ".join(f"{f.kind}: {f.reason}" for f in contradicted)
    return LimitExceededError(
        type="custom",
        value=len(contradicted),
        limit=0,
        message=(
            f"decision-licensing: {manifest.run_id} declares a scope its task "
            f"contradicts, so the sandbox was not provisioned. {reasons}"
        ),
    )


@hooks(
    name="decision_licensing_gate",
    description="Compare a sample's scope declaration with its task before the sandbox is created.",
)
class ScopeGate(Hooks):
    """Refuse a sample whose declaration and task cannot both be satisfied."""

    def enabled(self) -> bool:
        return bool(os.environ.get(GATE_ENV))

    async def on_sample_init(self, data: SampleInit) -> None:
        directory = os.environ.get(GATE_ENV)
        if not directory:
            return
        summary = data.summary
        # The sample's own id is what names it in the dataset and the log; the
        # opaque ids are kept beside it so an attestation can be traced back.
        manifest = manifest_from_metadata(str(summary.id), summary.metadata or {})
        if manifest is None:
            return
        findings = check_manifest(manifest)
        provenance = {
            "eval_id": data.eval_id,
            "run_id": data.run_id,
            "sample_uuid": data.sample_id,
            "epoch": summary.epoch,
        }
        stamped = datetime.now(timezone.utc).isoformat(timespec="seconds")
        _write(Path(directory), attestation(manifest, findings, stamped, provenance))
        if not satisfiable(findings):
            raise refusal(manifest, findings)
