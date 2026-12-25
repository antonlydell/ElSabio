# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `models.core`."""

# Standard library
from uuid import UUID

# Third party
import pytest

# Local
from elsabio.models import (
    DEFAULT_ROLES,
    AdminRole,
    PendingRole,
    Role,
    SuperuserRole,
    User,
    UserRole,
    ViewerRole,
)

USER_ID = UUID('5f0c4d0e-6a0f-4a53-9c1b-0e8f3f7f2b11')

# =================================================================================================
# Tests
# =================================================================================================


class TestDefaultRoles:
    r"""Tests of the default roles."""

    def test_names_and_ranks(self) -> None:
        r"""Test that the default roles have the names and the ranks of the domain."""

        # Setup
        # ===========================================================
        roles_exp = [('Pending', 0), ('Viewer', 1), ('User', 2), ('Superuser', 3), ('Admin', 4)]

        # Exercise
        # ===========================================================
        roles = [(role.name, role.rank) for role in DEFAULT_ROLES]

        # Verify
        # ===========================================================
        assert roles == roles_exp

        # Clean up - None
        # ===========================================================


class TestUserIsAuthorized:
    r"""Tests of the method `User.is_authorized`."""

    @pytest.mark.parametrize(
        ('user_role', 'required_role', 'authorized_exp'),
        [
            pytest.param(PendingRole, None, True, id='no required role'),
            pytest.param(PendingRole, PendingRole, True, id='Pending for Pending'),
            pytest.param(PendingRole, ViewerRole, False, id='Pending for Viewer'),
            pytest.param(ViewerRole, UserRole, False, id='Viewer for User'),
            pytest.param(UserRole, SuperuserRole, False, id='User for Superuser'),
            pytest.param(SuperuserRole, SuperuserRole, True, id='Superuser for Superuser'),
            pytest.param(SuperuserRole, AdminRole, False, id='Superuser for Admin'),
            pytest.param(AdminRole, SuperuserRole, True, id='Admin for Superuser'),
            pytest.param(
                AdminRole, Role(name='Admin', rank=5), False, id='same name with a higher rank'
            ),
        ],
    )
    def test_the_rank_decides(
        self, user_role: Role, required_role: Role | None, authorized_exp: bool
    ) -> None:
        r"""Test that a role of the same or a higher rank than the required role is authorized."""

        # Setup
        # ===========================================================
        user = User(user_id=USER_ID, role=user_role)

        # Exercise
        # ===========================================================
        authorized = user.is_authorized(role=required_role)

        # Verify
        # ===========================================================
        assert authorized is authorized_exp

        # Clean up - None
        # ===========================================================
