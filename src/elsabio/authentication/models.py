# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The models of the authentication."""

# Standard library
from datetime import datetime
from enum import StrEnum

# Local
from elsabio.models.core import BaseModel

# The code of the result when the claims cannot identify a login.
# It is not a `LoginErrorCode`, because a login without these claims cannot have a record.
INVALID_CLAIMS = 'invalid_claims'


class LoginErrorCode(StrEnum):
    r"""The reasons to reject a login.

    Members
    -------
    ISSUER_NOT_ALLOWED
        The installation does not allow the issuer of the login.

    USER_DISABLED
        The user is disabled.

    USER_TYPE_NOT_ALLOWED
        The user is not a human.

    NO_INVITATION
        The identity is unknown and the installation accepts only invited users.

    INVITATION_EXPIRED
        The invitation has expired.

    INVITATION_USED
        The invitation is already used.

    SESSION_TOO_OLD
        The login is older than the maximum session age.
    """

    ISSUER_NOT_ALLOWED = 'issuer_not_allowed'
    USER_DISABLED = 'user_disabled'
    USER_TYPE_NOT_ALLOWED = 'user_type_not_allowed'
    NO_INVITATION = 'no_invitation'
    INVITATION_EXPIRED = 'invitation_expired'
    INVITATION_USED = 'invitation_used'
    SESSION_TOO_OLD = 'session_too_old'


class Device(StrEnum):
    r"""The kinds of device that a person logs in from.

    Members
    -------
    DESKTOP
        A desktop computer, or a device that identifies itself as one.

    MOBILE
        A mobile device.

    UNKNOWN
        The browser sent no user agent.
    """

    DESKTOP = 'desktop'
    MOBILE = 'mobile'
    UNKNOWN = 'unknown'


class Login(BaseModel):
    r"""The values of one login from the identity provider and the browser.

    Attributes
    ----------
    issuer : str
        The issuer of the identity.

    subject : str
        The subject of the identity.

    logged_in_at : datetime.datetime
        The timestamp of the login (UTC).

    provider_name : str
        The name of the identity provider.

    device : elsabio.authentication.Device
        The kind of device that the person logged in from.

    user_agent : str or None, default None
        The user agent of the browser. None if it is missing or blank.

    preferred_username : str or None, default None
        The username at the identity provider. None if the claim is
        missing or not usable, for example too long.

    email : str or None, default None
        The email address at the identity provider. None if the claim is
        missing or not usable, for example too long.

    name : str or None, default None
        The name of the person at the identity provider. None if the claim is
        missing, blank or not valid text.
    """

    issuer: str
    subject: str
    logged_in_at: datetime
    provider_name: str
    device: Device
    user_agent: str | None = None
    preferred_username: str | None = None
    email: str | None = None
    name: str | None = None
