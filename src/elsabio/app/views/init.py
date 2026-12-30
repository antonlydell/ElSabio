# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The views of the init page."""

# Third party
import streamlit as st

# Local
from elsabio.app.components import ICON_SUCCESS, ICON_WARNING, operation_error
from elsabio.core import OperationResult
from elsabio.database import ALREADY_INITIALIZED, URL, Session, init


def title() -> None:
    r"""Render the title view of the init page."""

    st.title('Initialize ElSabio')
    st.divider()


@st.cache_resource
def _init_database(_session: Session, db_url: str | URL) -> OperationResult:  # noqa: ARG001
    r"""Initialize the database once for each database url.

    Parameters
    ----------
    _session : elsabio.db.Session
        An active session to the database to initialize.

    db_url : str or elsabio.db.URL
        The database url of the database. The key of the cache.

    Returns
    -------
    elsabio.core.OperationResult
        The result of initializing the database.
    """

    return init(session=_session)


def initialize(session: Session, db_url: str | URL) -> None:
    r"""Render the initialize view of the init page.

    Create the tables and add the default data. Warn the
    user if the database is already initialized.

    Parameters
    ----------
    session : elsabio.db.Session
        An active session to the database to initialize.

    db_url : str or elsabio.db.URL
        The database url of the database being initialized.
    """

    result = _init_database(session, db_url=db_url)

    if result.ok:
        st.success(f'Successfully initialized database : "{db_url}"!', icon=ICON_SUCCESS)
        return

    _init_database.clear()  # A new run of the page must try again.

    if result.code == ALREADY_INITIALIZED:
        st.warning(f'Database "{db_url}" is already initialized!', icon=ICON_WARNING)
    else:
        operation_error(result)
