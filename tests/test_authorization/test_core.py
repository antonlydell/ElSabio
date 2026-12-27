# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `authorization.core`."""

# Standard library
from collections.abc import Mapping
from typing import Any
from uuid import UUID

# Third party
import pytest

# Local
from elsabio.authorization import (
    Action,
    Decision,
    Resource,
    Subject,
    decide,
    subject_from_user,
)
from elsabio.models import CustomRole, SuperuserRole, User, UserType

USER_ID = '5f0c4d0e-6a0f-4a53-9c1b-0e8f3f7f2b11'
VIEW = Action(name='view')
TARIFF_PAGE = Resource(type='page', id='tariff')


class PermitInOfficeHours:
    r"""A decision point that permits each request with the context `office_hours`."""

    def evaluate(
        self,
        subject: Subject,  # noqa: ARG002
        action: Action,  # noqa: ARG002
        resource: Resource,  # noqa: ARG002
        context: Mapping[str, Any],
    ) -> Decision:
        r"""Permit the request if it is made in office hours."""

        return Decision(decision=context.get('office_hours', False))


@pytest.fixture
def user() -> User:
    r"""An agent with the Superuser role and one custom role."""

    return User(
        user_id=UUID(USER_ID),
        user_type=UserType.AGENT,
        role=SuperuserRole,
        custom_roles={'Economist': CustomRole(name='Economist', rank=1)},
    )


# =================================================================================================
# Tests
# =================================================================================================


class TestSubjectFromUser:
    r"""Tests of the function `subject_from_user`."""

    def test_the_subject_describes_the_user(self, user: User) -> None:
        r"""Test that the subject has the type, the ID and the roles of the user."""

        # Setup
        # ===========================================================
        subject_exp = Subject(
            type='agent',
            id=USER_ID,
            properties={'role': 'Superuser', 'rank': 3, 'custom_roles': ['Economist']},
        )

        # Exercise
        # ===========================================================
        subject = subject_from_user(user)

        # Verify
        # ===========================================================
        assert subject == subject_exp

        # Clean up - None
        # ===========================================================


class TestDecide:
    r"""Tests of the function `decide`."""

    @pytest.mark.parametrize(
        ('context', 'decision_exp'),
        [
            pytest.param({'office_hours': True}, True, id='permitted'),
            pytest.param({'office_hours': False}, False, id='denied'),
            pytest.param(None, False, id='no context'),
        ],
    )
    def test_the_decision_point_decides(
        self, user: User, context: dict[str, Any] | None, decision_exp: bool
    ) -> None:
        r"""Test that the decision of the decision point is returned for a logged-in user."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        decision = decide(
            PermitInOfficeHours(), user=user, action=VIEW, resource=TARIFF_PAGE, context=context
        )

        # Verify
        # ===========================================================
        assert decision.decision is decision_exp

        # Clean up - None
        # ===========================================================

    def test_a_request_with_no_user_is_denied(self) -> None:
        r"""Test that a request with no user is denied when the decision point would permit it."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        decision = decide(
            PermitInOfficeHours(),
            user=None,
            action=VIEW,
            resource=TARIFF_PAGE,
            context={'office_hours': True},
        )

        # Verify
        # ===========================================================
        assert decision.decision is False

        # Clean up - None
        # ===========================================================
