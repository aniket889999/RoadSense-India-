"""Bounded first-load checks for the road worker and readiness probe."""

from concurrent.futures import Future
from threading import Barrier, Lock, Thread
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from services.api.app.services import model_loader


def _submit(call):
    # A stuck lock must fail the test without holding pytest open at shutdown.
    future = Future()

    def run():
        try:
            future.set_result(call())
        except BaseException as exc:
            future.set_exception(exc)

    Thread(target=run, daemon=True).start()
    return future


@pytest.fixture
def cold_loader(monkeypatch, tmp_path):
    monkeypatch.setattr(model_loader, "_lock", Lock())
    for name in ("_cached_config", "_cached_model_info", "_cached_model"):
        monkeypatch.setattr(model_loader, name, None)
    config = object()
    info = SimpleNamespace(checkpoint_path=tmp_path / "best.pt", checkpoint_sha256="a" * 64)
    verify = Mock(return_value=info)
    load = Mock(return_value=object())
    monkeypatch.setattr(model_loader, "load_frozen_baseline_config", Mock(return_value=config))
    monkeypatch.setattr(model_loader, "verify_frozen_baseline", verify)
    monkeypatch.setattr(model_loader, "load_verified_yolo_model", load)
    return config, info, verify, load


@pytest.mark.asyncio
async def test_concurrent_cold_load_then_cached_load_and_readiness(client, cold_loader):
    config, info, verify, load = cold_loader
    start = Barrier(8, timeout=5)

    def first_load():
        start.wait()
        return model_loader.get_verified_model()

    callers = [_submit(first_load) for _ in range(start.parties)]
    for caller in callers:
        assert caller.result(timeout=6) == (load.return_value, info)
    assert _submit(model_loader.get_verified_model).result(timeout=3) == (load.return_value, info)
    assert _submit(model_loader.get_verified_model_info).result(timeout=3) == (config, info)
    assert (await client.get("/health/ready")).status_code == 200
    verify.assert_called_once_with(config)
    load.assert_called_once_with(info.checkpoint_path, info.checkpoint_sha256)


def test_failed_verification_never_loads_and_can_retry(cold_loader):
    _, info, verify, load = cold_loader
    verify.side_effect = [model_loader.FrozenBaselineVerificationError("bad checkpoint"), info]
    with pytest.raises(model_loader.FrozenBaselineVerificationError, match="bad checkpoint"):
        _submit(model_loader.get_verified_model).result(timeout=3)
    load.assert_not_called()
    assert _submit(model_loader.get_verified_model).result(timeout=3) == (load.return_value, info)
    assert verify.call_count == 2
    load.assert_called_once_with(info.checkpoint_path, info.checkpoint_sha256)
