# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Read the values of a login from the claims and the user agent."""

# Standard library
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

# Local
from elsabio.authentication.models import Device, Login

# The lengths of the columns that hold the values.
MAX_LENGTH_KEY = 255  # The issuer and the subject.
MAX_LENGTH_PROVIDER_NAME = 150
MAX_LENGTH_CLAIM = 320  # The name, the preferred username and the email.
MAX_LENGTH_USER_AGENT = 512


def _get_str(claims: Mapping[str, Any], name: str) -> str | None:
    r"""Get a claim exactly as given, or None if it is missing, blank or not valid text."""

    value = claims.get(name)

    if not isinstance(value, str) or not value.strip():
        return None

    try:
        value.encode()  # JSON can hold a lone surrogate, which a database cannot store.
    except UnicodeEncodeError:
        return None

    return value


def _get_key(claims: Mapping[str, Any], name: str) -> str | None:
    r"""Get a claim that identifies a person exactly as given, or None if it is not usable."""

    value = _get_str(claims, name)

    return None if value is None or len(value) > MAX_LENGTH_KEY else value


def _get_uncut_claim(claims: Mapping[str, Any], name: str) -> str | None:
    r"""Get a claim that has no meaning when it is cut, or None if it is missing or too long."""

    value = (_get_str(claims, name) or '').strip()

    return value if 0 < len(value) <= MAX_LENGTH_CLAIM else None


def _get_timestamp(claims: Mapping[str, Any], name: str) -> datetime | None:
    r"""Get a claim with a Unix timestamp, or None if it is not usable."""

    value = claims.get(name)

    if isinstance(value, bool) or not isinstance(value, int | float):
        return None

    try:
        return datetime.fromtimestamp(value, tz=UTC)
    except (OverflowError, ValueError, OSError):
        return None


def _parse_user_agent(user_agent: str | None) -> tuple[Device, str | None]:
    r"""Get the kind of device and the user agent as text that the database can store."""

    if user_agent is None or not user_agent.strip():
        return Device.UNKNOWN, None

    device = Device.MOBILE if 'mobi' in user_agent.lower() else Device.DESKTOP

    # A database cannot store a lone surrogate.
    return device, user_agent[:MAX_LENGTH_USER_AGENT].encode(errors='replace').decode()


def parse_login(
    *, claims: Mapping[str, Any], provider_name: str, user_agent: str | None
) -> Login | None:
    r"""Read the values of a login from the claims and the user agent.

    A `name` that is too long is cut. A `preferred_username` or an `email` that
    is too long counts as missing, because a part of it can belong to another person.

    Parameters
    ----------
    claims : Mapping[str, Any]
        The claims that the identity provider gave.

    provider_name : str
        The name of the identity provider. A name that is too long is cut.

    user_agent : str or None
        The user agent of the browser. A user agent that is too long is cut.
        None if it is not known.

    Returns
    -------
    elsabio.authentication.models.Login or None
        The values of the login. None if the claim `iss`, `sub` or `iat` is not usable.
        A claim is not usable if it is missing, blank, too long or of the wrong type.

    Examples
    --------
    >>> claims = {'iss': 'https://idp.example.com', 'sub': '42', 'iat': 0, 'name': ' Ada '}
    >>> login = parse_login(claims=claims, provider_name='keycloak', user_agent=None)
    >>> login.name, login.email
    ('Ada', None)

    >>> claims = {'iss': 'https://idp.example.com'}
    >>> parse_login(claims=claims, provider_name='keycloak', user_agent=None) is None
    True
    """

    issuer = _get_key(claims, 'iss')
    subject = _get_key(claims, 'sub')
    logged_in_at = _get_timestamp(claims, 'iat')

    if issuer is None or subject is None or logged_in_at is None:
        return None

    name = (_get_str(claims, 'name') or '').strip()
    device, stored_user_agent = _parse_user_agent(user_agent)

    return Login(
        issuer=issuer,
        subject=subject,
        logged_in_at=logged_in_at,
        provider_name=provider_name[:MAX_LENGTH_PROVIDER_NAME],
        device=device,
        user_agent=stored_user_agent,
        preferred_username=_get_uncut_claim(claims, 'preferred_username'),
        email=_get_uncut_claim(claims, 'email'),
        name=name[:MAX_LENGTH_CLAIM] or None,
    )
