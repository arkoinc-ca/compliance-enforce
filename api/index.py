"""Vercel serverless entrypoint for the compliance-enforce demo.

Sets DEMO_MODE=1 (and STATE_BACKEND=memory) before importing the app so that
all route guards see the env vars at module-load time, regardless of cold-start
ordering.  Vercel detects ASGI apps exported as ``app``.
"""

import os

# Must be set BEFORE importing the application so guards in policy.py and
# health.py evaluate the correct environment.
os.environ.setdefault("DEMO_MODE", "1")
os.environ.setdefault("STATE_BACKEND", "memory")

import sys

# Make src/ importable without an editable install.
_src = os.path.join(os.path.dirname(__file__), "..", "src")
if _src not in sys.path:
    sys.path.insert(0, _src)

from compliance_enforce.main import create_app  # noqa: E402

app = create_app()
