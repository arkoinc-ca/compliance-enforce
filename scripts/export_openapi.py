"""Export the OpenAPI 3.x spec to openapi.json in the repo root.

Usage:
    python scripts/export_openapi.py
"""

import json
import pathlib
import sys

# Ensure src/ is on the path when run directly (without package install).
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "src"))

from compliance_enforce.main import create_app  # noqa: E402

output_path = pathlib.Path(__file__).parent.parent / "openapi.json"
app = create_app()
spec = app.openapi()
output_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")
print(f"OpenAPI spec written to {output_path}")
