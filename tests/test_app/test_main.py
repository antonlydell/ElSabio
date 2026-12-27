# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Wiring tests for the router, the sidebar and the pages that belong to no module."""

# Third party
from streamlit.testing.v1 import AppTest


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
