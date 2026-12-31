"""evaluation-warrant: what a claim declares about its own boundary, and whether it holds up.

Two operations over a scope declaration.  Before a run, ``check`` compares a
declared boundary against the task the run was given, which is a containment
question over two values the operator already holds.  After the fact, ``score``
reads an audit of a published claim over six scope dimensions at three
operations each, and recomputes what the record settles; it also reads the
paper's audit, every claim in one file under the paper's finer codes.
"""
from __future__ import annotations

import importlib.metadata as _metadata

from .check import Finding, check_configuration, check_host, check_manifest, satisfiable, unchecked
from .errors import (
    CardFileError,
    EvaluationWarrantError,
    ManifestFileError,
    UndeclaredAddressError,
    UnitsFileError,
)
from .lattice import DIMENSIONS, LICENSE_FIELDS, OPERATIONS, STATUSES
from .models import (
    Boundary,
    Cell,
    Configuration,
    Manifest,
    Scorecard,
    Task,
    load_manifest,
    load_scorecard,
)
from .render import matrix
from .score import audit, totals
from .units import Unit, UnitCell, blocked_problems, load_units, tally

# Read from the installed distribution so the version lives in pyproject.toml
# alone. Hardcoding it here once let a release report the version before it.
__version__ = _metadata.version("evaluation-warrant")

__all__ = [
    "Boundary",
    "CardFileError",
    "Cell",
    "Configuration",
    "DIMENSIONS",
    "EvaluationWarrantError",
    "Finding",
    "LICENSE_FIELDS",
    "Manifest",
    "ManifestFileError",
    "OPERATIONS",
    "STATUSES",
    "Scorecard",
    "Task",
    "UndeclaredAddressError",
    "Unit",
    "UnitCell",
    "UnitsFileError",
    "audit",
    "blocked_problems",
    "check_configuration",
    "check_host",
    "check_manifest",
    "load_manifest",
    "load_scorecard",
    "load_units",
    "matrix",
    "satisfiable",
    "tally",
    "totals",
    "unchecked",
]
