# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `authentication.resolve`."""

# Standard library
import subprocess
import sys
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

# Third party
import pytest
from sqlalchemy import Connection, delete, event, insert, select, text, update
from sqlalchemy.orm import undefer_group

# Local
from elsabio import models
from elsabio.authentication import INVALID_CLAIMS, Device, LoginErrorCode, resolve_login
from elsabio.config import LoginConfig
from elsabio.database import URL, Session, SessionFactory, create_session_factory
from elsabio.database.models import CustomRole, ExternalIdentity, Role, User, WebLogin
from elsabio.models import RoleName, UserType

ISSUER = 'https://idp.example.com'
SUBJECT = 'subject-1'
PROVIDER_NAME = 'keycloak'
NAME = 'Ada Lovelace'
PREFERRED_USERNAME = 'ada'
EMAIL = 'ada@example.com'
USER_AGENT = 'Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0'

LOGGED_IN_AT = datetime(2026, 1, 2, 12, 0, 0, tzinfo=UTC)
NOW = LOGGED_IN_AT + timedelta(minutes=1)

# The lengths of the columns. An import would let a wrong length pass the tests.
MAX_LENGTH_KEY = 255  # The issuer and the subject.
MAX_LENGTH_PROVIDER_NAME = 150
MAX_LENGTH_CLAIM = 320  # The name, the preferred username and the email.
MAX_LENGTH_USER_AGENT = 512

# The claims of a login and the display name that they give to a user that has none.
DISPLAYNAME_CASES = [
    pytest.param({'name': ' Ada '}, 'Ada', id='name'),
    pytest.param({'name': None}, PREFERRED_USERNAME, id='preferred_username'),
    pytest.param({'name': None, 'preferred_username': None}, EMAIL, id='email'),
    pytest.param({'name': None, 'preferred_username': None, 'email': None}, None, id='no claims'),
]


def make_claims(**claims: Any) -> dict[str, Any]:
    r"""Make the claims of a login. A claim with the value None is left out."""

    all_claims = {
        'iss': ISSUER,
        'sub': SUBJECT,
        'iat': int(LOGGED_IN_AT.timestamp()),
        'name': NAME,
        'preferred_username': PREFERRED_USERNAME,
        'email': EMAIL,
        **claims,
    }

    return {name: value for name, value in all_claims.items() if value is not None}


def make_login_args(
    claims: Mapping[str, Any] | None = None,
    provider_name: str = PROVIDER_NAME,
    user_agent: str | None = USER_AGENT,
    now: datetime | None = NOW,
    **config: Any,
) -> dict[str, Any]:
    r"""Make the arguments of `resolve_login`, except the session.

    The issuer is allowed if the config does not tell otherwise.
    """

    return {
        'claims': make_claims() if claims is None else claims,
        'provider_name': provider_name,
        'user_agent': user_agent,
        'config': LoginConfig(**{'allowed_issuers': (ISSUER,), **config}),
        'now': now,
    }


def load_users(session_factory: SessionFactory) -> list[User]:
    r"""Load the users with their audit columns."""

    with session_factory() as session:
        return list(session.scalars(select(User).options(undefer_group('audit'))))


def load_identities(session_factory: SessionFactory) -> list[ExternalIdentity]:
    r"""Load the external identities with their audit columns."""

    query = select(ExternalIdentity).options(undefer_group('audit'))

    with session_factory() as session:
        return list(session.scalars(query))


def load_web_logins(session_factory: SessionFactory) -> list[WebLogin]:
    r"""Load the records of the web logins in the order of the logins."""

    with session_factory() as session:
        return list(session.scalars(select(WebLogin).order_by(WebLogin.logged_in_at)))


def update_user(session_factory: SessionFactory, **values: Any) -> None:
    r"""Update the only user of the database, as an Admin does."""

    with session_factory() as session:
        session.execute(update(User).values(**values))
        session.commit()


# The claims of two logins that overlap. Both are newer than the login of `known_user`.
OLDER_CLAIMS = make_claims(
    iat=LOGGED_IN_AT.timestamp() + 30, name='Older Name', email='older@example.com'
)
NEWER_CLAIMS = make_claims(
    iat=LOGGED_IN_AT.timestamp() + 50, name='Newer Name', email='newer@example.com'
)
UNCHANGED_NEWER_CLAIMS = make_claims(iat=LOGGED_IN_AT.timestamp() + 50)


@pytest.fixture
def session_factory(initialized_sqlite_db: tuple[SessionFactory, URL]) -> SessionFactory:
    r"""The session factory of an initialized database with no users."""

    return initialized_sqlite_db[0]


@pytest.fixture
def session(session_factory: SessionFactory) -> Iterator[Session]:
    r"""An active session of an initialized database with no users."""

    with session_factory() as session:
        yield session


@pytest.fixture
def known_user(session_factory: SessionFactory) -> models.User:
    r"""A Pending user with an external identity and the record of its login at `LOGGED_IN_AT`."""

    user_id = uuid4()

    with session_factory() as session:
        identity = ExternalIdentity(
            issuer=ISSUER,
            subject=SUBJECT,
            provider_name=PROVIDER_NAME,
            preferred_username=PREFERRED_USERNAME,
            email=EMAIL,
            name=NAME,
            last_logged_in_at=LOGGED_IN_AT,
            created_by=user_id,
        )
        user = User(
            user_id=user_id,
            user_type=UserType.HUMAN.value,
            displayname=NAME,
            role=session.scalars(select(Role).where(Role.name == RoleName.PENDING)).one(),
            external_identities=[identity],
            created_by=user_id,
        )
        session.add(user)
        session.flush()  # The record needs the ID of the external identity.
        session.add(
            WebLogin(
                user_id=user_id,
                external_identity_id=identity.external_identity_id,
                issuer=ISSUER,
                subject=SUBJECT,
                provider_name=PROVIDER_NAME,
                logged_in_at=LOGGED_IN_AT,
                success=True,
                user_agent=USER_AGENT,
                device=Device.DESKTOP.value,
            )
        )
        session.commit()

        return models.User.model_validate(user)


# =================================================================================================
# Tests
# =================================================================================================


class TestUnknownIdentity:
    r"""Tests for the login of a person that ElSabio does not know."""

    def test_pending_mode_creates_a_pending_user(self, session_factory: SessionFactory) -> None:
        r"""Test that the first login creates a Pending user and its external identity."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(session=session, **make_login_args())

        # Verify
        # ===========================================================
        (db_user,) = load_users(session_factory)
        (identity,) = load_identities(session_factory)

        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'
        assert user.role.name == RoleName.PENDING, 'user.role is not Pending'
        assert user.user_type == UserType.HUMAN, 'user.user_type is not human'
        assert user.displayname == NAME, 'user.displayname is not the name claim'
        assert user.user_id == db_user.user_id, 'user.user_id is not the ID in the database'
        assert db_user.created_by == user.user_id, 'db_user.created_by is not the user'
        assert db_user.updated_by is None, 'db_user.updated_by is set'
        assert identity.user_id == user.user_id, 'identity.user_id is not the user'
        assert identity.created_by == user.user_id, 'identity.created_by is not the user'
        assert identity.updated_by is None, 'identity.updated_by is set'
        assert (identity.issuer, identity.subject) == (ISSUER, SUBJECT), 'identity has wrong key'
        assert identity.provider_name == PROVIDER_NAME, 'identity.provider_name is wrong'
        assert identity.name == NAME, 'identity.name is wrong'
        assert identity.preferred_username == PREFERRED_USERNAME, (
            'identity.preferred_username is wrong'
        )
        assert identity.email == EMAIL, 'identity.email is wrong'
        assert identity.last_logged_in_at == LOGGED_IN_AT, 'identity.last_logged_in_at is not iat'

        # Clean up - None
        # ===========================================================


class TestAcceptedSessionAge:
    r"""Tests for the age of a session that is accepted."""

    @pytest.mark.parametrize(
        'session_age',
        [
            pytest.param(timedelta(hours=8), id='exactly the maximum age'),
            pytest.param(timedelta(minutes=-1), id='clock of the provider is ahead'),
        ],
    )
    def test_session_not_too_old(
        self, session_age: timedelta, session_factory: SessionFactory
    ) -> None:
        r"""Test the limits of a session age that is accepted."""

        # Setup
        # ===========================================================
        now = LOGGED_IN_AT + session_age

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(session=session, **make_login_args(now=now))

        # Verify
        # ===========================================================
        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'

        # Clean up - None
        # ===========================================================


class TestRejectedLogin:
    r"""Tests for a login that breaks the login policy."""

    @pytest.mark.parametrize(
        'allowed_issuers',
        [
            pytest.param(('https://other.example.com',), id='other issuer'),
            pytest.param((f'{ISSUER}/',), id='trailing slash'),
        ],
    )
    def test_issuer_not_allowed(
        self, allowed_issuers: tuple[str, ...], session_factory: SessionFactory
    ) -> None:
        r"""Test that only an issuer that is exactly equal to an allowed one can log in."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(
                session=session, **make_login_args(allowed_issuers=allowed_issuers)
            )

        # Verify
        # ===========================================================
        users = load_users(session_factory)

        assert user is None, 'user is not None'
        assert not result.ok, 'result.ok is True'
        assert result.code == LoginErrorCode.ISSUER_NOT_ALLOWED, 'result.code is wrong'
        assert not users, 'users is not empty'

        # Clean up - None
        # ===========================================================

    def test_issuer_is_checked_before_the_session_age(
        self, session_factory: SessionFactory
    ) -> None:
        r"""Test the reason of a login that is too old and has an issuer that is not allowed."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            _, result = resolve_login(
                session=session, **make_login_args(allowed_issuers=(), now=NOW + timedelta(hours=8))
            )

        # Verify
        # ===========================================================
        assert result.code == LoginErrorCode.ISSUER_NOT_ALLOWED, 'result.code is wrong'

        # Clean up - None
        # ===========================================================

    def test_current_time_is_the_default(self, session_factory: SessionFactory) -> None:
        r"""Test that the age of a session is counted from the current time by default."""

        # Setup
        # ===========================================================
        claims = make_claims(iat=int((datetime.now(tz=UTC) - timedelta(hours=9)).timestamp()))

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(
                session=session, **make_login_args(claims=claims, now=None)
            )

        # Verify
        # ===========================================================
        assert user is None, 'user is not None'
        assert result.code == LoginErrorCode.SESSION_TOO_OLD, 'result.code is wrong'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize(
        ('values', 'code_exp'),
        [
            pytest.param({'disabled_at': NOW}, LoginErrorCode.USER_DISABLED, id='disabled'),
            pytest.param(
                {'user_type': UserType.MACHINE.value},
                LoginErrorCode.USER_TYPE_NOT_ALLOWED,
                id='machine',
            ),
            pytest.param(
                {'user_type': UserType.AGENT.value},
                LoginErrorCode.USER_TYPE_NOT_ALLOWED,
                id='agent',
            ),
            pytest.param(
                {'user_type': UserType.AGENT.value, 'disabled_at': NOW},
                LoginErrorCode.USER_DISABLED,
                id='disabled agent',
            ),
        ],
    )
    @pytest.mark.usefixtures('known_user')
    def test_user_not_allowed(
        self, values: dict[str, Any], code_exp: LoginErrorCode, session_factory: SessionFactory
    ) -> None:
        r"""Test that a known user that may not log in is rejected and not changed."""

        # Setup
        # ===========================================================
        update_user(session_factory, **values)
        new_claims = make_claims(
            iat=LOGGED_IN_AT.timestamp() + 30, name='New Name', email='new@example.com'
        )

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(
                session=session, **make_login_args(claims=new_claims, provider_name='new-name')
            )

        # Verify
        # ===========================================================
        (db_user,) = load_users(session_factory)
        (identity,) = load_identities(session_factory)

        assert user is None, 'user is not None'
        assert not result.ok, 'result.ok is True'
        assert result.code == code_exp, 'result.code is wrong'
        assert db_user.displayname == NAME, 'db_user.displayname has changed'
        assert identity.name == NAME, 'identity.name has changed'
        assert identity.email == EMAIL, 'identity.email has changed'
        assert identity.provider_name == PROVIDER_NAME, 'identity.provider_name has changed'
        assert identity.last_logged_in_at == LOGGED_IN_AT, 'identity.last_logged_in_at has changed'
        assert identity.updated_by is None, 'identity.updated_by is set'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize(
        ('login_args', 'disabled_at', 'code_exp'),
        [
            pytest.param({'allowed_issuers': ()}, None, 'issuer_not_allowed', id='issuer'),
            pytest.param({'now': NOW + timedelta(hours=8)}, None, 'session_too_old', id='session'),
            pytest.param({}, NOW, 'user_disabled', id='disabled'),
        ],
    )
    @pytest.mark.usefixtures('known_user')
    def test_rejection_logs_no_personal_data(
        self,
        login_args: dict[str, Any],
        disabled_at: datetime | None,
        code_exp: str,
        session_factory: SessionFactory,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        r"""Test that the log tells why a login is rejected but not who tried to log in."""

        # Setup
        # ===========================================================
        update_user(session_factory, disabled_at=disabled_at)

        # Exercise
        # ===========================================================
        with session_factory() as session:
            resolve_login(session=session, **make_login_args(**login_args))

        # Verify
        # ===========================================================
        personal_data = (SUBJECT, NAME, PREFERRED_USERNAME, EMAIL, USER_AGENT)
        logged_personal_data = [value for value in personal_data if value in caplog.text]

        assert code_exp in caplog.text, 'caplog.text does not have the error code'
        assert not logged_personal_data, 'logged_personal_data is not empty'

        # Clean up - None
        # ===========================================================


class TestInvalidClaims:
    r"""Tests for the claims that cannot identify a login."""

    @pytest.mark.parametrize(
        'claims',
        [
            pytest.param({'iss': None}, id='iss missing'),
            pytest.param({'iss': '  '}, id='iss blank'),
            pytest.param({'iss': 1}, id='iss not a str'),
            pytest.param({'iss': 'i' * (MAX_LENGTH_KEY + 1)}, id='iss too long'),
            pytest.param({'sub': None}, id='sub missing'),
            pytest.param({'sub': ''}, id='sub blank'),
            pytest.param({'sub': ['subject-1']}, id='sub not a str'),
            pytest.param({'sub': 's' * (MAX_LENGTH_KEY + 1)}, id='sub too long'),
            pytest.param({'sub': '\ud800'}, id='sub not valid Unicode'),
            pytest.param({'iat': None}, id='iat missing'),
            pytest.param({'iat': '1767355200'}, id='iat not a number'),
            pytest.param({'iat': True}, id='iat a bool'),
            pytest.param({'iat': float('nan')}, id='iat nan'),
            pytest.param({'iat': float('inf')}, id='iat infinite'),
            pytest.param({'iat': 10**30}, id='iat too large'),
        ],
    )
    def test_unusable_claim(
        self,
        claims: dict[str, Any],
        session_factory: SessionFactory,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        r"""Test that a login with an unusable claim gives an error and leaves no trace."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(
                session=session, **make_login_args(claims=make_claims(**claims))
            )

        # Verify
        # ===========================================================
        users = load_users(session_factory)
        web_logins = load_web_logins(session_factory)
        error_logs = [record for record in caplog.records if record.levelname == 'ERROR']

        assert user is None, 'user is not None'
        assert not result.ok, 'result.ok is True'
        assert result.code == INVALID_CLAIMS, 'result.code is wrong'
        assert error_logs, 'error_logs is empty'
        assert not users, 'users is not empty'
        assert not web_logins, 'web_logins is not empty'

        # Clean up - None
        # ===========================================================


class TestKnownIdentity:
    r"""Tests for the login of a person that ElSabio knows."""

    def test_new_login_updates_the_identity_and_the_user(
        self, known_user: models.User, session_factory: SessionFactory
    ) -> None:
        r"""Test that a new login follows the changes at the identity provider."""

        # Setup
        # ===========================================================
        logged_in_at = LOGGED_IN_AT + timedelta(seconds=30)
        claims = make_claims(
            iat=logged_in_at.timestamp(),
            name='Ada King',
            preferred_username='ada.king',
            email='ada.king@example.com',
        )

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(
                session=session, **make_login_args(claims=claims, provider_name='new-name')
            )

        # Verify
        # ===========================================================
        (db_user,) = load_users(session_factory)
        (identity,) = load_identities(session_factory)

        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'
        assert user.user_id == known_user.user_id, 'user.user_id is another user'
        assert user.displayname == 'Ada King', 'user.displayname is not the new name'
        assert db_user.displayname == 'Ada King', 'db_user.displayname is not the new name'
        assert db_user.updated_by == user.user_id, 'db_user.updated_by is not the user'
        assert identity.name == 'Ada King', 'identity.name is wrong'
        assert identity.preferred_username == 'ada.king', 'identity.preferred_username is wrong'
        assert identity.email == 'ada.king@example.com', 'identity.email is wrong'
        assert identity.provider_name == 'new-name', 'identity.provider_name is wrong'
        assert identity.last_logged_in_at == logged_in_at, 'identity.last_logged_in_at is wrong'
        assert identity.updated_by == user.user_id, 'identity.updated_by is not the user'

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('known_user')
    def test_new_login_with_the_same_claims_updates_only_the_identity(
        self, session_factory: SessionFactory
    ) -> None:
        r"""Test that a new login with the same name changes the last login but not the user."""

        # Setup
        # ===========================================================
        logged_in_at = LOGGED_IN_AT + timedelta(seconds=30)
        claims = make_claims(iat=logged_in_at.timestamp())

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, _ = resolve_login(session=session, **make_login_args(claims=claims))

        # Verify
        # ===========================================================
        (db_user,) = load_users(session_factory)
        (identity,) = load_identities(session_factory)

        assert user is not None, 'user is None'
        assert identity.last_logged_in_at == logged_in_at, 'identity.last_logged_in_at is wrong'
        assert identity.updated_by == user.user_id, 'identity.updated_by is not the user'
        assert db_user.updated_by is None, 'db_user.updated_by is set'
        assert db_user.updated_at is None, 'db_user.updated_at is set'

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('known_user')
    def test_same_login_restores_the_display_name(self, session_factory: SessionFactory) -> None:
        r"""Test that a new tab updates only the user when its display name differs.

        A new tab has the claims of the same login, which includes the same `iat`.
        """

        # Setup
        # ===========================================================
        update_user(session_factory, displayname='Name in the database')

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, _ = resolve_login(session=session, **make_login_args())

        # Verify
        # ===========================================================
        (db_user,) = load_users(session_factory)
        (identity,) = load_identities(session_factory)

        assert user is not None, 'user is None'
        assert db_user.displayname == NAME, 'db_user.displayname is not the name claim'
        assert db_user.updated_by == user.user_id, 'db_user.updated_by is not the user'
        assert identity.updated_by is None, 'identity.updated_by is set'
        assert identity.updated_at is None, 'identity.updated_at is set'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize('value', [None, '  ', 1, '\ud800'])
    @pytest.mark.usefixtures('known_user')
    def test_missing_claims_keep_the_values(
        self, value: Any, session_factory: SessionFactory
    ) -> None:
        r"""Test that a claim that is missing, blank or not a string deletes no value."""

        # Setup
        # ===========================================================
        claims = make_claims(
            iat=LOGGED_IN_AT.timestamp() + 30, name=value, preferred_username=value, email=value
        )

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(session=session, **make_login_args(claims=claims))

        # Verify
        # ===========================================================
        (identity,) = load_identities(session_factory)

        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'
        assert user.displayname == NAME, 'user.displayname has changed'
        assert identity.name == NAME, 'identity.name has changed'
        assert identity.preferred_username == PREFERRED_USERNAME, (
            'identity.preferred_username has changed'
        )
        assert identity.email == EMAIL, 'identity.email has changed'

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('known_user')
    def test_missing_name_keeps_the_display_name(self, session_factory: SessionFactory) -> None:
        r"""Test that a username or an email never replaces the name of a person."""

        # Setup
        # ===========================================================
        claims = make_claims(iat=LOGGED_IN_AT.timestamp() + 30, name=None)

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, _ = resolve_login(session=session, **make_login_args(claims=claims))

        # Verify
        # ===========================================================
        assert user is not None, 'user is None'
        assert user.displayname == NAME, 'user.displayname has changed'

        # Clean up - None
        # ===========================================================

    def test_known_person_needs_no_invitation(
        self, known_user: models.User, session_factory: SessionFactory
    ) -> None:
        r"""Test that a known person can log in when a new person needs an invitation."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(
                session=session, **make_login_args(user_registration='invitation')
            )

        # Verify
        # ===========================================================
        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'
        assert user == known_user, 'user is not the known user'

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('known_user')
    def test_older_login_changes_nothing(self, session_factory: SessionFactory) -> None:
        r"""Test that an older login in another browser is accepted but keeps the new values."""

        # Setup
        # ===========================================================
        claims = make_claims(
            iat=LOGGED_IN_AT.timestamp() - 60, name='Old Name', email='old@example.com'
        )

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(
                session=session, **make_login_args(claims=claims, provider_name='old-name')
            )

        # Verify
        # ===========================================================
        outcomes = [web_login.success for web_login in load_web_logins(session_factory)]
        (db_user,) = load_users(session_factory)
        (identity,) = load_identities(session_factory)

        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'
        assert db_user.displayname == NAME, 'db_user.displayname has changed'
        assert db_user.updated_by is None, 'db_user.updated_by is set'
        assert identity.email == EMAIL, 'identity.email has changed'
        assert identity.provider_name == PROVIDER_NAME, 'identity.provider_name has changed'
        assert identity.last_logged_in_at == LOGGED_IN_AT, 'identity.last_logged_in_at has changed'
        assert identity.updated_by is None, 'identity.updated_by is set'
        assert outcomes == [True, True], 'outcomes does not have two accepted logins'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize('claim', [{'iss': 'https://other.example.com'}, {'sub': 'subject-2'}])
    def test_same_email_is_not_the_same_person(
        self, claim: dict[str, str], known_user: models.User, session_factory: SessionFactory
    ) -> None:
        r"""Test that another issuer or subject is another user, also with the same email."""

        # Setup
        # ===========================================================
        nr_users_exp = 2

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, _ = resolve_login(
                session=session,
                **make_login_args(
                    claims=make_claims(**claim),
                    allowed_issuers=(ISSUER, 'https://other.example.com'),
                ),
            )

        # Verify
        # ===========================================================
        nr_users = len(load_users(session_factory))

        assert user is not None, 'user is None'
        assert user.user_id != known_user.user_id, 'user.user_id is the known user'
        assert nr_users == nr_users_exp, f'nr_users is not {nr_users_exp}'

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('known_user')
    def test_role_and_custom_roles_come_from_the_database(
        self, session_factory: SessionFactory
    ) -> None:
        r"""Test that a role that an Admin gave takes effect at the next resolution."""

        # Setup
        # ===========================================================
        with session_factory() as session:
            db_user = session.scalars(select(User)).one()
            db_user.role = session.scalars(select(Role).where(Role.name == RoleName.VIEWER)).one()
            db_user.custom_roles['Economist'] = CustomRole(name='Economist', rank=1)
            session.commit()

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, _ = resolve_login(session=session, **make_login_args())

        # Verify
        # ===========================================================
        assert user is not None, 'user is None'
        assert user.role.name == RoleName.VIEWER, 'user.role is not Viewer'
        assert list(user.custom_roles) == ['Economist'], 'user.custom_roles is wrong'

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('known_user')
    @pytest.mark.parametrize('claim', [{'iss': f' {ISSUER} '}, {'sub': f' {SUBJECT} '}])
    def test_spaces_make_another_identity(
        self, claim: dict[str, str], session_factory: SessionFactory
    ) -> None:
        r"""Test that the issuer and the subject are compared and stored exactly as given."""

        # Setup
        # ===========================================================
        claims = make_claims(**claim)

        # Exercise
        # ===========================================================
        with session_factory() as session:
            _, result = resolve_login(
                session=session,
                **make_login_args(claims=claims, allowed_issuers=(ISSUER, f' {ISSUER} ')),
            )

        # Verify
        # ===========================================================
        keys = {
            (identity.issuer, identity.subject) for identity in load_identities(session_factory)
        }
        keys_exp = {(ISSUER, SUBJECT), (claims['iss'], claims['sub'])}

        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert keys == keys_exp, 'keys does not have the claims exactly as given'

        # Clean up - None
        # ===========================================================


class TestDisplayName:
    r"""Tests for the display name of a user."""

    @pytest.mark.parametrize(('claims', 'displayname_exp'), DISPLAYNAME_CASES)
    def test_new_user(
        self, claims: dict[str, Any], displayname_exp: str | None, session_factory: SessionFactory
    ) -> None:
        r"""Test the claim that sets the display name of a new user."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, _ = resolve_login(
                session=session, **make_login_args(claims=make_claims(**claims))
            )

        # Verify
        # ===========================================================
        (db_user,) = load_users(session_factory)

        assert user is not None, 'user is None'
        assert user.displayname == displayname_exp, 'user.displayname is wrong'
        assert db_user.displayname == displayname_exp, 'db_user.displayname is wrong'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize(('claims', 'displayname_exp'), DISPLAYNAME_CASES)
    @pytest.mark.usefixtures('known_user')
    def test_known_user_without_a_display_name(
        self, claims: dict[str, Any], displayname_exp: str | None, session_factory: SessionFactory
    ) -> None:
        r"""Test the claim that sets the display name of a known user that has none."""

        # Setup
        # ===========================================================
        update_user(session_factory, displayname=None)
        new_claims = make_claims(iat=LOGGED_IN_AT.timestamp() + 30, **claims)

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, _ = resolve_login(session=session, **make_login_args(claims=new_claims))

        # Verify
        # ===========================================================
        (db_user,) = load_users(session_factory)

        assert user is not None, 'user is None'
        assert user.displayname == displayname_exp, 'user.displayname is wrong'
        assert db_user.displayname == displayname_exp, 'db_user.displayname is wrong'

        # Clean up - None
        # ===========================================================


class TestClaimLength:
    r"""Tests for the length of the claims."""

    def test_too_long_claims(self, session_factory: SessionFactory) -> None:
        r"""Test that the names are cut, but not a username or an email that identifies a person."""

        # Setup
        # ===========================================================
        claims = make_claims(
            name='n' * (MAX_LENGTH_CLAIM + 1),
            preferred_username='u' * (MAX_LENGTH_CLAIM + 1),
            email='e' * (MAX_LENGTH_CLAIM + 1),
        )

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(
                session=session,
                **make_login_args(
                    claims=claims, provider_name='p' * (MAX_LENGTH_PROVIDER_NAME + 1)
                ),
            )

        # Verify
        # ===========================================================
        (identity,) = load_identities(session_factory)

        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'
        assert user.displayname == 'n' * MAX_LENGTH_CLAIM, 'user.displayname is not cut'
        assert identity.name == 'n' * MAX_LENGTH_CLAIM, 'identity.name is not cut'
        assert identity.preferred_username is None, 'identity.preferred_username is not None'
        assert identity.email is None, 'identity.email is not None'
        assert identity.provider_name == 'p' * MAX_LENGTH_PROVIDER_NAME, (
            'identity.provider_name is not cut'
        )

        # Clean up - None
        # ===========================================================

    def test_claims_of_the_maximum_length(self, session_factory: SessionFactory) -> None:
        r"""Test that claims with the length of their columns are stored unchanged."""

        # Setup
        # ===========================================================
        issuer = 'i' * MAX_LENGTH_KEY
        claims = make_claims(
            iss=issuer,
            sub='s' * MAX_LENGTH_KEY,
            preferred_username='u' * MAX_LENGTH_CLAIM,
            email='e' * MAX_LENGTH_CLAIM,
        )

        # Exercise
        # ===========================================================
        with session_factory() as session:
            _, result = resolve_login(
                session=session, **make_login_args(claims=claims, allowed_issuers=(issuer,))
            )

        # Verify
        # ===========================================================
        (identity,) = load_identities(session_factory)

        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert identity.issuer == issuer, 'identity.issuer has changed'
        assert identity.subject == 's' * MAX_LENGTH_KEY, 'identity.subject has changed'
        assert identity.preferred_username == 'u' * MAX_LENGTH_CLAIM, (
            'identity.preferred_username has changed'
        )
        assert identity.email == 'e' * MAX_LENGTH_CLAIM, 'identity.email has changed'

        # Clean up - None
        # ===========================================================


class TestWebLogin:
    r"""Tests for the record of a login."""

    def test_accepted_login(self, session_factory: SessionFactory) -> None:
        r"""Test the record of a login that is accepted."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, _ = resolve_login(session=session, **make_login_args())

        # Verify
        # ===========================================================
        (web_login,) = load_web_logins(session_factory)
        (identity,) = load_identities(session_factory)

        assert user is not None, 'user is None'
        assert web_login.success, 'web_login.success is False'
        assert web_login.error_code is None, 'web_login.error_code is not None'
        assert web_login.reason is None, 'web_login.reason is not None'
        assert web_login.user_id == user.user_id, 'web_login.user_id is not the user'
        assert web_login.external_identity_id == identity.external_identity_id, (
            'web_login.external_identity_id is not the identity'
        )
        assert (web_login.issuer, web_login.subject) == (ISSUER, SUBJECT), 'web_login has wrong key'
        assert web_login.provider_name == PROVIDER_NAME, 'web_login.provider_name is wrong'
        assert web_login.logged_in_at == LOGGED_IN_AT, 'web_login.logged_in_at is not iat'
        assert web_login.user_agent == USER_AGENT, 'web_login.user_agent is wrong'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize(
        ('config', 'now', 'code_exp'),
        [
            pytest.param({'allowed_issuers': ()}, NOW, 'issuer_not_allowed', id='issuer'),
            pytest.param(
                {}, LOGGED_IN_AT + timedelta(hours=8, seconds=1), 'session_too_old', id='session'
            ),
            pytest.param(
                {'user_registration': 'invitation'}, NOW, 'no_invitation', id='invitation'
            ),
        ],
    )
    def test_rejected_login_of_an_unknown_identity(
        self, config: dict[str, Any], now: datetime, code_exp: str, session_factory: SessionFactory
    ) -> None:
        r"""Test that no user is created and that the record tells who tried to log in and why."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(session=session, **make_login_args(now=now, **config))

        # Verify
        # ===========================================================
        (web_login,) = load_web_logins(session_factory)
        users = load_users(session_factory)
        identities = load_identities(session_factory)

        assert user is None, 'user is not None'
        assert not result.ok, 'result.ok is True'
        assert result.code == code_exp, 'result.code is wrong'
        assert result.short_msg, 'result.short_msg is empty'
        assert not users, 'users is not empty'
        assert not identities, 'identities is not empty'
        assert not web_login.success, 'web_login.success is True'
        assert web_login.error_code == code_exp, 'web_login.error_code is wrong'
        assert web_login.reason == result.long_msg, 'web_login.reason is not the long_msg'
        assert web_login.reason, 'web_login.reason is empty'
        assert (web_login.issuer, web_login.subject) == (ISSUER, SUBJECT), 'web_login has wrong key'
        assert web_login.user_id is None, 'web_login.user_id is not None'
        assert web_login.external_identity_id is None, 'web_login.external_identity_id is not None'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize(
        ('config', 'now', 'disabled_at', 'code_exp'),
        [
            pytest.param({'allowed_issuers': ()}, NOW, None, 'issuer_not_allowed', id='issuer'),
            pytest.param({}, NOW + timedelta(hours=8), None, 'session_too_old', id='session'),
            pytest.param({}, NOW, NOW, 'user_disabled', id='disabled'),
        ],
    )
    def test_rejected_login_of_a_known_identity(
        self,
        config: dict[str, Any],
        now: datetime,
        disabled_at: datetime | None,
        code_exp: str,
        known_user: models.User,
        session_factory: SessionFactory,
    ) -> None:
        r"""Test that a rejection changes nothing and that its record has the known user."""

        # Setup
        # ===========================================================
        update_user(session_factory, disabled_at=disabled_at)
        new_claims = make_claims(iat=LOGGED_IN_AT.timestamp() + 30, name='New Name')

        # Exercise
        # ===========================================================
        with session_factory() as session:
            resolve_login(session=session, **make_login_args(claims=new_claims, now=now, **config))

        # Verify
        # ===========================================================
        _, web_login = load_web_logins(session_factory)
        (db_user,) = load_users(session_factory)
        (identity,) = load_identities(session_factory)

        assert db_user.displayname == NAME, 'db_user.displayname has changed'
        assert identity.name == NAME, 'identity.name has changed'
        assert identity.last_logged_in_at == LOGGED_IN_AT, 'identity.last_logged_in_at has changed'
        assert web_login.error_code == code_exp, 'web_login.error_code is wrong'
        assert web_login.user_id == known_user.user_id, 'web_login.user_id is not the user'
        assert web_login.external_identity_id == identity.external_identity_id, (
            'web_login.external_identity_id is not the identity'
        )

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('known_user')
    def test_second_tab_writes_no_record(self, session_factory: SessionFactory) -> None:
        r"""Test that a new browser tab in the same session is not a new login."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(
                session=session, **make_login_args(user_agent='another browser')
            )

        # Verify
        # ===========================================================
        web_login, *other_web_logins = load_web_logins(session_factory)

        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'
        assert web_login.user_agent == USER_AGENT, 'web_login.user_agent has changed'
        assert not other_web_logins, 'other_web_logins is not empty'

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('known_user')
    def test_later_rejection_keeps_the_first_record(
        self, session_factory: SessionFactory, caplog: pytest.LogCaptureFixture
    ) -> None:
        r"""Test that a session that becomes too old is logged but is still a successful login."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            _, result = resolve_login(
                session=session, **make_login_args(now=NOW + timedelta(hours=8))
            )

        # Verify
        # ===========================================================
        web_login, *other_web_logins = load_web_logins(session_factory)

        assert result.code == LoginErrorCode.SESSION_TOO_OLD, 'result.code is wrong'
        assert web_login.success, 'web_login.success is False'
        assert 'session_too_old' in caplog.text, 'caplog.text does not have the error code'
        assert not other_web_logins, 'other_web_logins is not empty'

        # Clean up - None
        # ===========================================================

    def test_later_acceptance_keeps_the_first_record(self, session_factory: SessionFactory) -> None:
        r"""Test that a rejected login keeps its record when the policy later allows it."""

        # Setup
        # ===========================================================
        with session_factory() as session:
            resolve_login(session=session, **make_login_args(allowed_issuers=()))

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(session=session, **make_login_args())

        # Verify
        # ===========================================================
        web_login, *other_web_logins = load_web_logins(session_factory)

        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'
        assert not web_login.success, 'web_login.success is True'
        assert web_login.error_code == LoginErrorCode.ISSUER_NOT_ALLOWED, (
            'web_login.error_code has changed'
        )
        assert web_login.user_id is None, 'web_login.user_id is not None'
        assert not other_web_logins, 'other_web_logins is not empty'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize(
        ('user_agent', 'device_exp'),
        [
            pytest.param(USER_AGENT, 'desktop', id='desktop'),
            pytest.param('Mozilla/5.0 (iPhone) Mobile/15E148', 'mobile', id='iPhone'),
            pytest.param('Opera MOBI', 'mobile', id='upper case'),
            pytest.param(
                'a' * MAX_LENGTH_USER_AGENT + ' Mobile', 'mobile', id='after the maximum length'
            ),
            pytest.param(None, 'unknown', id='missing'),
            pytest.param('  ', 'unknown', id='blank'),
        ],
    )
    def test_device(
        self, user_agent: str | None, device_exp: str, session_factory: SessionFactory
    ) -> None:
        r"""Test the kind of device that the record gets from the user agent."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            resolve_login(session=session, **make_login_args(user_agent=user_agent))

        # Verify
        # ===========================================================
        (web_login,) = load_web_logins(session_factory)

        assert web_login.device == device_exp, 'web_login.device is wrong'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize(
        ('user_agent', 'user_agent_exp'),
        [
            pytest.param(
                'a' * (MAX_LENGTH_USER_AGENT + 1), 'a' * MAX_LENGTH_USER_AGENT, id='too long'
            ),
            pytest.param('Opera \ud800', 'Opera ?', id='not valid Unicode'),
            pytest.param('  ', None, id='blank'),
        ],
    )
    def test_user_agent_that_cannot_be_stored_as_given(
        self, user_agent: str, user_agent_exp: str | None, session_factory: SessionFactory
    ) -> None:
        r"""Test that the record gets a user agent that the database can store."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with session_factory() as session:
            resolve_login(session=session, **make_login_args(user_agent=user_agent))

        # Verify
        # ===========================================================
        (web_login,) = load_web_logins(session_factory)

        assert web_login.user_agent == user_agent_exp, 'web_login.user_agent is wrong'

        # Clean up - None
        # ===========================================================


class TestLoginsAtTheSameTime:
    r"""Tests for two tabs or browsers that resolve a login of one person at the same time."""

    def test_other_tab_creates_the_user_first(
        self, session: Session, session_factory: SessionFactory
    ) -> None:
        r"""Test that the user of the other tab is returned and that no user is created twice."""

        # Setup
        # ===========================================================
        other_users: list[models.User | None] = []

        def resolve_in_other_tab(session: Session, *_: object) -> None:
            if not other_users and any(isinstance(obj, User) for obj in session.new):
                with session_factory() as other_session:
                    other_user, _ = resolve_login(session=other_session, **make_login_args())

                other_users.append(other_user)

        event.listen(session, 'before_flush', resolve_in_other_tab)

        # Exercise
        # ===========================================================
        user, result = resolve_login(session=session, **make_login_args())

        # Verify
        # ===========================================================
        nr_users = len(load_users(session_factory))
        nr_identities = len(load_identities(session_factory))

        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'
        assert other_users == [user], 'other_users does not have the returned user'
        assert nr_users == 1, 'nr_users is not 1'
        assert nr_identities == 1, 'nr_identities is not 1'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize(
        ('claims', 'other_claims', 'newest_claims'),
        [
            pytest.param(OLDER_CLAIMS, NEWER_CLAIMS, NEWER_CLAIMS, id='other login is newer'),
            pytest.param(
                make_claims(), NEWER_CLAIMS, NEWER_CLAIMS, id='other login is newer than a new tab'
            ),
            pytest.param(
                UNCHANGED_NEWER_CLAIMS,
                OLDER_CLAIMS,
                UNCHANGED_NEWER_CLAIMS,
                id='other login is older',
            ),
        ],
    )
    @pytest.mark.usefixtures('known_user')
    def test_newest_login_wins(
        self,
        claims: dict[str, Any],
        other_claims: dict[str, Any],
        newest_claims: dict[str, Any],
        session: Session,
        session_factory: SessionFactory,
    ) -> None:
        r"""Test that the values of the newest login are saved when two logins overlap.

        1. The login loads the external identity.
        2. The other login is resolved and saved just before the first update of the login.
        3. The login continues. The database must have the values of the newest login.
        """

        # Setup
        # ===========================================================
        update_user(session_factory, displayname='Name in the database')
        other_results: list[bool] = []
        is_started = False  # The updates of the other login also call the listener.

        def resolve_other_login(
            _connection: Connection, _cursor: object, statement: str, *_: object
        ) -> None:
            nonlocal is_started

            if statement.startswith('UPDATE') and not is_started:
                is_started = True

                with session_factory() as other_session:
                    _user, other_result = resolve_login(
                        session=other_session, **make_login_args(claims=other_claims)
                    )

                other_results.append(other_result.ok)

        event.listen(session.get_bind(), 'before_cursor_execute', resolve_other_login)

        # Exercise
        # ===========================================================
        user, result = resolve_login(session=session, **make_login_args(claims=claims))

        # Verify
        # ===========================================================
        (db_user,) = load_users(session_factory)
        (identity,) = load_identities(session_factory)

        assert other_results == [True], 'other_results does not have one accepted login'
        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'
        assert identity.last_logged_in_at.timestamp() == newest_claims['iat'], (
            'identity.last_logged_in_at is not of the newest login'
        )
        assert identity.name == newest_claims['name'], 'identity.name is not of the newest login'
        assert identity.email == newest_claims['email'], 'identity.email is not of the newest login'
        assert db_user.displayname == newest_claims['name'], (
            'db_user.displayname is not of the newest login'
        )

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('known_user')
    def test_other_tab_writes_the_record_first(
        self, session: Session, session_factory: SessionFactory
    ) -> None:
        r"""Test that a record that exists does not discard the update of the user."""

        # Setup
        # ===========================================================
        logged_in_at = LOGGED_IN_AT + timedelta(seconds=30)
        collisions: list[str] = []

        # The record is inserted before the savepoint and is therefore kept by its rollback.
        def insert_same_record(connection: Connection, name: str) -> None:
            collisions.append(name)
            connection.execute(
                insert(WebLogin).values(
                    issuer=ISSUER,
                    subject=SUBJECT,
                    provider_name='other-tab',
                    logged_in_at=logged_in_at,
                    success=True,
                    device='desktop',
                )
            )

        event.listen(session.get_bind(), 'savepoint', insert_same_record)

        # Exercise
        # ===========================================================
        user, result = resolve_login(
            session=session,
            **make_login_args(claims=make_claims(iat=logged_in_at.timestamp(), name='Ada King')),
        )

        # Verify
        # ===========================================================
        _, web_login = load_web_logins(session_factory)
        (db_user,) = load_users(session_factory)
        (identity,) = load_identities(session_factory)

        assert collisions, 'collisions is empty'
        assert web_login.provider_name == 'other-tab', 'web_login is not of the other tab'
        assert result.ok, f'result.ok is False: {result.long_msg}'
        assert user is not None, 'user is None'
        assert db_user.displayname == 'Ada King', 'db_user.displayname is not updated'
        assert identity.last_logged_in_at == logged_in_at, 'identity.last_logged_in_at is wrong'

        # Clean up - None
        # ===========================================================


class TestTechnicalFailure:
    r"""Tests for a login that fails for a reason that is not the login policy."""

    def test_database_without_tables(self, tmp_path: Path) -> None:
        r"""Test a login when the database is not initialized."""

        # Setup
        # ===========================================================
        session_factory = create_session_factory(url=f'sqlite:///{tmp_path / "no_tables.db"}')

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(session=session, **make_login_args())
            in_transaction = session.in_transaction()

        # Verify
        # ===========================================================
        assert user is None, 'user is not None'
        assert not result.ok, 'result.ok is True'
        assert result.code not in set(LoginErrorCode), 'result.code is a LoginErrorCode'
        assert not in_transaction, 'in_transaction is True'

        # Clean up - None
        # ===========================================================

    def test_missing_pending_role(
        self, empty_sqlite_db: tuple[SessionFactory, URL], caplog: pytest.LogCaptureFixture
    ) -> None:
        r"""Test that the log and not the message to the user tells how to add the roles."""

        # Setup
        # ===========================================================
        session_factory, _ = empty_sqlite_db

        # Exercise
        # ===========================================================
        with session_factory() as session:
            user, result = resolve_login(session=session, **make_login_args())
            in_transaction = session.in_transaction()

        # Verify
        # ===========================================================
        command = 'elsabio-web --page init'

        assert user is None, 'user is not None'
        assert not result.ok, 'result.ok is True'
        assert result.code is None, 'result.code is not None'
        assert command in caplog.text, 'caplog.text does not have the command'
        assert command not in result.short_msg, 'result.short_msg has the command'
        assert not in_transaction, 'in_transaction is True'

        # Clean up - None
        # ===========================================================

    def test_user_cannot_be_created(
        self, session: Session, session_factory: SessionFactory
    ) -> None:
        r"""Test an insert that fails when no other session has created the identity."""

        # Setup
        # ===========================================================
        def delete_the_role(session: Session, *_: object) -> None:
            if any(isinstance(obj, User) for obj in session.new):
                session.connection().execute(delete(Role))

        event.listen(session, 'before_flush', delete_the_role)

        # Exercise
        # ===========================================================
        user, result = resolve_login(session=session, **make_login_args())

        # Verify
        # ===========================================================
        users = load_users(session_factory)

        assert user is None, 'user is not None'
        assert not result.ok, 'result.ok is True'
        assert result.code not in set(LoginErrorCode), 'result.code is a LoginErrorCode'
        assert 'FOREIGN KEY' in result.long_msg, 'result.long_msg does not have the cause'
        assert not users, 'users is not empty'

        # Clean up - None
        # ===========================================================

    def test_user_is_deleted_during_the_login(
        self, session: Session, session_factory: SessionFactory
    ) -> None:
        r"""Test a record that fails when no other session has recorded the login."""

        # Setup
        # ===========================================================
        def delete_the_user(session: Session, *_: object) -> None:
            if any(isinstance(obj, WebLogin) for obj in session.new):
                session.connection().execute(delete(User))

        event.listen(session, 'before_flush', delete_the_user)

        # Exercise
        # ===========================================================
        user, result = resolve_login(session=session, **make_login_args())

        # Verify
        # ===========================================================
        web_logins = load_web_logins(session_factory)

        assert user is None, 'user is not None'
        assert not result.ok, 'result.ok is True'
        assert result.code not in set(LoginErrorCode), 'result.code is a LoginErrorCode'
        assert 'FOREIGN KEY' in result.long_msg, 'result.long_msg does not have the cause'
        assert not web_logins, 'web_logins is not empty'

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('known_user')
    def test_accepted_login_without_a_record(
        self, session: Session, session_factory: SessionFactory
    ) -> None:
        r"""Test that a login that cannot be recorded gives no user and changes nothing."""

        # Setup
        # ===========================================================
        session.execute(text('DROP TABLE web_login'))
        session.commit()

        # Exercise
        # ===========================================================
        user, result = resolve_login(
            session=session,
            **make_login_args(
                claims=make_claims(iat=LOGGED_IN_AT.timestamp() + 30, name='Ada King')
            ),
        )
        in_transaction = session.in_transaction()

        # Verify
        # ===========================================================
        (db_user,) = load_users(session_factory)

        assert user is None, 'user is not None'
        assert not result.ok, 'result.ok is True'
        assert result.code not in set(LoginErrorCode), 'result.code is a LoginErrorCode'
        assert db_user.displayname == NAME, 'db_user.displayname has changed'
        assert not in_transaction, 'in_transaction is True'

        # Clean up - None
        # ===========================================================

    def test_rejected_login_without_a_record(
        self, session: Session, caplog: pytest.LogCaptureFixture
    ) -> None:
        r"""Test that a rejection stays a rejection when it cannot be recorded."""

        # Setup
        # ===========================================================
        session.execute(text('DROP TABLE web_login'))
        session.commit()

        # Exercise
        # ===========================================================
        user, result = resolve_login(session=session, **make_login_args(allowed_issuers=()))
        in_transaction = session.in_transaction()

        # Verify
        # ===========================================================
        error_logs = [record for record in caplog.records if record.levelname == 'ERROR']

        assert user is None, 'user is not None'
        assert result.code == LoginErrorCode.ISSUER_NOT_ALLOWED, 'result.code is wrong'
        assert error_logs, 'error_logs is empty'
        assert not in_transaction, 'in_transaction is True'

        # Clean up - None
        # ===========================================================


class TestImport:
    r"""Tests for the import of the package `authentication`."""

    def test_authentication_does_not_import_streamlit(self) -> None:
        r"""Test that the package can be used without Streamlit.

        The import runs in a process of its own, because
        the test suite itself has imported Streamlit.
        """

        # Setup
        # ===========================================================
        code = "import elsabio.authentication, sys; assert 'streamlit' not in sys.modules"

        # Exercise
        # ===========================================================
        process = subprocess.run(  # noqa: S603
            [sys.executable, '-c', code], capture_output=True, text=True, check=False
        )

        # Verify
        # ===========================================================
        assert process.returncode == 0, f'process.returncode is not 0: {process.stderr}'

        # Clean up - None
        # ===========================================================
