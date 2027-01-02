"""Every API path the web dashboard calls must exist in the FastAPI application.

Guards against front-end/back-end route drift (the parking job video/manifest/timeline/detail/cancel
calls once pointed at /api/v1/occupancy/jobs/{id}/... while the API serves /api/v1/parking/jobs/{id}/...).
"""

from __future__ import annotations

import re
from pathlib import Path

from services.api.app.main import app

REPO_ROOT = Path(__file__).resolve().parents[1]
CLIENT_FILES = [
    REPO_ROOT / "apps" / "web" / "src" / "lib" / "api.ts",
    REPO_ROOT / "apps" / "web" / "src" / "lib" / "parkingApi.ts",
]
_CALL = re.compile(r"\$\{API_BASE(?:_URL)?\}(/(?:api/v1|health)/[^`'\"?\s]*)")
_TEMPLATE = re.compile(r"\$\{[^}]+\}")
_PARAM = re.compile(r"\{[^}]+\}")


def _client_paths() -> set[str]:
    paths: set[str] = set()
    for f in CLIENT_FILES:
        for m in _CALL.finditer(f.read_text(encoding="utf-8")):
            path = _TEMPLATE.sub("{}", m.group(1))
            # A template glued to the end of a segment (e.g. `associations${qs}`) is a query string, not a path part.
            path = re.sub(r"(?<=[^/])\{\}$", "", path)
            paths.add(path.rstrip("/"))
    return paths


def test_client_files_found_and_parsed() -> None:
    assert all(f.exists() for f in CLIENT_FILES)
    assert len(_client_paths()) >= 30


def test_every_web_api_call_exists_in_openapi() -> None:
    served = {_PARAM.sub("{}", p).rstrip("/") for p in app.openapi()["paths"]}
    missing = sorted(p for p in _client_paths() if p not in served)
    assert not missing, f"web client calls paths the API does not serve: {missing}"
