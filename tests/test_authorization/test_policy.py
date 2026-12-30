# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `authorization.policy`."""

# Standard library
from typing import Any

# Third party
import pytest

# Local
from elsabio.authorization import Action, RankPolicy, Resource, Subject
from elsabio.models import SuperuserRole

VIEW = Action(name='view')
TARIFF_PAGE = Resource(type='page', id='tariff')


@pytest.fixture
def policy() -> RankPolicy:
    r"""A policy with one rule: to view the tariff page requires the Superuser role."""

    return RankPolicy(rules={('page', 'tariff', 'view'): SuperuserRole})


# =================================================================================================
# Tests
# =================================================================================================


class TestRankPolicy:
    r"""Tests of the class `RankPolicy`."""

    @pytest.mark.parametrize(
        ('subject_type', 'properties', 'action', 'resource', 'decision_exp'),
        [
            pytest.param('human', {'rank': 2}, VIEW, TARIFF_PAGE, False, id='lower rank'),
            pytest.param('human', {'rank': 3}, VIEW, TARIFF_PAGE, True, id='same rank'),
            pytest.param('human', {'rank': 4}, VIEW, TARIFF_PAGE, True, id='higher rank'),
            pytest.param('machine', {'rank': 3}, VIEW, TARIFF_PAGE, True, id='machine'),
            pytest.param('human', {}, VIEW, TARIFF_PAGE, False, id='no rank'),
            pytest.param(
                'human', {'rank': 4}, Action(name='edit'), TARIFF_PAGE, False, id='unknown action'
            ),
            pytest.param(
                'human',
                {'rank': 4},
                VIEW,
                Resource(type='page', id='other'),
                False,
                id='unknown resource id',
            ),
            pytest.param(
                'human',
                {'rank': 4},
                VIEW,
                Resource(type='tariff', id='tariff'),
                False,
                id='unknown resource type',
            ),
        ],
    )
    def test_the_rank_decides_and_no_rule_is_denied(
        self,
        policy: RankPolicy,
        subject_type: str,
        properties: dict[str, Any],
        action: Action,
        resource: Resource,
        decision_exp: bool,
    ) -> None:
        r"""Test that the rank decides and that a request with no rule is denied."""

        # Setup
        # ===========================================================
        subject = Subject(type=subject_type, id='1', properties=properties)

        # Exercise
        # ===========================================================
        decision = policy.evaluate(subject=subject, action=action, resource=resource, context={})

        # Verify
        # ===========================================================
        assert decision.decision is decision_exp

        # Clean up - None
        # ===========================================================
