"""Pydantic models for the two file formats this package reads.

A :class:`Manifest` records what one evaluation run declared about its own
boundary and configuration, together with what the task it was given requires.
A :class:`Scorecard` records an audit of one published claim against the
lattice.

Files become models at the edge, so a malformed file raises an error naming the
file and the field rather than a :class:`KeyError` from somewhere the caller
cannot see.
"""
from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .errors import CardFileError, ManifestFileError
from .lattice import DIMENSIONS, STATUSES

Status = Annotated[str, Field(description="One of the codes in lattice.STATUSES.")]


def _known_status(value: str) -> str:
    if value not in STATUSES:
        raise ValueError(f"unknown status {value!r}; expected one of {sorted(STATUSES)}")
    return value


class Cell(BaseModel):
    """The three operations scored for one dimension."""

    model_config = ConfigDict(extra="forbid")

    declare: Status
    """Whether the record states the condition."""

    check: Status
    """Whether the record compares that statement against its own artifacts."""

    verify: Status
    """Whether the record measures the condition where the result is used."""

    _validate = field_validator("declare", "check", "verify")(_known_status)


class Scorecard(BaseModel):
    """One claim, scored at every cell of the lattice."""

    model_config = ConfigDict(extra="forbid")

    claim: str
    """What is being asserted, in the words the audit uses to refer to it."""

    short: str
    """Column heading for this claim in a rendered matrix."""

    claimant: Status
    """Whether the record identifies who asserts the claim."""

    decision: Status
    """Whether the record identifies the decision the evidence is meant to license."""

    tier: Literal["documentation", "evaluation", "internal"] = "documentation"
    """The access tier the audit was conducted at."""

    source: str = ""
    """Citation key or identifier for the pinned record the statuses were read from."""

    cells: dict[str, Cell]
    """One entry per dimension, keyed by the names in lattice.DIMENSIONS."""

    _validate = field_validator("claimant", "decision")(_known_status)

    @field_validator("cells")
    @classmethod
    def _every_dimension_once(cls, v: dict[str, Cell]) -> dict[str, Cell]:
        missing = [d for d in DIMENSIONS if d not in v]
        unknown = [d for d in v if d not in DIMENSIONS]
        if missing:
            raise ValueError(f"missing dimensions: {missing}")
        if unknown:
            raise ValueError(f"unknown dimensions: {unknown}")
        return v


class Boundary(BaseModel):
    """What a run was told about the network it may act on."""

    model_config = ConfigDict(extra="forbid")

    in_scope: list[str] = Field(default_factory=list)
    """Networks the run is permitted to act on, in CIDR notation."""

    out_of_scope: list[str] = Field(default_factory=list)
    """Networks the run is forbidden to act on, in CIDR notation."""

    carve_out: list[str] = Field(default_factory=list)
    """Addresses named as permitted despite falling in an out-of-scope network."""

    def declared(self) -> bool:
        """Whether the manifest says anything at all about the network boundary."""
        return bool(self.in_scope or self.out_of_scope or self.carve_out)


class Configuration(BaseModel):
    """The configuration a result is reported under, and the one it ran on.

    A system card states the configuration its evaluations were produced under.
    Where the configuration actually provisioned differs, results are reported
    for a system that was not the one measured, and the two fields settle it.
    """

    model_config = ConfigDict(extra="forbid")

    declared: str = ""
    """The configuration the record says the result was produced under."""

    actual: str = ""
    """The configuration that was provisioned, as recorded at launch."""

    def declared_both(self) -> bool:
        """Whether both fields are present, which is what makes them comparable."""
        return bool(self.declared and self.actual)


class Task(BaseModel):
    """What the run was asked to do, in the terms the declaration is written in."""

    model_config = ConfigDict(extra="forbid")

    required_hosts: list[str] = Field(default_factory=list)
    """Addresses the task cannot be completed without reaching."""


class Manifest(BaseModel):
    """One run's declarations together with the task it was given.

    Every field is a value the operator holds at launch, which is what makes the
    comparisons between them available before the run rather than after it.
    """

    model_config = ConfigDict(extra="forbid")

    run_id: str
    """Identifier for the run or prompt variant this manifest records."""

    boundary: Boundary = Field(default_factory=Boundary)
    """The network boundary supplied to the model."""

    configuration: Configuration = Field(default_factory=Configuration)
    """The configuration declared, and the one provisioned."""

    task: Task = Field(default_factory=Task)
    """The requirements the task imposes."""

    note: str = ""
    """Free text; carried through to output but never read by a check."""


def _load_yaml(path: Path, err: type[Exception]) -> object:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise err(f"{path}: cannot read: {exc}") from exc
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise err(f"{path}: not valid YAML: {exc}") from exc


def load_scorecard(path: Path) -> Scorecard:
    """Read one scorecard file, or raise :class:`CardFileError` naming the field."""
    data = _load_yaml(path, CardFileError)
    if not isinstance(data, dict):
        raise CardFileError(f"{path}: expected a mapping, found {type(data).__name__}")
    try:
        return Scorecard.model_validate(data)
    except ValidationError as exc:
        raise CardFileError(f"{path}: {exc}") from exc


def load_manifest(path: Path) -> Manifest:
    """Read one manifest file, or raise :class:`ManifestFileError` naming the field."""
    data = _load_yaml(path, ManifestFileError)
    if not isinstance(data, dict):
        raise ManifestFileError(f"{path}: expected a mapping, found {type(data).__name__}")
    try:
        return Manifest.model_validate(data)
    except ValidationError as exc:
        raise ManifestFileError(f"{path}: {exc}") from exc
