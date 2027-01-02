"""Exercise the real pytest bootstrap without touching checkout storage."""

import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


REPO = Path(__file__).resolve().parents[3]
STORAGE_KEYS = ("DATABASE_URL", "MEDIA_ROOT", "ROADSENSE_SESSION_STORAGE")


def _probe(checkout, source, **overrides):
    # A separate interpreter tests collection, before fixtures or the app can
    # cache settings. Use a fake checkout even for deliberately unsafe inputs.
    shutil.copyfile(REPO / "conftest.py", checkout / "conftest.py")
    (checkout / "test_probe.py").write_text(source, encoding="utf-8")
    env = os.environ.copy()
    for key in (*STORAGE_KEYS, "PYTEST_ADDOPTS"):
        env.pop(key, None)
    env.update(PYTHONPATH=str(REPO), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", **overrides)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "--confcutdir=.", "-q", "test_probe.py"],
        cwd=checkout, env=env, capture_output=True, text=True, timeout=30,
    )


@pytest.mark.parametrize("key,value", [
    ("DATABASE_URL", "sqlite+aiosqlite:///outputs/roadsense.db"),
    ("DATABASE_URL", "sqlite:///file:alias/roadsense.db?uri=true"),
    ("MEDIA_ROOT", "outputs"),
    ("ROADSENSE_SESSION_STORAGE", "alias/sessions"),
    ("TMPDIR", "outputs"),
])
def test_guard_aborts_before_collection(tmp_path, key, value):
    (tmp_path / "outputs").mkdir()
    (tmp_path / "alias").symlink_to(tmp_path / "outputs", target_is_directory=True)
    result = _probe(tmp_path, "raise AssertionError('collected unsafe test')", **{key: value})
    assert result.returncode == pytest.ExitCode.USAGE_ERROR, result.stdout + result.stderr
    assert f"{key} points into repository outputs" in result.stderr


def test_storage_is_temporary_before_application_import(tmp_path):
    # An unpatched SQLite engine would resolve the default URL against cwd.
    outputs = tmp_path / "outputs"
    outputs.mkdir()
    sentinel = outputs / "roadsense.db"
    sentinel.write_bytes(b"must not be opened")
    result = _probe(tmp_path, """
import asyncio
import os
from pathlib import Path
from services.api.app.core.config import settings
from services.api.app.db.session import engine

database = Path(engine.url.database)
media = Path(settings.MEDIA_ROOT)
sessions = Path(settings.ROADSENSE_SESSION_STORAGE)
assert all(p.is_absolute() for p in (database, media, sessions))
assert database.parent == media.parent == sessions.parent
assert database.parent.name.startswith("roadsense-pytest-")
assert len({database, media, sessions}) == 3
assert str(engine.url) == settings.DATABASE_URL == os.environ["DATABASE_URL"]
assert str(media) == os.environ["MEDIA_ROOT"]
assert str(sessions) == os.environ["ROADSENSE_SESSION_STORAGE"]

async def write_probe():
    async with engine.begin() as conn:
        await conn.exec_driver_sql("CREATE TABLE isolation_probe (id INTEGER)")
    await engine.dispose()

def test_write_and_record_root():
    asyncio.run(write_probe())
    assert database.is_file()
    Path("used_root").write_text(str(database.parent))
""", MEDIA_ROOT=str(tmp_path / "outside-media"))
    assert result.returncode == 0, result.stdout + result.stderr
    assert sentinel.read_bytes() == b"must not be opened"
    assert list(outputs.iterdir()) == [sentinel]
    assert not Path((tmp_path / "used_root").read_text()).exists()


@pytest.mark.asyncio
async def test_requests_and_workers_share_only_the_test_database(session_factory, api_storage):
    from services.api.app import main
    from services.api.app.core.config import settings
    from services.api.app.db import session as db
    from services.api.app.models.entities import Site
    from services.api.app.services import (
        parking_occupancy_job_manager,
        stability_job_manager,
        video_processor,
    )

    assert db.engine is main.engine
    assert str(db.engine.url) == settings.DATABASE_URL == api_storage["DATABASE_URL"]
    assert db.async_session_factory is session_factory
    async for session in db.get_db():
        session.add(Site(id="storage-probe", name="Isolated"))
    for worker in (video_processor, stability_job_manager, parking_occupancy_job_manager):
        assert worker.async_session_factory is session_factory
        async with worker.async_session_factory() as session:
            assert (await session.get(Site, "storage-probe")).name == "Isolated"
