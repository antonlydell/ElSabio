# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Helpers that the tests of the web app share."""

# Third party
from streamlit.testing.v1 import AppTest

# Local
from elsabio.app.controllers.sign_in import SIGN_IN_KEY


def landed_on_sign_in(at: AppTest) -> bool:
    r"""Check if the Sign in page was rendered."""

    return any(c.key == SIGN_IN_KEY for c in at.container)
