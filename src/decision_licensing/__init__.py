"""decision-licensing: what a claim declares about its own boundary, and whether it holds up.

Two operations over a scope declaration.  Before a run, ``check`` compares a
declared boundary against the task the run was given, which is a containment
question over two values the operator already holds.  After the fact, ``score``
reads an audit of a published claim over six scope dimensions at three
operations each, and recomputes what the record settles.
"""
from __future__ import annotations

import importlib.metadata as _metadata

from .check import Finding, check_configuration, check_host, check_manifest, satisfiable, unchecked
from .errors import (
    CardFileError,
    DecisionLicensingError,
    ManifestFileError,
    UndeclaredAddressError,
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

# Read from the installed distribution so the version lives in pyproject.toml
# alone. Hardcoding it here let 0.3.0 ship reporting 0.2.0.
__version__ = _metadata.version("decision-licensing")

__all__ = [
    "Boundary",
    "CardFileError",
    "Cell",
    "Configuration",
    "DIMENSIONS",
    "DecisionLicensingError",
    "Finding",
    "LICENSE_FIELDS",
    "Manifest",
    "ManifestFileError",
    "OPERATIONS",
    "STATUSES",
    "Scorecard",
    "Task",
    "UndeclaredAddressError",
    "audit",
    "check_configuration",
    "check_host",
    "check_manifest",
    "load_manifest",
    "load_scorecard",
    "matrix",
    "satisfiable",
    "totals",
    "unchecked",
]
