"""API fixtures. Keep application imports below the root pytest_configure hook."""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@pytest.hookimpl(trylast=True)
def pytest_configure(config):
    # Also fail closed if --confcutdir excluded the root conftest.
    if not getattr(config, "_roadsense_storage", None):
        raise pytest.UsageError("API tests require the root pytest storage isolation hook")


@pytest.fixture(autouse=True)
def isolated_settings(api_storage, monkeypatch):
    from services.api.app.core.config import settings

    for key, value in api_storage.items():
        monkeypatch.setattr(settings, key, value)


@pytest_asyncio.fixture
async def session_factory(api_storage, monkeypatch):
    """One database for HTTP requests, independent sessions and background workers."""
    from services.api.app import main
    from services.api.app.db import session as db
    from services.api.app.db.base import Base
    from services.api.app.services import (
        parking_occupancy_job_manager,
        stability_job_manager,
        video_processor,
    )

    engine = create_async_engine(
        api_storage["DATABASE_URL"],
        connect_args={"check_same_thread": False, "timeout": 30.0},
    )

    @event.listens_for(engine.sync_engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=10000")
        cursor.close()

    try:
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        # Each worker imports the factory by value. get_db looks it up in db.
        for module in (db, video_processor, stability_job_manager, parking_occupancy_job_manager):
            monkeypatch.setattr(module, "async_session_factory", factory)
        monkeypatch.setattr(db, "engine", engine)
        monkeypatch.setattr(main, "engine", engine)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        yield factory
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def db_session(session_factory):
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(db_session, monkeypatch):
    from services.api.app.db.session import get_db
    from services.api.app.main import app

    async def override_get_db():
        yield db_session

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
