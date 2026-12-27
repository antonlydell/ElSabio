# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Wiring tests for the router, the sidebar and the pages that belong to no module."""

# Standard library
from pathlib import Path
from typing import Any
from uuid import uuid4

# Third party
import pytest
from streamlit.testing.v1 import AppTest

# Local
from elsabio.app._pages import Pages
from elsabio.app.authentication import SK_USER
from elsabio.database import URL, SessionFactory
from elsabio.models import PendingRole, User
from tests.test_app.apptest import record_navigation_titles
from tests.test_app.helpers import landed_on_sign_in

HOME_SUBHEADER = 'The Simple Electricity Meter Data Analysis Platform'


def home_rendered(at: AppTest) -> bool:
    r"""Check if the Home page was rendered."""

    return HOME_SUBHEADER in {s.value for s in at.subheader}


# =================================================================================================
# Tests
# =================================================================================================


class TestNavigation:
    r"""Tests of the pages that the router shows in the navigation."""

    @pytest.mark.parametrize(
        ('fixture_name', 'titles_exp'),
        [
            pytest.param('pending', ['Home', 'Sign in'], id='pending'),
            pytest.param('viewer', ['Home', 'Sign in'], id='viewer'),
            pytest.param('user', ['Home', 'Sign in'], id='user'),
            pytest.param('superuser', ['Home', 'Tariff Design', 'Sign in'], id='superuser'),
            pytest.param('admin', ['Home', 'Tariff Design', 'Sign in'], id='admin'),
        ],
    )
    def test_a_role_sees_only_the_pages_that_it_can_view(
        self,
        app: AppTest,
        fixture_name: str,
        titles_exp: list[str],
        request: pytest.FixtureRequest,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        r"""Test that Tariff Design is in the navigation of a Superuser and an Admin only."""

        # Setup
        # ===========================================================
        app.session_state[SK_USER] = request.getfixturevalue(fixture_name)
        navigation_titles = record_navigation_titles(monkeypatch)

        # Exercise
        # ===========================================================
        at = app.run()

        # Verify
        # ===========================================================
        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert navigation_titles == titles_exp, 'navigation_titles is incorrect'

        # Clean up - None
        # ===========================================================

    def test_a_visitor_sees_only_the_sign_in_page(
        self, app: AppTest, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        r"""Test that a person who is not logged in gets no page that requires a role."""

        # Setup
        # ===========================================================
        navigation_titles = record_navigation_titles(monkeypatch)

        # Exercise
        # ===========================================================
        at = app.run()

        # Verify
        # ===========================================================
        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert navigation_titles == ['Sign in'], 'navigation_titles is incorrect'

        # Clean up - None
        # ===========================================================


class TestHomePage:
    r"""Tests of who can reach the Home page."""

    @pytest.mark.parametrize('fixture_name', ['pending', 'viewer', 'user', 'superuser', 'admin'])
    def test_each_role_reaches_the_page(
        self, app: AppTest, fixture_name: str, request: pytest.FixtureRequest
    ) -> None:
        r"""Test that each logged-in user reaches the Home page."""

        # Setup
        # ===========================================================
        app.session_state[SK_USER] = request.getfixturevalue(fixture_name)

        # Exercise
        # ===========================================================
        at = app.switch_page(Pages.HOME).run()

        # Verify
        # ===========================================================
        rendered = home_rendered(at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert rendered, 'rendered is False'

        # Clean up - None
        # ===========================================================

    def test_a_visitor_is_redirected_to_sign_in(self, app: AppTest) -> None:
        r"""Test that a person who is not logged in lands on the Sign in page."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = app.switch_page(Pages.HOME).run()

        # Verify
        # ===========================================================
        rendered = home_rendered(at)
        on_sign_in = landed_on_sign_in(at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert not rendered, 'rendered is True'
        assert on_sign_in, 'on_sign_in is False'

        # Clean up - None
        # ===========================================================


class TestDatabaseConnection:
    r"""Tests of the connection to the database at the start of the app."""

    def test_an_unreachable_database_gives_an_error(
        self,
        app: AppTest,
        config_file_from_config_env_var: tuple[Path, str, dict[str, Any]],
    ) -> None:
        r"""Test that the app tells that it cannot connect to the database."""

        # Setup
        # ===========================================================
        config_file_path, config_data_str, _ = config_file_from_config_env_var
        config_file_path.write_text(
            config_data_str.replace('/ElSabio.db', '/does_not_exist/ElSabio.db')
        )

        # Exercise
        # ===========================================================
        at = app.run()

        # Verify
        # ===========================================================
        errors = [e.value for e in at.error]

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert errors == ['Error connecting to database! Check the logs for more details.'], (
            'errors is incorrect'
        )

        # Clean up - None
        # ===========================================================


class TestInitPage:
    r"""Tests of the page that initializes the database."""

    def test_a_new_database_is_initialized(self, init_page: AppTest) -> None:
        r"""Test that the page tells that the database is initialized."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = init_page.run()

        # Verify
        # ===========================================================
        messages = [s.value for s in at.success]

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert len(messages) == 1, f'messages is incorrect: {messages}'
        assert 'Successfully initialized database' in messages[0], 'messages is incorrect'

        # Clean up - None
        # ===========================================================

    def test_an_initialized_database_gives_a_warning(
        self,
        init_page: AppTest,
        initialized_sqlite_db: tuple[SessionFactory, URL],  # noqa: ARG002
    ) -> None:
        r"""Test that the page tells that the database already has its default data."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = init_page.run()

        # Verify
        # ===========================================================
        messages = [w.value for w in at.warning]

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert len(messages) == 1, f'messages is incorrect: {messages}'
        assert 'is already initialized' in messages[0], 'messages is incorrect'

        # Clean up - None
        # ===========================================================


class TestSignInPage:
    r"""Tests of the Sign in page."""

    def test_the_page_says_that_login_is_not_available(self, app: AppTest) -> None:
        r"""Test that the page shows its title and tells that login is not available yet."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = app.run()

        # Verify
        # ===========================================================
        titles = [t.value for t in at.title]
        messages = [i.value for i in at.info]

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert titles == ['ElSabio ⚡'], 'titles is incorrect'
        assert messages == ['Login is not available yet.'], 'messages is incorrect'

        # Clean up - None
        # ===========================================================


class TestSidebar:
    r"""Tests of the user info in the sidebar."""

    def test_the_display_name_and_the_role_are_shown(self, app: AppTest, superuser: User) -> None:
        r"""Test that the sidebar shows the display name and the role of the user."""

        # Setup
        # ===========================================================
        app.session_state[SK_USER] = superuser

        # Exercise
        # ===========================================================
        at = app.run()

        # Verify
        # ===========================================================
        user_info = at.sidebar.markdown[0].value

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert 'Ada the Superuser' in user_info, 'user_info does not have the display name'
        assert '**Role :** Superuser' in user_info, 'user_info does not have the role'

        # Clean up - None
        # ===========================================================

    def test_a_user_without_a_display_name_is_unknown(self, app: AppTest) -> None:
        r"""Test that a user with no display name is shown as an unknown user."""

        # Setup
        # ===========================================================
        app.session_state[SK_USER] = User(user_id=uuid4(), role=PendingRole)

        # Exercise
        # ===========================================================
        at = app.run()

        # Verify
        # ===========================================================
        user_info = at.sidebar.markdown[0].value

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert 'Unknown user' in user_info, 'user_info does not have the fallback name'

        # Clean up - None
        # ===========================================================
