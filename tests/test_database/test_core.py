# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `database.core`."""

# Third party
import pytest

# Local
from elsabio.database import create_session_factory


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
            url='sqlite://', create_database=False, connect_args={'autocommit': autocommit}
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
