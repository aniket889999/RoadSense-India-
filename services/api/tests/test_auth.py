"""The optional access key covers the whole API, and is off by default."""

import pytest

from services.api.app.core import auth

KEY = "test-access-key-123"
ORIGIN = "http://localhost:3000"


@pytest.fixture
def protected(monkeypatch):
    monkeypatch.setenv(auth.ENV_API_KEY, KEY)
    auth.login_limiter.reset()
    yield
    auth.login_limiter.reset()


@pytest.mark.anyio
async def test_open_without_a_key(client, monkeypatch):
    monkeypatch.delenv(auth.ENV_API_KEY, raising=False)
    assert (await client.get("/api/v1/sessions")).status_code == 200
    assert (await client.get("/api/v1/auth/session")).json() == {"required": False, "authenticated": True}


@pytest.mark.anyio
@pytest.mark.parametrize("path", ["/api/v1/sessions", "/api/v1/sites", "/openapi.json"])
async def test_key_protects_data_routes(client, protected, path):
    assert (await client.get(path)).status_code == 401
    assert (await client.get(path, headers={auth.API_KEY_HEADER: "wrong"})).status_code == 401
    assert (await client.get(path, headers={auth.API_KEY_HEADER: KEY})).status_code == 200


@pytest.mark.anyio
async def test_sign_in_cookie_and_sign_out(client, protected):
    assert (await client.get("/api/v1/auth/session")).json() == {"required": True, "authenticated": False}
    assert (await client.post("/api/v1/auth/session", json={"access_key": "wrong"})).status_code == 401
    ok = await client.post("/api/v1/auth/session", json={"access_key": KEY})
    assert ok.status_code == 200
    cookie = ok.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and KEY not in cookie
    assert (await client.get("/api/v1/sessions")).status_code == 200

    # Writes with the cookie must come from the app's own pages.
    site = {"name": "Signed-in site"}
    assert (await client.post("/api/v1/sites", json=site, headers={"Origin": "http://localhost:9999"})).status_code == 401
    assert (await client.post("/api/v1/sites", json=site, headers={"Origin": ORIGIN})).status_code == 201

    await client.delete("/api/v1/auth/session")
    assert (await client.get("/api/v1/sessions")).status_code == 401


@pytest.mark.anyio
async def test_repeated_wrong_keys_are_slowed(client, protected):
    codes = [(await client.post("/api/v1/auth/session", json={"access_key": "no"})).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_expired_or_tampered_cookie_is_rejected(protected, monkeypatch):
    value = auth.issue_session(now=1_000)
    assert auth.session_valid(value, now=1_001)
    assert not auth.session_valid(value, now=1_000 + auth.SESSION_SECONDS)
    assert not auth.session_valid(value[:-1] + ("0" if value[-1] != "0" else "1"), now=1_001)
    monkeypatch.setenv(auth.ENV_API_KEY, "a-different-key")
    assert not auth.session_valid(value, now=1_001)


def test_websocket_needs_the_key(protected):
    from starlette.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect
    from services.api.app.main import app

    client = TestClient(app)
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/sessions/none/events"):
            pass
    with client.websocket_connect("/api/v1/sessions/none/events", headers={auth.API_KEY_HEADER: KEY}):
        pass
