# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Sidebar components."""

# Third party
import streamlit as st

# Local
from elsabio.app.components.text import user_info_text
from elsabio.models import User


def sidebar(user: User | None) -> None:
    r"""Render the sidebar.

    Parameters
    ----------
    user : elsabio.models.User or None
        The logged-in user. If None no user is logged in and the sidebar is not rendered.
    """

    if user is None:
        return

    with st.sidebar:
        user_info_text(user=user)
