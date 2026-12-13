"""Reading a person's profile from Clerk's Backend API.

A session token carries a user id, not a name or an email address. The first
time this app sees an id it reads the profile once with the secret key and
keeps a local copy, so pages can greet the person without calling Clerk on
every request.
"""
import json
import os
import ssl
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import certifi


class ClerkProfileError(Exception):
    """The person's profile could not be read from Clerk."""


def fetch_profile(clerk_user_id):
    secret_key = os.getenv("CLERK_SECRET_KEY", "").strip()
    if not secret_key:
        raise ClerkProfileError("CLERK_SECRET_KEY is missing from the .env file.")

    request = Request(
        f"https://api.clerk.com/v1/users/{quote(clerk_user_id, safe='')}",
        headers={"Authorization": f"Bearer {secret_key}", "Accept": "application/json",
                 "User-Agent": "Wayfinder/1.0 (+https://planmytrip.dpdns.org)"},
    )
    try:
        with urlopen(
            request, timeout=5, context=ssl.create_default_context(cafile=certifi.where())
        ) as response:
            profile = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Clerk answered and refused: wrong or mismatched secret key (401),
        # unknown user in this instance (404), and so on. Keep the status and
        # Clerk's own error code so the log says which, instead of hiding it
        # behind a generic "could not reach".
        detail = ""
        try:
            errors = json.loads(exc.read().decode("utf-8")).get("errors") or []
            if errors:
                detail = f" ({errors[0].get('code', 'unknown')}: {errors[0].get('message', '')})"
        except (OSError, ValueError, AttributeError):
            pass
        raise ClerkProfileError(
            f"Clerk refused the profile request with HTTP {exc.code}{detail}."
        ) from exc
    except OSError as exc:
        raise ClerkProfileError("Could not reach Clerk to read the account.") from exc
    except ValueError as exc:
        raise ClerkProfileError("Clerk returned an unreadable account record.") from exc

    emails = profile.get("email_addresses") or []
    primary = next(
        (email for email in emails if email.get("id") == profile.get("primary_email_address_id")),
        emails[0] if emails else {},
    )
    email = primary.get("email_address") or ""
    name = " ".join(
        part for part in (profile.get("first_name"), profile.get("last_name")) if part
    ).strip() or profile.get("username") or (email.split("@")[0] if email else "Traveler")
    return {"email": email, "name": name}
