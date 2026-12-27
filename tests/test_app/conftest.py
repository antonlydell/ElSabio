# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Fixtures for testing the wiring of the ElSabio web app."""

# Standard library
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

# Third party
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

# Local
from elsabio.app import APP_PATH
from elsabio.app._pages import Pages
from elsabio.database import URL, SessionFactory
from elsabio.database.models.tariff_analyzer import Tariff
from elsabio.models import (
    AdminRole,
    PendingRole,
    Role,
    SuperuserRole,
    User,
    UserRole,
    ViewerRole,
)
from tests.config import APP_TEST_TIMEOUT, BUSINESS_TIMEZONE


def _logged_in_user(role: Role) -> User:
    r"""Create a logged-in user with the supplied role."""

    return User(user_id=uuid4(), displayname=f'Ada the {role.name}', role=role)


def _reset_app(monkeypatch: pytest.MonkeyPatch) -> None:
    r"""Remove the modules and the cached data of the app from an earlier test."""

    for module in [name for name in sys.modules if name.startswith('elsabio.app')]:
        monkeypatch.delitem(sys.modules, module, raising=False)

    st.cache_data.clear()


@pytest.fixture
def pending() -> User:
    r"""A logged-in user with the Pending role."""

    return _logged_in_user(role=PendingRole)


@pytest.fixture
def viewer() -> User:
    r"""A logged-in user with the Viewer role."""

    return _logged_in_user(role=ViewerRole)


@pytest.fixture
def user() -> User:
    r"""A logged-in user with the User role."""

    return _logged_in_user(role=UserRole)


@pytest.fixture
def superuser() -> User:
    r"""A logged-in user with the Superuser role."""

    return _logged_in_user(role=SuperuserRole)


@pytest.fixture
def admin() -> User:
    r"""A logged-in user with the Admin role."""

    return _logged_in_user(role=AdminRole)


@pytest.fixture
def app(
    config_file_from_config_env_var: tuple[Path, str, dict[str, Any]],
    initialized_sqlite_db: tuple[SessionFactory, URL],
    monkeypatch: pytest.MonkeyPatch,
) -> AppTest:
    r"""An app test of the ElSabio web app.

    The app is configured by the config file of the environment variable
    ELSABIO_CONFIG_FILE, which points to an initialized database of the test
    that has no Tariff Analyzer data defined unless a fixture like `tariffs`
    adds it. The business timezone of the app is :data:`BUSINESS_TIMEZONE`.
    The modules of the app are removed from the module cache. The data cache of
    Streamlit outlives the modules, so it is cleared too. The resources and the
    cached reference data of the app are then rebuilt for each test.

    Returns
    -------
    streamlit.testing.v1.AppTest
        The app test of the web app.
    """

    config_file_path, config_data_str, _ = config_file_from_config_env_var
    _, db_url = initialized_sqlite_db

    assert db_url.database is not None, 'db_url.database is None'
    assert db_url.database in config_data_str, (
        f'Config file "{config_file_path}" does not point to test database "{db_url}"!'
    )

    _reset_app(monkeypatch)

    config_file_path.write_text(f"timezone = '{BUSINESS_TIMEZONE}'\n{config_data_str}")

    return AppTest.from_file(str(APP_PATH), default_timeout=APP_TEST_TIMEOUT)


@pytest.fixture
def init_page(
    config_file_from_config_env_var: tuple[Path, str, dict[str, Any]],  # noqa: ARG001
    monkeypatch: pytest.MonkeyPatch,
) -> AppTest:
    r"""An app test of the init page with a database that does not exist yet.

    Returns
    -------
    streamlit.testing.v1.AppTest
        The app test of the init page.
    """

    _reset_app(monkeypatch)

    return AppTest.from_file(str(APP_PATH.parent / Pages.INIT), default_timeout=APP_TEST_TIMEOUT)


@pytest.fixture
def tariffs(initialized_sqlite_db: tuple[SessionFactory, URL]) -> tuple[Tariff, Tariff]:
    r"""Two tariffs defined in the database of the app.

    The tariffs are ordered by name. The first tariff is valid for the calendar year
    of 2026 and was last updated at a known timestamp. The second tariff has never been
    updated and is valid from 2027 without an end date.

    Returns
    -------
    first : elsabio.database.models.tariff_analyzer.Tariff
        The first tariff.

    second : elsabio.database.models.tariff_analyzer.Tariff
        The second tariff.
    """

    session_factory, _ = initialized_sqlite_db

    first = Tariff(
        tariff_id=1,
        name='Tariff A',
        currency_id=1,
        validity_start=date(2026, 1, 1),
        validity_end=date(2027, 1, 1),
        created_at=datetime(2025, 11, 1, 8, 0, 0),
        updated_at=datetime(2026, 7, 15, 22, 30, 0),
    )
    second = Tariff(
        tariff_id=2,
        name='Tariff B',
        currency_id=1,
        validity_start=date(2027, 1, 1),
        validity_end=None,
        created_at=datetime(2026, 1, 10, 9, 15, 0),
        updated_at=None,
    )

    with session_factory() as session:
        session.add_all([first, second])
        session.commit()

    return first, second
