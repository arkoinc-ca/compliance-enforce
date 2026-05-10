# SPDX-License-Identifier: AGPL-3.0-or-later
"""Smoke test: package importable and __version__ matches pyproject metadata."""

from importlib.metadata import version as _pkg_version

import compliance_enforce


def test_version_matches_pyproject() -> None:
    """V-B fix: assert __version__ is sourced from package metadata, not a hardcoded string."""
    assert compliance_enforce.__version__ == _pkg_version("compliance-enforce")
