"""Client behaviour with a fake HTTP session (no network, no Home Assistant)."""
import asyncio
import importlib.util
import pathlib
import sys
import types

import pytest

pytest.importorskip("aiohttp")

ROOT = pathlib.Path(__file__).parent.parent / "custom_components" / "solaredge_portal"
_pkg = types.ModuleType("se_pkg")
_pkg.__path__ = [str(ROOT)]
sys.modules["se_pkg"] = _pkg


def _module(name):
    spec = importlib.util.spec_from_file_location(f"se_pkg.{name}", ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


const = _module("const")
api = _module("api")

FORM = '<form><input name="csrf" value="abc"><input name="password"></form>'


class Response:
    def __init__(self, status=200, text="", json=None, headers=None):
        self.status, self._text, self._json, self.headers = status, text, json, headers or {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def text(self):
        return self._text

    async def read(self):
        return b""

    async def json(self, content_type=None):
        return self._json


class Jar:
    def __init__(self):
        self.cleared = []

    def clear_domain(self, domain):
        self.cleared.append(domain)


class Session:
    def __init__(self, *responses):
        self.responses, self.cookie_jar = list(responses), Jar()

    def _next(self, *args, **kwargs):
        return self.responses.pop(0)

    get = post = request = _next


def client(*responses):
    session = Session(*responses)
    return api.SolarEdgePortalClient(session, "user@example.com", "secret"), session


def successful_login():
    return (
        Response(text=FORM),
        Response(302, headers={"Location": const.REDIRECT_URI + "?code=xyz"}),
        Response(json={"access_token": "a", "refresh_token": "r"}),
        Response(),
    )


def test_login_drops_old_identity_provider_cookies():
    c, session = client(*successful_login())
    asyncio.run(c.async_login())
    assert session.cookie_jar.cleared == [const.IDP_HOST]


@pytest.mark.parametrize("status", [429, 503])
def test_temporary_login_errors_are_not_auth_errors(status):
    c, _ = client(Response(status))
    with pytest.raises(api.ConnectionFailed):
        asyncio.run(c.async_login())


def test_rate_limited_token_refresh_keeps_the_refresh_token():
    c, _ = client(Response(429))
    c._refresh_token = "r"
    with pytest.raises(api.ConnectionFailed):
        asyncio.run(c.async_login())
    assert c._refresh_token == "r"


def test_wrong_password_is_an_auth_error():
    c, _ = client(Response(text=FORM), Response(400))
    with pytest.raises(api.AuthError):
        asyncio.run(c.async_login())


def test_rate_limited_data_request_is_retried(monkeypatch):
    async def no_sleep(_):
        return None

    monkeypatch.setattr(api.asyncio, "sleep", no_sleep)
    c, _ = client(Response(429), Response(json={"ok": 1}))
    c._logged_in = True
    assert asyncio.run(c.async_get("/x")) == {"ok": 1}
