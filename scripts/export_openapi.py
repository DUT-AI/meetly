"""Export FastAPI OpenAPI 3.1 schema to JSON without starting the HTTP server.

Usage:
    uv run --no-sync python scripts/export_openapi.py [output_path]
"""

import json
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Provide safe fallback secret when exporting schema offline in CI/local environments.
os.environ.setdefault("JWT_SECRET_KEY", "openapi-export-placeholder-secret")

from apps.api.main import app


def main() -> None:
    output_path = (
        Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT_DIR / "web" / "openapi.json"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    schema = app.openapi()
    output_path.write_text(
        json.dumps(schema, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    paths_count = len(schema.get("paths", {}))
    schemas_count = len(schema.get("components", {}).get("schemas", {}))
    print(
        f"Exported OpenAPI schema to {output_path} ({paths_count} paths, {schemas_count} schemas)"
    )


if __name__ == "__main__":
    main()
