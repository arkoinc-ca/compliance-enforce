# SPDX-License-Identifier: AGPL-3.0-or-later
"""compliance-enforce: runtime sidecar for compliance enforcement."""

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version

try:
    __version__ = _pkg_version("compliance-enforce")
except PackageNotFoundError:  # package not installed (e.g. running from source tree)
    __version__ = "0.3.0-dev"
