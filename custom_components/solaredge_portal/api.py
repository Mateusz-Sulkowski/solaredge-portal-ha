"""Async client for the SolarEdge monitoring portal (unofficial, cookie session)."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
import re
import secrets
from typing import Any
from urllib.parse import parse_qs, urlparse

import aiohttp

from .const import BACKOFF_BASE, BASE_URL, CLIENT_ID, IDP_HOST, MAX_RETRIES, REDIRECT_URI, REQUEST_TIMEOUT, SITES_PATH

_LOGGER = logging.getLogger(__name__)


class AuthError(Exception):
    """Bad credentials / login refused / login flow not supported."""


class ConnectionFailed(Exception):
    """Network / server error after retries."""


class SessionExpired(Exception):
    """Internal: session cookie no longer valid."""


def _raise_if_unavailable(status: int, where: str) -> None:
    """Server errors and rate limiting are temporary: never treat them as bad credentials."""
    if status == 429 or status >= 500:
        raise ConnectionFailed(f"{where}: HTTP {status}")


def _find_login_csrf(html: str) -> str | None:
    """CSRF token from the form that contains the password field (the /login form)."""
    for form in re.findall(r"<form\b.*?</form>", html, re.S | re.I):
        if re.search(r'name=["\']password["\']', form, re.I):
            m = re.search(r'<input[^>]*name=["\']csrf["\'][^>]*value=["\']([^"\']+)', form, re.I) or re.search(
                r'<input[^>]*value=["\']([^"\']+)["\'][^>]*name=["\']csrf["\']', form, re.I)
            return m.group(1) if m else None
    return None


class SolarEdgePortalClient:
    def __init__(self, session: aiohttp.ClientSession, username: str, password: str) -> None:
        # `session` should have its own cookie jar. The password is never logged.
        self._session = session
        self._username = username
        self._password = password
        self._logged_in = False
        self._refresh_token: str | None = None
        self._lock = asyncio.Lock()

    async def async_login(self) -> None:
        """Log in the way the browser does (OIDC authorization code + PKCE on login.solaredge.com).

        1. GET  /login?...code_challenge       -> HTML form (csrf token + cookies)
        2. POST /login (csrf, username, password) -> 302 to redirect_uri?code=...
        3. POST /oauth2/token (code + code_verifier) -> id/access/refresh tokens
        4. POST monitoring /services/auth/token  -> portal session cookies
        If a refresh_token is available it is tried first (the password is not sent again).
        """
        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
        try:
            tokens = await self._refresh(timeout) if self._refresh_token else None
            if tokens is None:
                tokens = await self._full_login(timeout)
            async with self._session.post(
                f"{BASE_URL}/services/auth/token?legacy=false",
                json={
                    "id_token": tokens.get("id_token"),
                    "access_token": tokens.get("access_token"),
                    "refresh_token": tokens.get("refresh_token", self._refresh_token),
                    "expires_in": tokens.get("expires_in"),
                    "token_type": tokens.get("token_type"),
                },
                timeout=timeout,
            ) as resp:
                await resp.read()
                _raise_if_unavailable(resp.status, "/services/auth/token")
                if resp.status in (401, 403):
                    raise AuthError(f"Portal rejected the tokens (HTTP {resp.status})")
                if resp.status >= 400:
                    raise AuthError(f"Unexpected response from /services/auth/token: HTTP {resp.status}")
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise ConnectionFailed(f"Login request failed: {type(err).__name__}") from err
        self._logged_in = True
        _LOGGER.debug("Logged in to the SolarEdge portal")

    async def _refresh(self, timeout: aiohttp.ClientTimeout) -> dict[str, Any] | None:
        async with self._session.post(
            f"https://{IDP_HOST}/oauth2/token",
            data={"grant_type": "refresh_token", "client_id": CLIENT_ID, "refresh_token": self._refresh_token},
            timeout=timeout,
        ) as resp:
            _raise_if_unavailable(resp.status, "token refresh")  # keep the refresh token
            if resp.status != 200:
                self._refresh_token = None
                return None
            data = await resp.json(content_type=None)
            return data if isinstance(data, dict) and data.get("access_token") else None

    async def _full_login(self, timeout: aiohttp.ClientTimeout) -> dict[str, Any]:
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        params = {
            "lang": "en", "response_type": "code", "client_id": CLIENT_ID, "scope": "email openid",
            "redirect_uri": REDIRECT_URI, "code_challenge_method": "S256", "code_challenge": challenge,
        }
        login_url = f"https://{IDP_HOST}/login"
        # A leftover identity-provider session would show "you are still signed in" instead of the form
        self._session.cookie_jar.clear_domain(IDP_HOST)
        async with self._session.get(login_url, params=params, timeout=timeout) as resp:
            _raise_if_unavailable(resp.status, "login form")
            html = await resp.text()
        csrf = _find_login_csrf(html)
        if csrf is None:
            raise AuthError("Portal format changed: login form (csrf token) not found")
        async with self._session.post(
            login_url,
            params=params,
            data={"csrf": csrf, "username": self._username, "password": self._password,
                  "cognitoAsfData": ""},
            allow_redirects=False,
            timeout=timeout,
        ) as resp:
            location = resp.headers.get("Location", "")
            status = resp.status
            await resp.read()
        _raise_if_unavailable(status, "login")
        code =parse_qs(urlparse(location).query).get("code", [None])[0] if status in (301, 302, 303) else None
        if not code:
            # 200/400 with the form again = wrong login/password (or CAPTCHA / forced password change / MFA)
            raise AuthError(f"Login rejected (HTTP {status}); check credentials or whether the account requires CAPTCHA/MFA")
        async with self._session.post(
            f"https://{IDP_HOST}/oauth2/token",
            data={"grant_type": "authorization_code", "client_id": CLIENT_ID, "redirect_uri": REDIRECT_URI,
                  "code": code, "code_verifier": verifier},
            timeout=timeout,
        ) as resp:
            _raise_if_unavailable(resp.status, "token exchange")
            if resp.status != 200:
                raise AuthError(f"Token exchange failed (HTTP {resp.status})")
            tokens = await resp.json(content_type=None)
        if not isinstance(tokens, dict) or not tokens.get("access_token"):
            raise AuthError("Portal format changed: /oauth2/token response has no access_token")
        self._refresh_token = tokens.get("refresh_token")
        return tokens

    async def _get_json(self, path: str, json_body: Any = None) -> Any:
        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
        try:
            async with self._session.request(
                "POST" if json_body is not None else "GET",
                BASE_URL + path,
                json=json_body,
                headers={"Accept": "application/json"},
                allow_redirects=False,
                timeout=timeout,
            ) as resp:
                if resp.status in (401, 403) or (
                    resp.status in (301, 302, 303)
                    and any(w in resp.headers.get("Location", "").lower() for w in ("login", "auth"))
                ):
                    raise SessionExpired
                _raise_if_unavailable(resp.status, path.split("?")[0])
                if resp.status != 200:
                    _LOGGER.warning("Portal format or URL changed? %s -> HTTP %s", path.split("?")[0], resp.status)
                    return None
                try:
                    return await resp.json(content_type=None)
                except (ValueError, aiohttp.ContentTypeError):
                    _LOGGER.warning("Portal format changed: %s did not return JSON", path.split("?")[0])
                    return None
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise ConnectionFailed(f"{type(err).__name__} on {path.split('?')[0]}") from err

    async def async_get(self, path: str, json_body: Any = None) -> Any:
        """GET JSON with re-login on expiry and exponential backoff on errors."""
        last: Exception | None = None
        relogged = False
        for attempt in range(MAX_RETRIES):
            try:
                async with self._lock:
                    if not self._logged_in:
                        await self.async_login()
                        self._logged_in = True
                return await self._get_json(path, json_body)
            except SessionExpired:
                if relogged:
                    raise AuthError("Session expires immediately after login") from None
                relogged = True
                self._logged_in = False
                last = ConnectionFailed("session expired")
            except ConnectionFailed as err:
                last = err
                if attempt + 1 < MAX_RETRIES:  # no point in waiting after the last attempt
                    await asyncio.sleep(BACKOFF_BASE ** (attempt + 1))
        raise ConnectionFailed(str(last))

    async def async_list_sites(self) -> list[dict[str, str]]:
        """Sites available to the account (POST /services/sitelist/searchSites with an empty filter)."""
        from .parser import ParseError, parse_sites  # noqa: PLC0415

        raw = await self.async_get(SITES_PATH, {})
        try:
            return parse_sites(raw)
        except ParseError as err:
            _LOGGER.warning("%s", err)
            return []
