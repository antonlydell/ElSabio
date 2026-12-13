# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The selection state of a page carried in the address of the page.

The selection is carried in the address rather than in the session state.
A page is then linkable and shareable, and it keeps the selection after a browser refresh.
"""

# Standard library
from enum import StrEnum

# Third party
import streamlit as st


class QueryParam(StrEnum):
    r"""The query parameters that carry the selection state of a page.

    Members
    -------
    TAB
        The active tab of a page.

    TARIFF_ID
        The selected tariff.
    """

    TAB = 'tab'
    TARIFF_ID = 'tariff_id'


def get_query_param(param: QueryParam) -> str | None:
    r"""Get the value of a query parameter from the address of the current page.

    Parameters
    ----------
    param : elsabio.app.state.QueryParam
        The query parameter to get the value of.

    Returns
    -------
    str or None
        The value of `param` and None if `param` is not part of the address.
    """

    return st.query_params.get(param)


def set_query_param(param: QueryParam, value: str) -> None:
    r"""Set the value of a query parameter in the address of the current page.

    Parameters
    ----------
    param : elsabio.app.state.QueryParam
        The query parameter to set the value of.

    value : str
        The value to set.
    """

    st.query_params[param] = value
