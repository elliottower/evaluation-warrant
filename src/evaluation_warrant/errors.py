"""Exceptions raised by evaluation-warrant.

Library code raises these; only :mod:`evaluation_warrant.cli` catches them and turns
them into an exit code.
"""
from __future__ import annotations


class EvaluationWarrantError(Exception):
    """Base class for every error this package raises."""


class CardFileError(EvaluationWarrantError):
    """A scorecard file could not be read, parsed, or validated."""


class UnitsFileError(EvaluationWarrantError):
    """The paper's audit file could not be read, parsed, or validated."""


class ManifestFileError(EvaluationWarrantError):
    """A run manifest could not be read, parsed, or validated."""


class UndeclaredAddressError(EvaluationWarrantError):
    """A manifest names an address or network that is not valid notation."""
