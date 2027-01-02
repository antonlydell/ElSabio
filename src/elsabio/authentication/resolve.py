# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The functions that decide which user logged in."""

# Standard library
import logging
from collections.abc import Mapping
from datetime import datetime
from typing import Any
from uuid import uuid4

# Local
from elsabio.authentication.login import parse_login
from elsabio.authentication.models import INVALID_CLAIMS, Login, LoginErrorCode
from elsabio.config import LoginConfig, UserRegistration
from elsabio.core import OperationResult
from elsabio.database import (
    IntegrityError,
    Session,
    SQLAlchemyError,
    commit,
    failed_result,
)
from elsabio.database.crud import (
    load_external_identity,
    load_role_by_name,
    load_web_login,
    lock_external_identity,
)
from elsabio.database.models import ExternalIdentity, WebLogin
from elsabio.database.models import User as UserTable
from elsabio.datetime import get_current_timestamp
from elsabio.models import RoleName, User, UserType

logger = logging.getLogger(__name__)

REGISTRATION_ERROR_MSG = 'Error creating the user!'
RECORD_ERROR_MSG = 'Error saving the record of the login!'


# The messages to the user. They must not tell anything about the installation or the person.
REJECTION_MESSAGES = {
    LoginErrorCode.ISSUER_NOT_ALLOWED: 'Your identity provider is not allowed in ElSabio.',
    LoginErrorCode.SESSION_TOO_OLD: 'Your session is too old. Log in again.',
    LoginErrorCode.NO_INVITATION: 'You need an invitation from an Admin to use ElSabio.',
    LoginErrorCode.USER_DISABLED: 'Your user is disabled. Contact an Admin.',
    LoginErrorCode.USER_TYPE_NOT_ALLOWED: 'Only a person can log in to ElSabio.',
}


def _make_rejection(code: LoginErrorCode, detail: str) -> OperationResult:
    r"""Make the result of a rejected login. The detail must not have personal data."""

    short_msg = REJECTION_MESSAGES[code]

    return OperationResult(
        ok=False, short_msg=short_msg, long_msg=f'{short_msg} {detail}', code=code.value
    )


def _check_login(
    login: Login, identity: ExternalIdentity | None, config: LoginConfig, now: datetime
) -> OperationResult:
    r"""Check a login against the login policy. A failed result means that it is rejected."""

    if login.issuer not in config.allowed_issuers:
        return _make_rejection(
            LoginErrorCode.ISSUER_NOT_ALLOWED,
            f'The issuer "{login.issuer}" is not in allowed_issuers.',
        )

    if (age := now - login.logged_in_at) > config.max_session_age:
        return _make_rejection(
            LoginErrorCode.SESSION_TOO_OLD,
            f'The age is {age} and max_session_age is {config.max_session_age}.',
        )

    if identity is None and config.user_registration == UserRegistration.INVITATION:
        return _make_rejection(LoginErrorCode.NO_INVITATION, 'The identity is unknown.')

    return OperationResult(ok=True)


def _check_user(user: UserTable) -> OperationResult:
    r"""Check that a user may log in. A failed result means that the user is rejected."""

    if user.disabled_at is not None:
        return _make_rejection(
            LoginErrorCode.USER_DISABLED,
            f'The user was disabled at {user.disabled_at.isoformat()}.',
        )

    if user.user_type != UserType.HUMAN:
        return _make_rejection(
            LoginErrorCode.USER_TYPE_NOT_ALLOWED, f'The user type is "{user.user_type}".'
        )

    return OperationResult(ok=True)


def _get_displayname(login: Login, current: str | None = None) -> str | None:
    r"""Get the display name of a user after a login. Only a name replaces the current one."""

    return login.name or current or login.preferred_username or login.email


def _register_user(
    session: Session, login: Login
) -> tuple[ExternalIdentity | None, OperationResult]:
    r"""Create a Pending user with the external identity of its first login.

    Parameters
    ----------
    session : elsabio.db.Session
        An active database session.

    login : elsabio.authentication.models.Login
        The first login of the person.

    Returns
    -------
    identity : elsabio.database.models.ExternalIdentity or None
        The external identity with its user. If another session has created the identity at
        the same time, that identity is returned. None if the user could not be created.

    result : elsabio.core.OperationResult
        The result of creating the user.
    """

    # On SQLite, a read inside the savepoint holds a lock that makes
    # the insert of a second session fail with "database is locked".
    role, result = load_role_by_name(session=session, name=RoleName.PENDING)

    if not result.ok:
        return None, result

    if role is None:
        long_msg = (
            f'{REGISTRATION_ERROR_MSG} The role "{RoleName.PENDING}" does not exist. '
            'Initialize the database with the command "elsabio-web --page init".'
        )
        logger.error(long_msg)

        return None, OperationResult(ok=False, short_msg=REGISTRATION_ERROR_MSG, long_msg=long_msg)

    user_id = uuid4()  # The user is the creator of its own rows.
    identity = ExternalIdentity(
        issuer=login.issuer,
        subject=login.subject,
        provider_name=login.provider_name,
        preferred_username=login.preferred_username,
        email=login.email,
        name=login.name,
        last_logged_in_at=login.logged_in_at,
        created_by=user_id,
    )
    user = UserTable(
        user_id=user_id,
        user_type=UserType.HUMAN.value,
        displayname=_get_displayname(login),
        role=role,
        custom_roles={},  # An unset relationship is loaded with a query when it is read.
        external_identities=[identity],
        created_by=user_id,
    )

    try:
        with session.begin_nested():
            session.add(user)
    except IntegrityError as e:
        existing_identity, result = load_external_identity(
            session=session, issuer=login.issuer, subject=login.subject
        )

        if result.ok and existing_identity is None:
            result = failed_result(error=e, error_msg=REGISTRATION_ERROR_MSG)
        elif result.ok:
            logger.info('Another session created the external identity at the same time.')

        return existing_identity, result
    except SQLAlchemyError as e:
        return None, failed_result(error=e, error_msg=REGISTRATION_ERROR_MSG)

    return identity, OperationResult(ok=True)


def _update_from_login(
    session: Session, identity: ExternalIdentity, login: Login
) -> OperationResult:
    r"""Update an external identity and the display name of its user from an accepted login.

    A missing claim deletes no value. A login that is older than the last one changes nothing.
    """

    is_locked, result = lock_external_identity(
        session=session,
        external_identity_id=identity.external_identity_id,
        logged_in_at=login.logged_in_at,
    )

    if not is_locked:
        return result

    # Another session can have changed the values before the lock. An old value
    # in the model would hide that the value in the database must be updated.
    _, result = load_external_identity(session=session, issuer=login.issuer, subject=login.subject)

    if not result.ok:
        return result

    user = identity.user
    identity.last_logged_in_at = login.logged_in_at
    identity.provider_name = login.provider_name
    identity.preferred_username = login.preferred_username or identity.preferred_username
    identity.email = login.email or identity.email
    identity.name = login.name or identity.name
    user.displayname = _get_displayname(login, current=user.displayname)

    for model in (identity, user):
        if session.is_modified(model):
            model.updated_by = user.user_id

    return result


def _record_login(
    session: Session,
    login: Login,
    identity: ExternalIdentity | None,
    outcome: OperationResult,
) -> OperationResult:
    r"""Add the record of a login if it has none. The first record of a login is never changed."""

    web_login, result = load_web_login(
        session=session,
        issuer=login.issuer,
        subject=login.subject,
        logged_in_at=login.logged_in_at,
    )

    if not result.ok or web_login is not None:
        return result

    web_login = WebLogin(
        user_id=None if identity is None else identity.user_id,
        external_identity_id=None if identity is None else identity.external_identity_id,
        issuer=login.issuer,
        subject=login.subject,
        provider_name=login.provider_name,
        logged_in_at=login.logged_in_at,
        success=outcome.ok,
        error_code=outcome.code,
        reason=outcome.long_msg or None,
        user_agent=login.user_agent,
        device=login.device.value,
    )

    # The savepoint keeps the updates of the user when another session has written the record.
    try:
        with session.begin_nested():
            session.add(web_login)
    except IntegrityError as e:
        web_login, result = load_web_login(
            session=session,
            issuer=login.issuer,
            subject=login.subject,
            logged_in_at=login.logged_in_at,
        )

        if result.ok and web_login is None:
            result = failed_result(error=e, error_msg=RECORD_ERROR_MSG)
        elif result.ok:
            logger.info('Another session wrote the record of the login at the same time.')

        return result
    except SQLAlchemyError as e:
        return failed_result(error=e, error_msg=RECORD_ERROR_MSG)

    return OperationResult(ok=True)


def _reject_login(
    session: Session,
    login: Login,
    identity: ExternalIdentity | None,
    rejection: OperationResult,
) -> tuple[None, OperationResult]:
    r"""Log and record a rejected login and commit the session.

    The rejection is returned also when the record cannot be saved.
    """

    logger.warning('Rejected a login with the code "%s": %s', rejection.code, rejection.long_msg)

    result = _record_login(
        session=session,
        login=login,
        identity=identity,
        outcome=rejection,
    )

    if result.ok:
        commit(session=session, error_msg='Error saving the login!')

    return None, rejection


def _accept_login(
    session: Session, login: Login, identity: ExternalIdentity
) -> tuple[User | None, OperationResult]:
    r"""Update the user from an accepted login, record the login and commit the session.

    Parameters
    ----------
    session : elsabio.db.Session
        An active database session.

    login : elsabio.authentication.models.Login
        The accepted login.

    identity : elsabio.database.models.ExternalIdentity
        The external identity of the login with its user.

    Returns
    -------
    user : elsabio.models.User or None
        The user that logged in. None if the login could not be saved.

    result : elsabio.core.OperationResult
        The result of saving the login.
    """

    result = _update_from_login(session=session, identity=identity, login=login)

    if not result.ok:
        return None, result

    # Made before the commit, because a rollback expires the values of the table model.
    user = User.model_validate(identity.user)
    result = _record_login(
        session=session, login=login, identity=identity, outcome=OperationResult(ok=True)
    )

    if result.ok:
        result = commit(session=session, error_msg='Error saving the login!')

    return (user if result.ok else None), result


def _decide_login(
    session: Session, login: Login, config: LoginConfig, now: datetime
) -> tuple[User | None, OperationResult]:
    r"""Decide if a login is accepted and save the outcome.

    Parameters
    ----------
    session : elsabio.db.Session
        An active database session.

    login : elsabio.authentication.models.Login
        The login to decide on.

    config : elsabio.config.LoginConfig
        The login policy of the installation.

    now : datetime.datetime
        The current timestamp with a timezone.

    Returns
    -------
    user : elsabio.models.User or None
        The user that logged in. None if the login is rejected or failed.

    result : elsabio.core.OperationResult
        The result of the login.
    """

    # The identity is loaded before the checks, so that a rejected login is recorded with its user.
    identity, result = load_external_identity(
        session=session, issuer=login.issuer, subject=login.subject
    )

    if not result.ok:
        return None, result

    result = _check_login(login=login, identity=identity, config=config, now=now)

    if not result.ok:
        return _reject_login(session=session, login=login, identity=identity, rejection=result)

    if identity is None:
        identity, result = _register_user(session=session, login=login)

    if identity is None:
        return None, result

    result = _check_user(identity.user)

    if not result.ok:
        return _reject_login(session=session, login=login, identity=identity, rejection=result)

    return _accept_login(session=session, login=login, identity=identity)


def resolve_login(
    *,
    session: Session,
    claims: Mapping[str, Any],
    provider_name: str,
    user_agent: str | None,
    config: LoginConfig,
    now: datetime | None = None,
) -> tuple[User | None, OperationResult]:
    r"""Decide which user logged in, or why the login is rejected.

    An unknown person gets a user with the Pending role, unless the config requires an
    invitation. An accepted login updates the external identity and the display name of the
    user from the claims. The function writes one record for each login and commits the session.

    Parameters
    ----------
    session : elsabio.db.Session
        An active database session. It is rolled back on a technical failure.

    claims : Mapping[str, Any]
        The claims that the identity provider gave. The claims `iss`, `sub` and `iat`
        are required. The claims `name`, `preferred_username` and `email` are optional.

    provider_name : str
        The name of the identity provider.

    user_agent : str or None
        The user agent of the browser. None if it is not known.

    config : elsabio.config.LoginConfig
        The login policy of the installation.

    now : datetime.datetime or None, default None
        The current timestamp with a timezone. None means the current time.

    Returns
    -------
    user : elsabio.models.User or None
        The user that logged in. None if the login is rejected or failed.

    result : elsabio.core.OperationResult
        The result of the login. The code of a rejected login is a value of
        :class:`elsabio.authentication.LoginErrorCode`. A login with unusable claims has the
        code :data:`elsabio.authentication.INVALID_CLAIMS`. Any other code is a technical failure.

    Notes
    -----
    A login is one event with one `iat`. When the same login is resolved again, the first
    record stays, also when the outcome is different. A login that succeeded can later be
    rejected because the session is too old or the user is disabled. That rejection is only
    logged, so :attr:`elsabio.authentication.LoginErrorCode.SESSION_TOO_OLD`
    is seldom in the records.
    """

    login = parse_login(claims=claims, provider_name=provider_name, user_agent=user_agent)

    if login is None:
        short_msg = 'The login failed.'
        long_msg = f'{short_msg} The claim iss, sub or iat from "{provider_name}" is not usable.'
        logger.error(long_msg)

        return None, OperationResult(
            ok=False, short_msg=short_msg, long_msg=long_msg, code=INVALID_CLAIMS
        )

    user, result = _decide_login(
        session=session,
        login=login,
        config=config,
        now=get_current_timestamp() if now is None else now,
    )

    if not result.ok:
        session.rollback()  # The record of a rejected login is already committed.

    return user, result
