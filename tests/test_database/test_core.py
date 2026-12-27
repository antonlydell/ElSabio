# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `database.core`."""

# Standard library
from typing import Any

# Third party
import pytest
from sqlalchemy import literal, select

# Local
from elsabio.database import URL, SessionFactory, commit, create_session_factory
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

    @pytest.mark.parametrize(
        ('engine_config', 'is_shown_exp'),
        [
            pytest.param({}, False, id='hidden by default'),
            pytest.param({'hide_parameters': False}, True, id='shown when the default is replaced'),
        ],
    )
    def test_echo_logs_the_values_of_a_statement_only_when_they_are_not_hidden(
        self,
        caplog: pytest.LogCaptureFixture,
        engine_config: dict[str, Any],
        is_shown_exp: bool,
    ) -> None:
        r"""Test that `echo=True` logs a statement and shows its values only on request."""

        # Setup
        # ===========================================================
        value = 'S3CRET'
        session_factory = create_session_factory(url='sqlite://', echo=True, **engine_config)

        # Exercise
        # ===========================================================
        with session_factory() as session:
            session.scalars(select(literal(value))).all()

        # Verify
        # ===========================================================
        assert 'SELECT ?' in caplog.text, 'caplog.text does not have the statement'
        assert (value in caplog.text) is is_shown_exp, f'caplog.text is incorrect: {caplog.text}'

        # Clean up - None
        # ===========================================================


class TestCommit:
    r"""Tests of the function `commit`."""

    def test_a_failed_commit_gives_a_failed_result_and_is_logged(
        self, empty_sqlite_db: tuple[SessionFactory, URL], caplog: pytest.LogCaptureFixture
    ) -> None:
        r"""Test that the reason of a failed commit is in the result and in the log."""

        # Setup
        # ===========================================================
        session_factory, _ = empty_sqlite_db
        reason = 'UNIQUE constraint failed: role.name'

        # Exercise
        # ===========================================================
        with session_factory() as session:
            session.add_all(Role(name='Auditor', rank=rank) for rank in (1, 2))
            result = commit(session=session, error_msg='Error saving the roles!')

        # Verify
        # ===========================================================
        errors = [r for r in caplog.records if r.levelname == 'ERROR']

        assert result.ok is False, 'result.ok is True'
        assert result.short_msg == 'Error saving the roles!', 'result.short_msg is incorrect'
        assert reason in result.long_msg, 'result.long_msg does not have the reason'
        assert result.code == 'sqlalchemy.exc.IntegrityError', 'result.code is incorrect'
        assert len(errors) == 1, f'errors is incorrect: {errors}'
        assert reason in errors[0].getMessage(), 'errors does not have the reason'
        assert errors[0].exc_info, 'errors[0].exc_info is empty'

        # Clean up - None
        # ===========================================================

    def test_a_failed_commit_does_not_show_the_values_of_the_statement(
        self, empty_sqlite_db: tuple[SessionFactory, URL], caplog: pytest.LogCaptureFixture
    ) -> None:
        r"""Test that the values of a failed statement are not in the result or in the log."""

        # Setup
        # ===========================================================
        session_factory, _ = empty_sqlite_db
        value = 'S3CRET'

        # Exercise
        # ===========================================================
        with session_factory() as session:
            session.add_all(Role(name=value, rank=rank) for rank in (1, 2))
            result = commit(session=session)

        # Verify
        # ===========================================================
        assert 'INSERT INTO role' in result.long_msg, 'result.long_msg does not have the statement'
        assert value not in result.long_msg, 'result.long_msg has the value'
        assert 'INSERT INTO role' in caplog.text, 'caplog.text does not have the statement'
        assert value not in caplog.text, 'caplog.text has the value'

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
