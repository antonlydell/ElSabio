# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `database.core`."""

# Third party
import pytest
from sqlalchemy import select

# Local
from elsabio.database import URL, SessionFactory, create_session_factory
from elsabio.database.models import Role


class TestCreateSessionFactory:
    r"""Tests of the sessions that the session factory produces."""

    def test_a_query_sees_the_pending_changes(
        self, empty_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that a query finds a model that is added to the session but not flushed."""

        # Setup
        # ===========================================================
        session_factory, _ = empty_sqlite_db

        # Exercise
        # ===========================================================
        with session_factory() as session:
            session.add(Role(name='Auditor', rank=1))
            names = session.scalars(select(Role.name)).all()

        # Verify
        # ===========================================================
        assert names == ['Auditor']

        # Clean up - None
        # ===========================================================

    def test_a_model_is_readable_after_the_session_is_closed(
        self, empty_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that a committed model keeps its values when the session is closed."""

        # Setup
        # ===========================================================
        session_factory, _ = empty_sqlite_db
        role = Role(name='Auditor', rank=1)

        # Exercise
        # ===========================================================
        with session_factory() as session:
            session.add(role)
            session.commit()

        # Verify
        # ===========================================================
        assert role.name == 'Auditor'

        # Clean up - None
        # ===========================================================


class TestEnableSqliteForeignKeys:
    r"""Tests of the foreign key constraints of a new connection to a SQLite database."""

    @pytest.mark.parametrize(
        ('autocommit', 'nr_errors_exp'),
        [
            pytest.param(True, 0, id='pragma takes effect'),
            pytest.param(False, 1, id='pragma is ignored in a transaction'),
        ],
    )
    def test_disabled_constraints_are_logged(
        self, caplog: pytest.LogCaptureFixture, autocommit: bool, nr_errors_exp: int
    ) -> None:
        r"""Test that an error is logged only when SQLite ignores the pragma."""

        # Setup
        # ===========================================================
        session_factory = create_session_factory(
            url='sqlite://', connect_args={'autocommit': autocommit}
        )

        # Exercise
        # ===========================================================
        with session_factory() as session:
            session.connection()

        # Verify
        # ===========================================================
        errors = [r.getMessage() for r in caplog.records if r.levelname == 'ERROR']

        assert len(errors) == nr_errors_exp, f'errors is incorrect: {errors}'
        assert all('foreign key' in e for e in errors), f'errors is incorrect: {errors}'

        # Clean up - None
        # ===========================================================
