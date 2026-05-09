"""Smoke test: package importable and __version__ correct."""

import compliance_enforce


def test_version() -> None:
    assert compliance_enforce.__version__ == "0.0.1"
