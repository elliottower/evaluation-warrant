"""Exceptions raised by decision-licensing.

Library code raises these; only :mod:`decision_licensing.cli` catches them and turns
them into an exit code.
"""
from __future__ import annotations


class DecisionLicensingError(Exception):
    """Base class for every error this package raises."""


class CardFileError(DecisionLicensingError):
    """A scorecard file could not be read, parsed, or validated."""


class ManifestFileError(DecisionLicensingError):
    """A run manifest could not be read, parsed, or validated."""


class UndeclaredAddressError(DecisionLicensingError):
    """A manifest names an address or network that is not valid notation."""
