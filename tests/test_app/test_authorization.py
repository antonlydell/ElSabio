# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Wiring tests for the module `app.authorization`."""

# Standard library
from collections.abc import Mapping
from importlib import import_module
from typing import Any

# Third party
import pytest
from streamlit.testing.v1 import AppTest

# Local
from elsabio.app.authentication import SK_USER
from elsabio.authorization import Action, Decision, Resource, Subject
from elsabio.models import User
from tests.config import APP_TEST_TIMEOUT

# An app with one guarded function, whose argument names the page to ask for access to.
APP_WITH_A_GUARDED_FUNCTION = """\
import streamlit as st

from elsabio.app._pages import VIEW, Pages, page_resource
from elsabio.app.authorization import authorized, evaluate


def context_of(page):
    return {'page': page.name}


@authorized(action=VIEW, resource=page_resource, context=context_of)
def render(page):
    st.text(f'rendered {page.name}')
    return page.name


for page in (Pages.HOME, Pages.TARIFF_DESIGN, Pages.INIT):
    st.code(f'{page.name} returned {render(page)}')
    decision = evaluate(action=VIEW, resource=page_resource(page))
    st.markdown(f'{page.name} evaluated {decision.decision}')
"""


class PermitTariffDesignInContext:
    r"""A decision point that permits only a request whose context names Tariff Design."""

    def evaluate(
        self,
        subject: Subject,  # noqa: ARG002
        action: Action,  # noqa: ARG002
        resource: Resource,  # noqa: ARG002
        context: Mapping[str, Any],
    ) -> Decision:
        r"""Permit the request if its context names the Tariff Design page."""

        return Decision(decision=context.get('page') == 'TARIFF_DESIGN')


@pytest.fixture
def guarded_app(app: AppTest) -> AppTest:  # noqa: ARG001
    r"""An app test of the app with a guarded function, configured as the ElSabio web app."""

    return AppTest.from_string(APP_WITH_A_GUARDED_FUNCTION, default_timeout=APP_TEST_TIMEOUT)


# =================================================================================================
# Tests
# =================================================================================================


class TestAuthorized:
    r"""Tests of the decorator `authorized` and the function `evaluate`."""

    def test_the_resource_comes_from_the_arguments(self, guarded_app: AppTest, user: User) -> None:
        r"""Test that the function runs only for the page that a User has access to."""

        # Setup
        # ===========================================================
        at = guarded_app
        at.session_state[SK_USER] = user

        # Exercise
        # ===========================================================
        at.run()

        # Verify
        # ===========================================================
        rendered = [t.value for t in at.text]

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert rendered == ['rendered HOME'], 'rendered is not only Home'

        # Clean up - None
        # ===========================================================

    def test_a_denied_call_returns_none(self, guarded_app: AppTest, user: User) -> None:
        r"""Test that the call returns the value of the function, or None when it is denied."""

        # Setup
        # ===========================================================
        at = guarded_app
        at.session_state[SK_USER] = user

        # Exercise
        # ===========================================================
        at.run()

        # Verify
        # ===========================================================
        returned = [c.value for c in at.code]

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert returned == [
            'HOME returned HOME',
            'TARIFF_DESIGN returned None',
            'INIT returned None',
        ], 'returned is incorrect'

        # Clean up - None
        # ===========================================================

    def test_evaluate_decides_about_the_logged_in_user(
        self, guarded_app: AppTest, user: User
    ) -> None:
        r"""Test that a User may view Home only. The page Init has no rule, so it is denied."""

        # Setup
        # ===========================================================
        at = guarded_app
        at.session_state[SK_USER] = user

        # Exercise
        # ===========================================================
        at.run()

        # Verify
        # ===========================================================
        evaluated = [m.value for m in at.markdown]

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert evaluated == [
            'HOME evaluated True',
            'TARIFF_DESIGN evaluated False',
            'INIT evaluated False',
        ], 'evaluated is incorrect'

        # Clean up - None
        # ===========================================================

    def test_the_decision_point_gets_the_context_from_the_arguments(
        self, guarded_app: AppTest, user: User, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        r"""Test that the context made from the arguments decides the access."""

        # Setup
        # ===========================================================
        at = guarded_app
        at.session_state[SK_USER] = user
        # The app fixture removes the modules of the app, so import the module that the app will use.
        module = import_module('elsabio.app.authorization')
        monkeypatch.setattr(module, 'pdp', PermitTariffDesignInContext())

        # Exercise
        # ===========================================================
        at.run()

        # Verify
        # ===========================================================
        rendered = [t.value for t in at.text]

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert rendered == ['rendered TARIFF_DESIGN'], 'rendered is not only Tariff Design'

        # Clean up - None
        # ===========================================================

    def test_a_request_with_no_user_is_denied(self, guarded_app: AppTest) -> None:
        r"""Test that the function does not run when no user is logged in."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = guarded_app.run()

        # Verify
        # ===========================================================
        rendered = [t.value for t in at.text]

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert not rendered, f'rendered is not empty: {rendered}'

        # Clean up - None
        # ===========================================================
