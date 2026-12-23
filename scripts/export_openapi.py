"""Write docs/openapi.yaml from the running application definition."""

import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from shortener.app import create_app  # noqa: E402
from shortener.config import Settings  # noqa: E402


def build_spec() -> dict:
    with tempfile.TemporaryDirectory() as folder:
        settings = Settings(api_keys={"spec": "x" * 16}, database_path=f"{folder}/spec.db")
        spec = create_app(settings).openapi()
    for name in ("HTTPValidationError", "ValidationError"):
        spec["components"]["schemas"].pop(name, None)
    return spec


if __name__ == "__main__":
    text = yaml.safe_dump(build_spec(), sort_keys=False)
    (ROOT / "docs" / "openapi.yaml").write_text(text, encoding="utf-8")
