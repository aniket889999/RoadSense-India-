"""Tests for health & system telemetry endpoints."""

from functools import partial
from types import SimpleNamespace

import pytest

from tests.test_model_provenance import RUN_ID, make_frozen_repository, sha256


@pytest.fixture
def checkpoint(tmp_path, monkeypatch):
    """Verify small local artifacts with the real loader, independent of any cached model."""
    from services.api.app.services import model_loader

    root, config, run_dir, _ = make_frozen_repository(tmp_path)
    monkeypatch.setattr(model_loader, "settings", SimpleNamespace(frozen_config_path=config))
    monkeypatch.setattr(model_loader, "_cached_config", None)
    monkeypatch.setattr(model_loader, "_cached_model_info", None)
    for name in ("load_frozen_baseline_config", "verify_frozen_baseline"):
        monkeypatch.setattr(model_loader, name, partial(getattr(model_loader, name), repo_root=root))
    return run_dir / "weights" / "best.pt"


@pytest.mark.asyncio
async def test_health_live(client):
    response = await client.get("/health/live")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data
    assert "version" in data


@pytest.mark.asyncio
async def test_health_ready(client, checkpoint):
    response = await client.get("/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"


@pytest.mark.asyncio
async def test_health_system(client, checkpoint):
    response = await client.get("/health/system")
    assert response.status_code == 200
    data = response.json()
    assert data["database_connected"] is True
    assert data["model_verified"] is True
    assert data["status"] == "operational"
    assert data["model_run_id"] == RUN_ID
    assert data["model_hash_prefix"] == sha256(checkpoint)[:8]
    assert "disk_free_gb" in data


@pytest.mark.asyncio
async def test_health_rejects_invalid_checkpoint(client, checkpoint):
    checkpoint.write_bytes(b"corrupted fixture")

    ready = await client.get("/health/ready")
    assert ready.status_code == 503
    assert "Model configuration is not ready" in ready.json()["detail"]

    system = await client.get("/health/system")
    assert system.status_code == 200
    data = system.json()
    assert data["database_connected"] is True
    assert data["status"] == "degraded"
    assert data["model_verified"] is False
    assert data["model_hash_prefix"] is None
    assert data["model_run_id"] is None
