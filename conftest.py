"""Test storage protection and explicit local-media requirements.

Only the two recorded real-media integration tests need machine-local files.
The remaining suite uses synthetic fixtures or mocked model/device adapters;
it must continue running on asset-free CPU CI workers.
"""

import os
from pathlib import Path
from urllib.parse import unquote

import pytest


REPO_ROOT = Path(__file__).resolve().parent


def _reject_outputs(name, path):
    if Path(path).resolve().is_relative_to((REPO_ROOT / "outputs").resolve()):
        raise pytest.UsageError(f"{name} points into repository outputs, refusing test run")


def _check_storage_paths(config):
    # SQLite and MEDIA_ROOT resolve from cwd. session_dir joins the repo root.
    if url := os.environ.get("DATABASE_URL"):
        from sqlalchemy.engine import make_url

        database = make_url(url)
        if database.get_backend_name() == "sqlite" and database.database:
            path = database.database
            if path.startswith("file:"):
                path = unquote(path[5:])
            _reject_outputs("DATABASE_URL", path)
    if media := os.environ.get("MEDIA_ROOT"):
        _reject_outputs("MEDIA_ROOT", media)
    if sessions := os.environ.get("ROADSENSE_SESSION_STORAGE"):
        _reject_outputs("ROADSENSE_SESSION_STORAGE", REPO_ROOT / sessions)
    # A temp root pointing back into outputs would defeat the isolation.
    for name in ("TMPDIR", "TEMP", "TMP", "PYTEST_DEBUG_TEMPROOT"):
        if value := os.environ.get(name):
            _reject_outputs(name, value)
    if basetemp := config.getoption("basetemp"):
        _reject_outputs("--basetemp", basetemp)


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    _check_storage_paths(config)


LOCAL_ASSET_TESTS = {
    "tests/test_stability_engine.py::test_real_parking_video_read_only_negative_check": (
        "/Users/aniket/Downloads/PARKING LOT TEST.mp4",
        "/Users/aniket/Downloads/parking_reference.jpg",
    ),
    "services/api/tests/test_parking_evidence_workflow.py::test_unstable_negative_video_remains_strictly_blocked": (
        "/Users/aniket/Downloads/PARKING LOT TEST.mp4",
    ),
}


def pytest_collection_modifyitems(items):
    for item in items:
        # Parametrized variants have the same asset requirements.
        nodeid = item.nodeid.split("[", 1)[0]
        paths = LOCAL_ASSET_TESTS.get(nodeid)
        if paths:
            item.add_marker(pytest.mark.requires_local_assets(*paths))


def pytest_runtest_setup(item):
    for marker in item.iter_markers("requires_local_assets"):
        if not marker.args:
            raise pytest.UsageError("requires_local_assets needs at least one file path")
        missing = [str(path) for path in marker.args if not Path(path).is_file()]
        if missing:
            pytest.skip("Required local asset files unavailable: " + ", ".join(missing))
