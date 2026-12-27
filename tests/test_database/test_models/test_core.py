# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `database.models.core.models`."""

# Standard library
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from functools import partial
from uuid import UUID

# Third party
import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

# Local
from elsabio import models
from elsabio.database import URL, Session, SessionFactory
from elsabio.database.models import (
    CustomRole,
    ExternalIdentity,
    Invitation,
    Role,
    User,
    UserCustomRoleLink,
    WebLogin,
)

USER_ID = UUID('5f0c4d0e-6a0f-4a53-9c1b-0e8f3f7f2b11')
ISSUER = 'https://idp.example.com'
TIMESTAMP = datetime(2026, 1, 2, 12, 0, 0, tzinfo=UTC)


def make_external_identity(subject: str = 'subject', issuer: str = ISSUER) -> ExternalIdentity:
    r"""Make an external identity of the user of the test."""

    return ExternalIdentity(
        user_id=USER_ID,
        issuer=issuer,
        subject=subject,
        provider_name='keycloak',
        last_logged_in_at=TIMESTAMP,
    )


def make_invitation(token_hash: str = 'hash') -> Invitation:  # noqa: S107
    r"""Make an invitation of the user of the test."""

    return Invitation(
        user_id=USER_ID,
        token_hash=token_hash,
        token_hash_algorithm='sha256',  # noqa: S106
        expires_at=TIMESTAMP,
    )


def make_web_login(
    success: bool = True,
    error_code: str | None = None,
    logged_in_at: datetime = TIMESTAMP,
    user_id: UUID | None = None,
) -> WebLogin:
    r"""Make a record of a web login. The identity is unknown if it has no user."""

    return WebLogin(
        user_id=user_id,
        issuer=ISSUER,
        subject='subject',
        provider_name='keycloak',
        logged_in_at=logged_in_at,
        success=success,
        error_code=error_code,
        device='desktop',
    )


@pytest.fixture
def session(initialized_sqlite_db: tuple[SessionFactory, URL]) -> Iterator[Session]:
    r"""A session to an initialized database with one user, who has the Viewer role."""

    session_factory, _ = initialized_sqlite_db

    with session_factory() as session:
        role = session.scalars(select(Role).where(Role.name == models.RoleName.VIEWER)).one()
        session.add(User(user_id=USER_ID, displayname='Ada', role=role))
        session.commit()

        yield session


# =================================================================================================
# Tests
# =================================================================================================


class TestRole:
    r"""Tests of the table `role`."""

    @pytest.mark.raises
    @pytest.mark.parametrize(
        ('name', 'rank'),
        [pytest.param('Viewer', 10, id='name'), pytest.param('Other', 1, id='rank')],
    )
    def test_the_name_and_the_rank_are_unique(self, session: Session, name: str, rank: int) -> None:
        r"""Test that a role with the name or the rank of another role is rejected."""

        # Setup
        # ===========================================================
        session.add(Role(name=name, rank=rank))

        # Exercise
        # ===========================================================
        with pytest.raises(IntegrityError) as exc_info:
            session.commit()

        # Verify
        # ===========================================================
        assert 'UNIQUE constraint failed' in exc_info.exconly()

        # Clean up - None
        # ===========================================================


class TestCustomRole:
    r"""Tests of the table `custom_role`."""

    @pytest.mark.raises
    def test_the_name_is_unique(self, session: Session) -> None:
        r"""Test that a second custom role with the same name is rejected."""

        # Setup
        # ===========================================================
        session.add_all([CustomRole(name='Economist', rank=rank) for rank in (1, 2)])

        # Exercise
        # ===========================================================
        with pytest.raises(IntegrityError) as exc_info:
            session.commit()

        # Verify
        # ===========================================================
        assert 'UNIQUE constraint failed' in exc_info.exconly()

        # Clean up - None
        # ===========================================================


class TestUser:
    r"""Tests of the table `elsabio_user`."""

    def test_a_new_user_can_get_a_new_custom_role(self, session: Session) -> None:
        r"""Test that a user with no given ID can be saved together with a new custom role."""

        # Setup
        # ===========================================================
        role = session.scalars(select(Role).where(Role.name == models.RoleName.USER)).one()
        custom_role = CustomRole(name='Economist', rank=1)
        user = User(role=role, custom_roles={'Economist': custom_role})
        session.add(user)

        # Exercise
        # ===========================================================
        session.commit()

        # Verify
        # ===========================================================
        link = session.scalars(select(UserCustomRoleLink)).one()

        assert link.user_id == user.user_id, 'link.user_id is not the ID of the user'
        assert link.custom_role_id == custom_role.custom_role_id, 'link.custom_role_id is incorrect'

        # Clean up - None
        # ===========================================================

    def test_a_user_is_a_human_by_default(self, session: Session) -> None:
        r"""Test that a user inserted without a user type reads back as a human."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        user_type = session.scalars(select(User.user_type)).one()

        # Verify
        # ===========================================================
        assert user_type == 'human'

        # Clean up - None
        # ===========================================================

    def test_a_user_converts_to_the_domain_model(self, session: Session) -> None:
        r"""Test that the domain model of a user is made from its row, with its roles."""

        # Setup
        # ===========================================================
        db_user = session.scalars(select(User)).one()
        db_user.custom_roles['Economist'] = CustomRole(name='Economist', rank=1)
        session.commit()
        session.expire_all()

        user_exp = models.User(
            user_id=USER_ID,
            displayname='Ada',
            role=models.ViewerRole,
            custom_roles={'Economist': models.CustomRole(name='Economist', rank=1)},
        )

        # Exercise
        # ===========================================================
        user = models.User.model_validate(db_user)

        # Verify
        # ===========================================================
        assert user == user_exp

        # Clean up - None
        # ===========================================================

    def test_a_delete_cascades_to_the_identities_and_the_custom_role_links(
        self, session: Session
    ) -> None:
        r"""Test that the database deletes the identities and the role links of a deleted user."""

        # Setup
        # ===========================================================
        user = session.scalars(select(User)).one()
        user.custom_roles['Economist'] = CustomRole(name='Economist', rank=1)
        session.add(make_external_identity())
        session.commit()

        # Exercise
        # ===========================================================
        session.execute(delete(User).where(User.user_id == USER_ID))
        session.commit()

        # Verify
        # ===========================================================
        nr_identities = session.scalars(select(func.count()).select_from(ExternalIdentity)).one()
        nr_links = session.scalars(select(func.count()).select_from(UserCustomRoleLink)).one()
        nr_custom_roles = session.scalars(select(func.count()).select_from(CustomRole)).one()

        assert nr_identities == 0, 'nr_identities is not 0'
        assert nr_links == 0, 'nr_links is not 0'
        assert nr_custom_roles == 1, 'nr_custom_roles is not 1'

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    @pytest.mark.parametrize(
        'make_record',
        [
            pytest.param(make_invitation, id='invitation'),
            pytest.param(partial(make_web_login, user_id=USER_ID), id='web_login'),
        ],
    )
    def test_a_user_with_an_invitation_or_a_web_login_is_not_deleted(
        self, session: Session, make_record: Callable[[], Invitation | WebLogin]
    ) -> None:
        r"""Test that an invitation or a web login of a user prevents a delete of the user."""

        # Setup
        # ===========================================================
        session.add(make_record())
        session.commit()

        # Exercise
        # ===========================================================
        with pytest.raises(IntegrityError) as exc_info:
            session.execute(delete(User).where(User.user_id == USER_ID))

        # Verify
        # ===========================================================
        assert 'FOREIGN KEY constraint failed' in exc_info.exconly()

        # Clean up - None
        # ===========================================================

    def test_the_repr_does_not_show_the_displayname(self) -> None:
        r"""Test that the name of a user cannot reach a log through the repr."""

        # Setup
        # ===========================================================
        user = User(user_id=USER_ID, displayname='Ada Lovelace')

        # Exercise
        # ===========================================================
        output = repr(user)

        # Verify
        # ===========================================================
        assert 'Ada Lovelace' not in output

        # Clean up - None
        # ===========================================================


class TestExternalIdentity:
    r"""Tests of the table `external_identity`."""

    def test_a_user_can_have_several_identities(self, session: Session) -> None:
        r"""Test that the same subject at two issuers gives two identities of one user."""

        # Setup
        # ===========================================================
        issuers_exp = {ISSUER, 'https://other.example.com'}
        session.add_all(make_external_identity(issuer=issuer) for issuer in issuers_exp)

        # Exercise
        # ===========================================================
        session.commit()

        # Verify
        # ===========================================================
        user = session.scalars(select(User)).one()
        issuers = {identity.issuer for identity in user.external_identities}

        assert issuers == issuers_exp

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_the_issuer_and_the_subject_are_unique(self, session: Session) -> None:
        r"""Test that a second identity with the same issuer and subject is rejected."""

        # Setup
        # ===========================================================
        session.add_all([make_external_identity(), make_external_identity()])

        # Exercise
        # ===========================================================
        with pytest.raises(IntegrityError) as exc_info:
            session.commit()

        # Verify
        # ===========================================================
        assert 'UNIQUE constraint failed' in exc_info.exconly()

        # Clean up - None
        # ===========================================================

    def test_the_repr_does_not_show_personal_data(self) -> None:
        r"""Test that the personal data of an identity cannot reach a log through the repr."""

        # Setup
        # ===========================================================
        identity = make_external_identity(subject='ada_subject')
        identity.preferred_username = 'ada_username'
        identity.email = 'ada@example.com'
        identity.name = 'Ada Lovelace'

        # Exercise
        # ===========================================================
        output = repr(identity)

        # Verify
        # ===========================================================
        assert 'ada_subject' not in output, 'output contains subject'
        assert 'ada_username' not in output, 'output contains preferred_username'
        assert 'ada@example.com' not in output, 'output contains email'
        assert 'Ada Lovelace' not in output, 'output contains name'

        # Clean up - None
        # ===========================================================


class TestInvitation:
    r"""Tests of the table `invitation`."""

    def test_a_user_can_have_several_invitations(self, session: Session) -> None:
        r"""Test that a user can get a new invitation, for example after the first expired."""

        # Setup
        # ===========================================================
        session.add_all([make_invitation('hash_1'), make_invitation('hash_2')])

        # Exercise
        # ===========================================================
        session.commit()

        # Verify
        # ===========================================================
        token_hashes = set(session.scalars(select(Invitation.token_hash)))

        assert token_hashes == {'hash_1', 'hash_2'}

        # Clean up - None
        # ===========================================================

    def test_a_used_invitation_is_saved(self, session: Session) -> None:
        r"""Test that an invitation can be marked as used by an external identity."""

        # Setup
        # ===========================================================
        invitation = make_invitation()
        invitation.used_at = TIMESTAMP
        invitation.external_identity = make_external_identity()
        session.add(invitation)

        # Exercise
        # ===========================================================
        session.commit()

        # Verify
        # ===========================================================
        nr_used = session.scalars(
            select(func.count()).select_from(Invitation).where(Invitation.used_at.is_not(None))
        ).one()

        assert nr_used == 1

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    @pytest.mark.parametrize(
        ('used_at', 'has_identity'),
        [
            pytest.param(TIMESTAMP, False, id='used by no identity'),
            pytest.param(None, True, id='identity but not used'),
        ],
    )
    def test_used_at_and_the_identity_must_agree(
        self, session: Session, used_at: datetime | None, has_identity: bool
    ) -> None:
        r"""Test that an invitation with only one of the time of use and the identity is rejected."""

        # Setup
        # ===========================================================
        invitation = make_invitation()
        invitation.used_at = used_at
        invitation.external_identity = make_external_identity() if has_identity else None
        session.add(invitation)

        # Exercise
        # ===========================================================
        with pytest.raises(IntegrityError) as exc_info:
            session.commit()

        # Verify
        # ===========================================================
        assert 'CHECK constraint failed' in exc_info.exconly()

        # Clean up - None
        # ===========================================================

    def test_the_repr_does_not_show_the_token_hash(self) -> None:
        r"""Test that the hash of the token cannot reach a log through the repr."""

        # Setup
        # ===========================================================
        invitation = make_invitation(token_hash='secret_hash')  # noqa: S106

        # Exercise
        # ===========================================================
        output = repr(invitation)

        # Verify
        # ===========================================================
        assert 'secret_hash' not in output

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_the_token_hash_is_unique(self, session: Session) -> None:
        r"""Test that a second invitation with the same token hash is rejected."""

        # Setup
        # ===========================================================
        session.add_all([make_invitation(), make_invitation()])

        # Exercise
        # ===========================================================
        with pytest.raises(IntegrityError) as exc_info:
            session.commit()

        # Verify
        # ===========================================================
        assert 'UNIQUE constraint failed' in exc_info.exconly()

        # Clean up - None
        # ===========================================================


class TestWebLogin:
    r"""Tests of the table `web_login`."""

    def test_a_successful_and_a_rejected_login_are_recorded(self, session: Session) -> None:
        r"""Test that both kinds of logins of an unknown identity are saved."""

        # Setup
        # ===========================================================
        rejected_at = datetime(2026, 1, 2, 13, 0, 0, tzinfo=UTC)
        session.add_all(
            [
                make_web_login(),
                make_web_login(success=False, error_code='no_invitation', logged_in_at=rejected_at),
            ]
        )

        # Exercise
        # ===========================================================
        session.commit()

        # Verify
        # ===========================================================
        query = select(WebLogin.success, WebLogin.error_code).order_by(WebLogin.logged_in_at)
        web_logins = [tuple(row) for row in session.execute(query)]

        assert web_logins == [(True, None), (False, 'no_invitation')]

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    @pytest.mark.parametrize(
        ('success', 'error_code'),
        [
            pytest.param(True, 'no_invitation', id='success with an error code'),
            pytest.param(False, None, id='failure with no error code'),
        ],
    )
    def test_success_and_error_code_must_agree(
        self, session: Session, success: bool, error_code: str | None
    ) -> None:
        r"""Test that a record where `success` and `error_code` do not agree is rejected."""

        # Setup
        # ===========================================================
        session.add(make_web_login(success=success, error_code=error_code))

        # Exercise
        # ===========================================================
        with pytest.raises(IntegrityError) as exc_info:
            session.commit()

        # Verify
        # ===========================================================
        assert 'CHECK constraint failed' in exc_info.exconly()

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_a_login_is_recorded_once(self, session: Session) -> None:
        r"""Test that a second record of the same login of an identity is rejected."""

        # Setup
        # ===========================================================
        session.add_all([make_web_login(), make_web_login()])

        # Exercise
        # ===========================================================
        with pytest.raises(IntegrityError) as exc_info:
            session.commit()

        # Verify
        # ===========================================================
        assert 'UNIQUE constraint failed' in exc_info.exconly()

        # Clean up - None
        # ===========================================================

    def test_the_repr_does_not_show_personal_data(self) -> None:
        r"""Test that the personal data of a login cannot reach a log through the repr."""

        # Setup
        # ===========================================================
        web_login = make_web_login()
        web_login.subject = 'ada_subject'
        web_login.user_agent = 'ada_browser'

        # Exercise
        # ===========================================================
        output = repr(web_login)

        # Verify
        # ===========================================================
        assert 'ada_subject' not in output, 'output contains subject'
        assert 'ada_browser' not in output, 'output contains user_agent'

        # Clean up - None
        # ===========================================================
