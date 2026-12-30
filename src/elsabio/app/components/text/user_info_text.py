# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The user info text component."""

# Third party
import streamlit as st

# Local
from elsabio.models import User


def user_info_text(user: User) -> None:
    r"""Render the display name and the role of the logged-in user.

    Parameters
    ----------
    user : elsabio.models.User
        The logged-in user.
    """

    user_info = f"""\
## Welcome 👋
👨🏻‍💻 **User :** {user.displayname or 'Unknown user'}  
🔑 **Role :** {user.role.name}
"""  # noqa: W291

    st.markdown(user_info)
