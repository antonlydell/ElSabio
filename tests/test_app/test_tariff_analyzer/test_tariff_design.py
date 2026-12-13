# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Wiring tests for the page `app._pages.tariff_analyzer.tariff_design`

The page is reached the way a user reaches it: the app is started from its router and the page
is selected in the navigation. A page that is not part of the navigation of the signed in user
cannot be selected, and the router then falls back to its default page, Sign in.

The one exception is :class:`TestTariffDesignPageGuard`, which runs the page from a router that
does not gate it, to prove the guard of the page itself.
"""

# Standard library
from datetime import datetime
from pathlib import Path

# Third party
import pandas as pd
import pytest
import streamlit_passwordless as stp
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Selectbox

# Local
from elsabio.app import APP_PATH
from elsabio.app.components import query_param_key
from elsabio.app.controllers.sign_in import SIGN_IN_KEY
from elsabio.app.state import QueryParam
from elsabio.app.views.tariff_analyzer.tariff_design import (
    NO_TARIFFS_DEFINED,
    TARIFF_NOT_FOUND,
    TariffDesignTab,
)
from elsabio.models.tariff_analyzer import TariffDataFrameModel
from tests.config import APP_TEST_TIMEOUT, BUSINESS_TIMEZONE
from tests.test_app.apptest import address_value, column_timezone, switch_tab

PAGE = '_pages/tariff_analyzer/tariff_design.py'
TITLE = 'Tariff Design'

# A page router that always includes the Tariff Design page regardless of the role of the user.
ROUTER_WITH_PAGE_ALWAYS_INCLUDED = """\
import streamlit as st

from elsabio.app._pages import Pages

pages = [st.Page(page=Pages.TARIFF_DESIGN, default=True), st.Page(page=Pages.SIGN_IN)]
st.navigation(pages, position='hidden').run()
"""


@pytest.fixture
def page_always_included_in_router(tmp_path: Path) -> AppTest:
    r"""An app test that runs the Tariff Design page from a router that always includes it.

    The page is run from :data:`ROUTER_WITH_PAGE_ALWAYS_INCLUDED`, which includes the page regardless of
    the role of the user. The real app excludes the page from the router if the user does not have a
    role of sufficient rank. This way it is possible to test that the @authorized gate on the page
    works as intended.

    The pages of the test app are symlinked to the actual pages of the app to make the page
    and its redirect to the Sign in page resolve their pages as they do in the real app.

    Returns
    -------
    streamlit.testing.v1.AppTest
        The app test of the Tariff Design page.
    """

    (tmp_path / '_pages').symlink_to(APP_PATH.parent / '_pages', target_is_directory=True)
    router_path = tmp_path / 'router.py'
    router_path.write_text(ROUTER_WITH_PAGE_ALWAYS_INCLUDED)

    return AppTest.from_file(str(router_path), default_timeout=APP_TEST_TIMEOUT)


def open_tariff_design_page(at: AppTest, user: stp.User, **query_params: str) -> AppTest:
    r"""Sign in `user` and open the Tariff Design page from the navigation of the app.

    Parameters
    ----------
    at : streamlit.testing.v1.AppTest
        The app test of the web app.

    user : streamlit_passwordless.User
        The user to sign in.

    **query_params : str
        The query parameters of the address of the page.

    Returns
    -------
    streamlit.testing.v1.AppTest
        `at` after the page has been run.
    """

    at.session_state[stp.SK_USER] = user
    at.query_params.update(query_params)

    return at.switch_page(PAGE).run()


def page_rendered(at: AppTest) -> bool:
    r"""Check if the Tariff Design page was rendered."""

    return TITLE in {t.value for t in at.title}


def info_text(at: AppTest) -> str:
    r"""Get the text of all info messages that were rendered."""

    return ' '.join(i.value for i in at.info)


def landed_on_sign_in(at: AppTest) -> bool:
    r"""Check if the signed in user landed on the Sign in page."""

    return any(c.key == SIGN_IN_KEY for c in at.container)


def tariff_selector(at: AppTest) -> Selectbox[str]:
    r"""Get the selectbox of the Tariff Design page that selects the tariff.

    Parameters
    ----------
    at : streamlit.testing.v1.AppTest
        The app test with the Tariff Design page open.

    Returns
    -------
    streamlit.testing.v1.element_tree.Selectbox[str]
        The selectbox, looked up by the key that binds it to the address of the page.
    """

    return at.selectbox(key=query_param_key(QueryParam.TARIFF_ID))


def warning_text(at: AppTest) -> str:
    r"""Get the text of all warnings that were rendered."""

    return ' '.join(w.value for w in at.warning)


# =================================================================================================
# Tests
# =================================================================================================


class TestTariffDesignPageAccess:
    r"""Tests of who may reach the Tariff Design page."""

    @pytest.mark.parametrize('fixture_name', ['superuser', 'admin'])
    def test_a_superuser_and_an_admin_reach_the_page_from_the_navigation(
        self, app: AppTest, fixture_name: str, request: pytest.FixtureRequest
    ) -> None:
        r"""Test that a Superuser, and an Admin by rank, reach the page from the navigation."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = open_tariff_design_page(app, user=request.getfixturevalue(fixture_name))

        # Verify
        # ===========================================================
        rendered = page_rendered(at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert rendered, 'rendered is False'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize('fixture_name', ['user', 'viewer'])
    def test_a_user_and_a_viewer_land_on_sign_in(
        self,
        app: AppTest,
        fixture_name: str,
        request: pytest.FixtureRequest,
    ) -> None:
        r"""Test that a User and a Viewer who open the address of the page land on Sign in."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = open_tariff_design_page(app, user=request.getfixturevalue(fixture_name))

        # Verify
        # ===========================================================
        rendered = page_rendered(at)
        on_sign_in = landed_on_sign_in(at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert not rendered, 'rendered is True'
        assert on_sign_in, 'on_sign_in is False'

        # Clean up - None
        # ===========================================================


@pytest.mark.usefixtures('app')
class TestTariffDesignPageGuard:
    r"""Tests of the guard of the Tariff Design page itself, without the gate of the router."""

    @pytest.mark.parametrize('fixture_name', ['user', 'viewer'])
    def test_a_user_and_a_viewer_are_redirected_to_sign_in(
        self,
        page_always_included_in_router: AppTest,
        fixture_name: str,
        request: pytest.FixtureRequest,
    ) -> None:
        r"""Test that the page redirects a User and a Viewer to Sign in."""

        # Setup
        # ===========================================================
        at = page_always_included_in_router
        at.session_state[stp.SK_USER] = request.getfixturevalue(fixture_name)

        # Exercise
        # ===========================================================
        at.run()

        # Verify
        # ===========================================================
        rendered = page_rendered(at)
        on_sign_in = landed_on_sign_in(at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert not rendered, 'rendered is True'
        assert on_sign_in, 'on_sign_in is False'

        # Clean up - None
        # ===========================================================

    def test_a_superuser_gets_the_page(
        self, page_always_included_in_router: AppTest, superuser: stp.User
    ) -> None:
        r"""Test that the page lets a Superuser through."""

        # Setup
        # ===========================================================
        at = page_always_included_in_router
        at.session_state[stp.SK_USER] = superuser

        # Exercise
        # ===========================================================
        at.run()

        # Verify
        # ===========================================================
        rendered = page_rendered(at)
        on_sign_in = landed_on_sign_in(at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert rendered, 'rendered is False'
        assert not on_sign_in, 'on_sign_in is True'

        # Clean up - None
        # ===========================================================


class TestTariffDesignPageWithoutTariffs:
    r"""Tests of the Tariff Design page when no tariffs are defined."""

    def test_the_missing_tariffs_are_explained(self, app: AppTest, superuser: stp.User) -> None:
        r"""Test that the page explains that there are no tariffs to work with."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = open_tariff_design_page(app, user=superuser)

        # Verify
        # ===========================================================
        messages = info_text(at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert NO_TARIFFS_DEFINED.strip() in messages, 'messages does not explain the empty state'
        assert not at.dataframe, 'at.dataframe is not empty'

        # Clean up - None
        # ===========================================================


@pytest.mark.usefixtures('tariffs')
class TestTariffList:
    r"""Tests for the list of the tariffs of the Tariff Design page."""

    def test_last_edited_at_col_is_shown_in_the_business_timezone(
        self, app: AppTest, superuser: stp.User
    ) -> None:
        r"""Test that the last_edited_at column is rendered in the business timezone.

        The column is rendered in the business timezone, but the underlying values
        are not converted from their original UTC timezone.
        """

        # Setup
        # ===========================================================
        timestamps_in_utc_exp = [
            pd.Timestamp(datetime(2026, 7, 15, 22, 30, 0), tz='UTC'),
            pd.Timestamp(datetime(2026, 1, 10, 9, 15, 0), tz='UTC'),
        ]

        # Exercise
        # ===========================================================
        at = open_tariff_design_page(app, user=superuser)

        # Verify
        # ===========================================================
        df = at.dataframe[0].value
        timestamps_in_utc = df[TariffDataFrameModel.c_last_edited_at].tolist()
        timezone = column_timezone(at.dataframe[0], column=TariffDataFrameModel.c_last_edited_at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert timestamps_in_utc == timestamps_in_utc_exp, (
            'timestamps_in_utc is not the stored UTC timestamps'
        )
        assert timezone == BUSINESS_TIMEZONE, f'timezone is not the business timezone: {timezone}'

        # Clean up - None
        # ===========================================================

    def test_valid_until_is_the_last_day_the_tariff_is_valid(
        self, app: AppTest, superuser: stp.User
    ) -> None:
        r"""Test that *valid until* is inclusive and empty for an open-ended tariff."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = open_tariff_design_page(app, user=superuser)

        # Verify
        # ===========================================================
        valid_until = at.dataframe[0].value[TariffDataFrameModel.c_validity_end]

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert valid_until.iloc[0] == pd.Timestamp(2026, 12, 31), (
            'valid_until.iloc[0] is not the last valid day'
        )
        assert pd.isna(valid_until.iloc[1]), 'valid_until.iloc[1] is not missing'

        # Clean up - None
        # ===========================================================


@pytest.mark.usefixtures('tariffs')
class TestTariffDesignPageSelection:
    r"""Tests for the selected tariff and the active tab carried in the address of the page."""

    def test_no_tariff_in_the_address_selects_the_first_tariff(
        self, app: AppTest, superuser: stp.User
    ) -> None:
        r"""Test that a plain visit selects the first tariff without a warning."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = open_tariff_design_page(app, user=superuser)

        # Verify
        # ===========================================================
        selected_tariff = tariff_selector(at).value
        tariff_id_in_address = address_value(at, QueryParam.TARIFF_ID)
        warnings = warning_text(at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert selected_tariff == 'Tariff A', 'selected_tariff is not the first tariff'
        assert tariff_id_in_address == '1', 'tariff_id_in_address is not the first tariff'
        assert TARIFF_NOT_FOUND.strip() not in warnings, 'warnings has the not found warning'

        # Clean up - None
        # ===========================================================

    def test_an_unknown_tariff_is_warned_about(self, app: AppTest, superuser: stp.User) -> None:
        r"""Test that an address that names no tariff warns and selects the first tariff."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = open_tariff_design_page(app, user=superuser, tariff_id='999')

        # Verify
        # ===========================================================
        warnings = warning_text(at)
        selected_tariff = tariff_selector(at).value
        tariff_id_in_address = address_value(at, QueryParam.TARIFF_ID)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert TARIFF_NOT_FOUND.strip() in warnings, 'warnings does not have the not found warning'
        assert selected_tariff == 'Tariff A', 'selected_tariff is not the first tariff'
        assert tariff_id_in_address == '1', 'tariff_id_in_address is not the first tariff'

        # Clean up - None
        # ===========================================================

    def test_the_tariff_and_tab_of_the_address_are_selected(
        self, app: AppTest, superuser: stp.User
    ) -> None:
        r"""Test that a bookmarked address opens with its tariff and tab selected."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = open_tariff_design_page(app, user=superuser, tariff_id='2', tab='price-matrix')

        # Verify
        # ===========================================================
        selected_tariff = tariff_selector(at).value
        tariff_id_in_address = address_value(at, QueryParam.TARIFF_ID)
        tab_in_address = address_value(at, QueryParam.TAB)
        warnings = warning_text(at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert selected_tariff == 'Tariff B', 'selected_tariff is not the tariff of the address'
        assert tariff_id_in_address == '2', 'tariff_id_in_address is not the bookmarked tariff'
        assert tab_in_address == 'price-matrix', 'tab_in_address is not the bookmarked tab'
        assert not warnings, f'warnings is not empty: {warnings}'

        # Clean up - None
        # ===========================================================

    def test_changing_the_tariff_updates_the_address(
        self, app: AppTest, superuser: stp.User
    ) -> None:
        r"""Test that selecting another tariff carries it in the address of the page."""

        # Setup
        # ===========================================================
        at = open_tariff_design_page(app, user=superuser)

        # Exercise
        # ===========================================================
        tariff_selector(at).select('Tariff B').run()

        # Verify
        # ===========================================================
        selected_tariff = tariff_selector(at).value
        tariff_id_in_address = address_value(at, QueryParam.TARIFF_ID)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert selected_tariff == 'Tariff B', 'selected_tariff is not the chosen tariff'
        assert tariff_id_in_address == '2', 'tariff_id_in_address is not the chosen tariff'

        # Clean up - None
        # ===========================================================

    def test_switching_to_another_tab_updates_the_address(
        self, app: AppTest, superuser: stp.User
    ) -> None:
        r"""Test that switching to another tab opens it and carries it in the address."""

        # Setup
        # ===========================================================
        at = open_tariff_design_page(app, user=superuser)

        # Exercise
        # ===========================================================
        switch_tab(at, key=query_param_key(QueryParam.TAB), label=TariffDesignTab.PALETTE.label)

        # Verify
        # ===========================================================
        tab_in_address = address_value(at, QueryParam.TAB)
        messages = info_text(at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert tab_in_address == 'palette', 'tab_in_address is not the new tab'
        assert TariffDesignTab.PALETTE.description in messages, (
            'messages does not have the content of the new tab'
        )

        # Clean up - None
        # ===========================================================

    def test_switching_back_to_the_first_tab_updates_the_address(
        self, app: AppTest, superuser: stp.User
    ) -> None:
        r"""Test that switching back to the first tab carries it in the address."""

        # Setup
        # ===========================================================
        at = open_tariff_design_page(app, user=superuser)
        switch_tab(at, key=query_param_key(QueryParam.TAB), label=TariffDesignTab.PALETTE.label)

        # Exercise
        # ===========================================================
        switch_tab(at, key=query_param_key(QueryParam.TAB), label=TariffDesignTab.DETAILS.label)

        # Verify
        # ===========================================================
        tab_in_address = address_value(at, QueryParam.TAB)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert tab_in_address == 'details', 'tab_in_address is not the first tab'

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize(
        ('query_params', 'open_tab', 'closed_tab'),
        [
            ({}, TariffDesignTab.DETAILS, TariffDesignTab.PRICE_MATRIX),
            ({'tab': 'price-matrix'}, TariffDesignTab.PRICE_MATRIX, TariffDesignTab.DETAILS),
        ],
        ids=['default-tab', 'tab-of-the-address'],
    )
    def test_only_the_open_tab_is_rendered(
        self,
        app: AppTest,
        superuser: stp.User,
        query_params: dict[str, str],
        open_tab: TariffDesignTab,
        closed_tab: TariffDesignTab,
    ) -> None:
        r"""Test that the content of a tab is only rendered while the tab is open.

        ``st.tabs`` runs the body of every tab on each rerun. The tabs that
        are closed should not have any content written into them.
        """

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        at = open_tariff_design_page(app, user=superuser, **query_params)

        # Verify
        # ===========================================================
        messages = info_text(at)

        assert not at.exception, f'at.exception is not empty: {at.exception}'
        assert open_tab.description in messages, 'messages does not have the open tab'
        assert closed_tab.description not in messages, 'messages has a closed tab'

        # Clean up - None
        # ===========================================================
