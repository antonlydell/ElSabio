# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The config models of the login."""

# Standard library
from datetime import timedelta
from enum import StrEnum
from typing import Any
from urllib.parse import urlsplit

# Third party
from pydantic import field_validator

# Local
from elsabio.config.core import BaseConfigModel


class UserRegistration(StrEnum):
    r"""The ways to register a new user.

    Members
    -------
    PENDING
        The first login of an unknown person creates a user with the Pending role.

    INVITATION
        An unknown person needs an invitation from an Admin.
    """

    PENDING = 'pending'
    INVITATION = 'invitation'


class LoginConfig(BaseConfigModel):
    r"""The configuration of the login.

    A duration has the format "08:00:00" or "PT8H" and must be longer than zero.

    Parameters
    ----------
    user_registration : elsabio.config.UserRegistration, default elsabio.config.UserRegistration.PENDING
        The way to register a new user.

    allowed_issuers : tuple[str, ...], default ()
        The issuers of the identity providers that the installation allows.
        An issuer must be exactly equal to the `iss` claim of the identity provider.
        No login is allowed if it is empty.

    max_session_age : datetime.timedelta, default 8 hours
        The longest time from a login until the user must log in again.

    invitation_validity : datetime.timedelta, default 48 hours
        The time from the creation of an invitation until it expires.

    base_url : str or None, default None
        The URL of the web app, which starts with "http://" or "https://".
        A trailing slash is removed. None means that the URL is not known.

    Notes
    -----
    A duration as a bare number is rejected. It would mean seconds,
    which is easy to confuse with hours.
    """

    user_registration: UserRegistration = UserRegistration.PENDING
    allowed_issuers: tuple[str, ...] = ()
    max_session_age: timedelta = timedelta(hours=8)
    invitation_validity: timedelta = timedelta(hours=48)
    base_url: str | None = None

    @field_validator('max_session_age', 'invitation_validity', mode='before')
    @classmethod
    def reject_bare_number(cls, v: Any) -> Any:
        r"""Reject a duration that is a number without a unit."""

        if isinstance(v, int | float):  # A bool is also an int.
            raise ValueError(f'Invalid duration: {v}. Use the format "08:00:00" or "PT8H".')

        return v

    @field_validator('max_session_age', 'invitation_validity')
    @classmethod
    def validate_duration(cls, v: timedelta) -> timedelta:
        r"""Validate that a duration is longer than zero."""

        if v <= timedelta(0):
            raise ValueError(f'The duration must be longer than zero, got "{v}".')

        return v

    @field_validator('base_url')
    @classmethod
    def validate_base_url(cls, v: str | None) -> str | None:
        r"""Validate the URL of the web app and remove a trailing slash."""

        if v is None:
            return v

        # The scheme is read from the text itself, because `urlsplit` ignores some characters.
        if not v.startswith(('http://', 'https://')) or not urlsplit(v).hostname:
            raise ValueError(
                f'Invalid URL: "{v}". It must start with "http://" or "https://" '
                'and have a host name.'
            )

        return v.rstrip('/')
