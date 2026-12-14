"""Clerk session-token verification.

The browser signs in with Clerk and sends the short-lived session token on
every API call. This module checks that token before any route trusts it:
the algorithm, the signature against the instance's published keys, the
issuer, the expiry, and the origin it was minted for. Nothing here trusts a
value the browser could have written by itself.
"""
import base64
import json
import os
import ssl
import threading
import time
from dataclasses import dataclass
from urllib.request import Request, urlopen

import certifi
import jwt

#: The only signature algorithm a Clerk session token uses. A token that asks
#: to be read as anything else is refused before it is interpreted.
ALLOWED_ALGORITHMS = ["RS256"]

#: How far this server's clock may be from Clerk's, in seconds.
LEEWAY_SECONDS = 5

#: How long a fetched key set is reused before it is fetched again.
JWKS_LIFETIME_SECONDS = 300


class ClerkAuthError(Exception):
    """The request did not carry a valid Clerk session token."""


@dataclass(frozen=True)
class ClerkSettings:
    publishable_key: str
    secret_key: str
    frontend_api_url: str
    issuer: str
    allowed_origins: tuple

    @property
    def frontend_api_host(self):
        return self.frontend_api_url.split("://", 1)[-1].rstrip("/")


def frontend_api_from_publishable_key(publishable_key):
    """The instance's Frontend API host is encoded in the publishable key.

    A key looks like ``pk_test_<base64 of the host>``; decoding that part is
    how Clerk's own browser bundle finds the instance, so the same trick keeps
    this app to one configured value.
    """
    try:
        encoded = publishable_key.split("_")[2]
        decoded = base64.b64decode(encoded + "=" * (-len(encoded) % 4)).decode("utf-8")
    except (IndexError, ValueError, UnicodeDecodeError) as exc:
        raise ClerkAuthError("CLERK_PUBLISHABLE_KEY is not a valid Clerk key.") from exc
    host = decoded.rstrip("$").strip()
    if not host:
        raise ClerkAuthError("CLERK_PUBLISHABLE_KEY is not a valid Clerk key.")
    return f"https://{host}"


def clerk_settings():
    """The Clerk configuration this process was started with."""
    publishable_key = os.getenv("CLERK_PUBLISHABLE_KEY", "").strip()
    secret_key = os.getenv("CLERK_SECRET_KEY", "").strip()
    configured_url = os.getenv("CLERK_FRONTEND_API_URL", "").strip().rstrip("/")

    if not publishable_key and not configured_url:
        raise ClerkAuthError(
            "CLERK_PUBLISHABLE_KEY is missing. Add it to the .env file."
        )
    if configured_url and not configured_url.startswith("https://"):
        configured_url = f"https://{configured_url.split('://', 1)[-1]}"

    frontend_api_url = configured_url or frontend_api_from_publishable_key(publishable_key)
    origins = tuple(
        origin.strip().rstrip("/")
        for origin in os.getenv("CLERK_ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    )
    issuer = os.getenv("CLERK_ISSUER", "").strip().rstrip("/") or frontend_api_url
    return ClerkSettings(publishable_key, secret_key, frontend_api_url, issuer, origins)


def _ssl_context():
    # certifi keeps HTTPS verification working on machines whose own
    # certificate store Python cannot find; verification stays on.
    return ssl.create_default_context(cafile=certifi.where())


_lock = threading.Lock()
_keys_by_host = {}
_fetched_at_by_host = {}
_refresh_attempt_at_by_host = {}

#: An unknown key id may force one fresh fetch, but at most this often, so a
#: flood of junk tokens cannot amplify into Clerk or stall real sign-ins.
JWKS_REFRESH_MIN_INTERVAL_SECONDS = 60


def _fetch_keys(host):
    request = Request(
        f"https://{host}/.well-known/jwks.json",
        headers={"Accept": "application/json"},
    )
    with urlopen(request, timeout=15, context=_ssl_context()) as response:
        document = json.loads(response.read().decode("utf-8"))
    entries = document.get("keys")
    if not isinstance(entries, list):
        raise ValueError("the key set has no keys in it")
    keys = {}
    for entry in entries:
        kid = entry.get("kid")
        if not kid:
            continue
        try:
            keys[kid] = jwt.PyJWK(entry, algorithm="RS256").key
        except jwt.PyJWTError:
            continue
    if not keys:
        raise ValueError("the key set has no usable keys")
    return keys


def _signing_keys(host, refresh=False):
    """The instance's public keys, fetched once and kept for a few minutes.

    When Clerk cannot be reached, the last set that was fetched is used: a
    brief outage should not sign everybody out, and a token signed with a key
    this cache has never seen is still refused below.
    """
    now = time.monotonic()
    with _lock:
        cached = _keys_by_host.get(host)
        fresh = now - _fetched_at_by_host.get(host, 0) < JWKS_LIFETIME_SECONDS
        if cached and not refresh and fresh:
            return cached
        if cached and refresh and now - _refresh_attempt_at_by_host.get(host, 0) < JWKS_REFRESH_MIN_INTERVAL_SECONDS:
            return cached
        _refresh_attempt_at_by_host[host] = now
    # Fetch outside the lock so a slow Clerk response cannot serialise every
    # other sign-in behind it.
    try:
        keys = _fetch_keys(host)
    except (OSError, ValueError) as exc:
        if cached:
            return cached
        raise ClerkAuthError("Could not reach Clerk to check your session.") from exc
    with _lock:
        _keys_by_host[host] = keys
        _fetched_at_by_host[host] = time.monotonic()
    return keys


def _signing_key(host, kid):
    keys = _signing_keys(host)
    if kid in keys:
        return keys[kid]
    # Clerk rotates its keys; one unseen identifier is worth a fresh fetch.
    keys = _signing_keys(host, refresh=True)
    if kid in keys:
        return keys[kid]
    raise ClerkAuthError("Your session token is not recognised. Please sign in again.")


def verify_token(token):
    """The claims of a valid Clerk session token, or a ClerkAuthError."""
    if not token:
        raise ClerkAuthError("Please sign in to continue.")
    settings = clerk_settings()

    try:
        header = jwt.get_unverified_header(token)
    except (jwt.InvalidTokenError, RecursionError, ValueError) as exc:
        raise ClerkAuthError("Your session token could not be read. Please sign in again.") from exc
    if header.get("alg") not in ALLOWED_ALGORITHMS:
        raise ClerkAuthError("Your session token is not signed the way this app expects.")

    key = _signing_key(settings.frontend_api_host, header.get("kid"))
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=ALLOWED_ALGORITHMS,
            issuer=settings.issuer,
            leeway=LEEWAY_SECONDS,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise ClerkAuthError("Your session has expired. Please sign in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise ClerkAuthError("Your session token is not valid for this app. Please sign in again.") from exc

    if not str(claims.get("sub") or "").strip():
        raise ClerkAuthError("Your session token names no account. Please sign in again.")

    # `azp` records the site that asked Clerk for the token. Checking it keeps
    # a token minted for another application on the same instance out.
    if claims.get("azp") and claims.get("azp") not in settings.allowed_origins:
        raise ClerkAuthError("That session was signed in on another site. Please sign in here.")
    return claims
