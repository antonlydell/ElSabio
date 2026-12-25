# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The logged-in user of the web app."""

# Third party
import streamlit as st

# Local
from elsabio.models import User

# The session state key of the logged-in user. A user under this key is logged in.
SK_USER = 'elsabio-user'


def get_current_user() -> User | None:
    r"""Get the logged-in user from the session state.

    Returns
    -------
    elsabio.models.User or None
        The logged-in user and None if no user is logged in.
    """

    user: User | None = st.session_state.get(SK_USER)

    return user


def authenticated(user: User | None = None) -> tuple[bool, User | None]:
    r"""Check if a user is logged in.

    Parameters
    ----------
    user : elsabio.models.User or None, default None
        The user to check. If None the user is loaded from the session state.

    Returns
    -------
    is_authenticated : bool
        True if the user is logged in and False otherwise.

    user : elsabio.models.User or None
        The logged-in user and None if no user is logged in.
    """

    user = get_current_user() if user is None else user

    return user is not None, user
