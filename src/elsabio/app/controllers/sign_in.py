# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The page controller of the sign in page."""

# Third party
import streamlit as st

# Local
from elsabio.app.components import ICON_INFO

# The key of the container of the sign in page.
SIGN_IN_KEY = 'sign-in-container'


def controller(is_authenticated: bool = False) -> None:  # noqa: ARG001
    r"""Render the sign in page.

    Parameters
    ----------
    is_authenticated : bool, default False
        True if the user is logged in and False otherwise.
        Does not affect the page while login is not available.
    """

    with st.container(border=True, key=SIGN_IN_KEY):
        st.title('ElSabio ⚡')
        st.info('Login is not available yet.', icon=ICON_INFO)
