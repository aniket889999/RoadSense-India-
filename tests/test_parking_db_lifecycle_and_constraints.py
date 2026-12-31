"""Tests for database constraints, partial indexes, and Alembic migrations."""

import contextlib
import os
import shutil
import sqlite3
import tempfile
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from services.api.app.models.entities import Base, Camera, ParkingLayoutRevision, Site
from services.api.app.routers.parking import LayoutRevisionStatus


@pytest.fixture
def sqlite_db():
    tmp_dir = tempfile.mkdtemp(prefix="roadsense_db_test_")
    db_path = Path(tmp_dir) / "test.db"
    engine = create_engine(f"sqlite:///{db_path}", echo=False)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()

    yield session, engine

    session.close()
    engine.dispose()
    shutil.rmtree(tmp_dir, ignore_errors=True)


def test_unique_constraint_camera_revision_number(sqlite_db):
    """STEP 4.1: (camera_id, revision_number) must be unique."""
    session, engine = sqlite_db

    site = Site(id=str(uuid.uuid4()), name="Test Site")
    session.add(site)
    session.commit()

    camera = Camera(id=str(uuid.uuid4()), site_id=site.id, name="Test Camera")
    session.add(camera)
    session.commit()

    rev1 = ParkingLayoutRevision(
        id=str(uuid.uuid4()),
        camera_id=camera.id,
        revision_number=1,
        status=LayoutRevisionStatus.DRAFT.value,
        reference_image_sha256="a" * 64,
        reference_width=640,
        reference_height=480,
    )
    session.add(rev1)
    session.commit()

    # Attempt to insert another revision with the same revision_number for the same camera
    rev2 = ParkingLayoutRevision(
        id=str(uuid.uuid4()),
        camera_id=camera.id,
        revision_number=1,  # Duplicate revision number
        status=LayoutRevisionStatus.DRAFT.value,
        reference_image_sha256="b" * 64,
        reference_width=640,
        reference_height=480,
    )
    session.add(rev2)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_partial_unique_index_one_verified_layout_per_camera(sqlite_db):
    """STEP 4.2: Enforce at most one VERIFIED layout per camera at database level."""
    session, engine = sqlite_db

    site = Site(id=str(uuid.uuid4()), name="Test Site 2")
    session.add(site)
    session.commit()

    camera = Camera(id=str(uuid.uuid4()), site_id=site.id, name="Test Camera 2")
    session.add(camera)
    session.commit()

    rev1 = ParkingLayoutRevision(
        id=str(uuid.uuid4()),
        camera_id=camera.id,
        revision_number=1,
        status=LayoutRevisionStatus.VERIFIED.value,
        reference_image_sha256="a" * 64,
        reference_width=640,
        reference_height=480,
    )
    session.add(rev1)
    session.commit()

    # Attempt to insert a second VERIFIED revision for the same camera
    rev2 = ParkingLayoutRevision(
        id=str(uuid.uuid4()),
        camera_id=camera.id,
        revision_number=2,
        status=LayoutRevisionStatus.VERIFIED.value,  # Second VERIFIED
        reference_image_sha256="a" * 64,
        reference_width=640,
        reference_height=480,
    )
    session.add(rev2)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    # But multiple INVALIDATED or DRAFT revisions are permitted
    rev3 = ParkingLayoutRevision(
        id=str(uuid.uuid4()),
        camera_id=camera.id,
        revision_number=3,
        status=LayoutRevisionStatus.INVALIDATED.value,
        reference_image_sha256="a" * 64,
        reference_width=640,
        reference_height=480,
    )
    rev4 = ParkingLayoutRevision(
        id=str(uuid.uuid4()),
        camera_id=camera.id,
        revision_number=4,
        status=LayoutRevisionStatus.INVALIDATED.value,
        reference_image_sha256="a" * 64,
        reference_width=640,
        reference_height=480,
    )
    session.add_all([rev3, rev4])
    session.commit()
    assert session.query(ParkingLayoutRevision).count() == 3


def _migration_runner(monkeypatch, tmp_path):
    """Point Alembic at a database in tmp_path and check that before every migration.

    alembic/env.py reads settings.DATABASE_URL and ignores a URL set on the Config.
    """
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.engine import make_url

    from services.api.app.core.config import settings

    db_path = tmp_path / "migration.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    config = Config(str(Path(__file__).resolve().parent.parent / "services" / "api" / "alembic.ini"))

    def migrate(direction, revision):
        target = Path(make_url(settings.DATABASE_URL).database or "").resolve()
        if not target.is_relative_to(tmp_path.resolve()):
            raise RuntimeError(f"Refusing to migrate a database outside the test directory: {target}")
        getattr(command, direction)(config, revision)

    return db_path, migrate


def _revision_and_schema(db_path):
    with contextlib.closing(sqlite3.connect(db_path)) as db:
        revision = [row[0] for row in db.execute("SELECT version_num FROM alembic_version")]
        schema = {
            name: {column[1] for column in db.execute(f'PRAGMA table_info("{name}")')}
            for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    return revision, schema


def test_alembic_upgrade_downgrade_cycle(monkeypatch, tmp_path):
    """Upgrade, downgrade and re-upgrade the approach-zone hazard migration on a disposable database."""
    db_path, migrate = _migration_runner(monkeypatch, tmp_path)

    migrate("upgrade", "e6f7a8b9c0d1")
    revision, upgraded = _revision_and_schema(db_path)
    assert revision == ["e6f7a8b9c0d1"]
    assert "approach_zone_id" in upgraded["parking_hazard_associations"]

    migrate("downgrade", "d5e6f7a8b9c0")
    revision, downgraded = _revision_and_schema(db_path)
    assert revision == ["d5e6f7a8b9c0"]
    assert "approach_zone_id" not in downgraded["parking_hazard_associations"]

    migrate("upgrade", "e6f7a8b9c0d1")
    assert _revision_and_schema(db_path) == (["e6f7a8b9c0d1"], upgraded)
    migrate("upgrade", "head")


def test_migration_guard_refuses_a_database_outside_the_test_directory(monkeypatch, tmp_path):
    from services.api.app.core.config import settings

    inside = tmp_path / "test"
    inside.mkdir()
    outside = tmp_path / "application.db"
    _, migrate = _migration_runner(monkeypatch, inside)
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{outside}")
    with pytest.raises(RuntimeError, match="outside the test directory"):
        migrate("upgrade", "head")
    assert not outside.exists()
