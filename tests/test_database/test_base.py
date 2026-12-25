# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `database.base`."""

# Standard library
from datetime import datetime

# Third party
import pytest
from sqlalchemy import Constraint, Dialect, select, update
from sqlalchemy.dialects import mssql, postgresql, sqlite
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm import undefer_group
from sqlalchemy.schema import CreateTable

# Local
from elsabio.database import URL, SessionFactory
from elsabio.database.models import Base, Currency, Unit


class TestAuditColumnsMixin:
    r"""Tests of the audit columns of a table."""

    @pytest.mark.raises
    def test_access_to_a_column_that_is_not_loaded_raises(
        self, initialized_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that a default query does not load the audit columns."""

        # Setup
        # ===========================================================
        session_factory, _ = initialized_sqlite_db

        with session_factory() as session:
            currency = session.scalars(select(Currency).where(Currency.iso_code == 'SEK')).one()

            # Exercise
            # ===========================================================
            with pytest.raises(InvalidRequestError) as exc_info:
                _ = currency.created_at

        # Verify
        # ===========================================================
        assert 'created_at' in exc_info.exconly()

        # Clean up - None
        # ===========================================================

    def test_the_group_loads_the_columns(
        self, initialized_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that a query with the deferred group `audit` loads the audit columns."""

        # Setup
        # ===========================================================
        session_factory, _ = initialized_sqlite_db
        query = select(Currency).where(Currency.iso_code == 'SEK').options(undefer_group('audit'))

        # Exercise
        # ===========================================================
        with session_factory() as session:
            currency = session.scalars(query).one()

        # Verify
        # ===========================================================
        assert isinstance(currency.created_at, datetime), 'currency.created_at is not a datetime'
        assert currency.updated_at is None, 'currency.updated_at is not None'

        # Clean up - None
        # ===========================================================

    def test_an_update_sets_updated_at(
        self, initialized_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that an update of a row sets the timestamp of the update."""

        # Setup
        # ===========================================================
        session_factory, _ = initialized_sqlite_db

        # Exercise
        # ===========================================================
        with session_factory() as session:
            currency = session.scalars(select(Currency).where(Currency.iso_code == 'SEK')).one()
            currency.name = 'Swedish krona'
            session.commit()

        # Verify
        # ===========================================================
        query = select(Currency.updated_at).where(Currency.iso_code == 'SEK')

        with session_factory() as session:
            updated_at = session.scalars(query).one()

        assert isinstance(updated_at, datetime)

        # Clean up - None
        # ===========================================================


@pytest.mark.parametrize(
    ('dialect', 'function_exp'),
    [
        pytest.param(sqlite.dialect(), 'CURRENT_TIMESTAMP', id='sqlite'),
        pytest.param(postgresql.dialect(), 'CURRENT_TIMESTAMP', id='postgresql'),
        pytest.param(mssql.dialect(), 'SYSUTCDATETIME()', id='mssql'),
    ],
)
class TestAuditTimestampsInUtc:
    r"""Tests of the SQL function that sets the audit timestamps on each database."""

    def test_an_insert_sets_created_at_in_utc(self, dialect: Dialect, function_exp: str) -> None:
        r"""Test that the default of `created_at` is the current timestamp in UTC."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        ddl = str(CreateTable(Base.metadata.tables['currency']).compile(dialect=dialect))

        # Verify
        # ===========================================================
        created_at_ddl = next(line for line in ddl.splitlines() if 'created_at' in line)

        assert f'DEFAULT {function_exp}' in created_at_ddl

        # Clean up - None
        # ===========================================================

    def test_an_update_sets_updated_at_in_utc(self, dialect: Dialect, function_exp: str) -> None:
        r"""Test that an update sets `updated_at` to the current timestamp in UTC."""

        # Setup
        # ===========================================================
        query = update(Currency).values(name='Swedish krona')

        # Exercise
        # ===========================================================
        sql = str(query.compile(dialect=dialect))

        # Verify
        # ===========================================================
        assert f'updated_at={function_exp}' in sql

        # Clean up - None
        # ===========================================================


class TestRepr:
    r"""Tests of the string representation of a table model."""

    def test_a_new_object_shows_its_columns_in_order(self) -> None:
        r"""Test that an object that is not saved shows its values without the audit columns."""

        # Setup
        # ===========================================================
        unit = Unit(code='kwh', display_name='kWh')

        # Exercise
        # ===========================================================
        output = repr(unit)

        # Verify
        # ===========================================================
        output_exp = """Unit(
    unit_id=None,
    code='kwh',
    display_name='kWh',
    description=None,
)"""

        assert output == output_exp

        # Clean up - None
        # ===========================================================

    def test_a_query_leaves_out_the_audit_columns(
        self, initialized_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that the columns that a default query does not load are left out."""

        # Setup
        # ===========================================================
        session_factory, _ = initialized_sqlite_db

        # Exercise
        # ===========================================================
        with session_factory() as session:
            output = repr(session.scalars(select(Currency).where(Currency.iso_code == 'SEK')).one())

        # Verify
        # ===========================================================
        assert "iso_code='SEK'" in output, 'output does not contain iso_code'
        assert 'created_at' not in output, 'output contains created_at'
        assert 'updated_by' not in output, 'output contains updated_by'

        # Clean up - None
        # ===========================================================

    def test_loaded_audit_columns_are_shown(
        self, initialized_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that the audit columns are part of the output when a query loads them."""

        # Setup
        # ===========================================================
        session_factory, _ = initialized_sqlite_db
        query = select(Currency).where(Currency.iso_code == 'SEK').options(undefer_group('audit'))

        # Exercise
        # ===========================================================
        with session_factory() as session:
            currency = session.scalars(query).one()
            output = repr(currency)

        # Verify
        # ===========================================================
        assert f'created_at={currency.created_at.isoformat()}' in output

        # Clean up - None
        # ===========================================================

    def test_a_commit_expires_the_values(
        self, initialized_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that the output after a commit shows that the values are expired."""

        # Setup
        # ===========================================================
        session_factory, _ = initialized_sqlite_db

        # Exercise
        # ===========================================================
        with session_factory() as session:
            currency = session.scalars(select(Currency).where(Currency.iso_code == 'SEK')).one()
            session.commit()
            output = repr(currency)

        # Verify
        # ===========================================================
        assert 'iso_code=<expired>' in output, 'output does not show that iso_code is expired'
        assert 'created_at' not in output, 'output contains created_at'

        # Clean up - None
        # ===========================================================


class TestNamingConvention:
    r"""Tests of the names of the constraints and the indexes."""

    def test_each_constraint_and_index_has_a_name(self) -> None:
        r"""Test that a migration can find each constraint and index by its name."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        unnamed = []
        for table in Base.metadata.sorted_tables:
            constraints = [c for c in table.constraints if isinstance(c, Constraint)]
            unnamed += [f'{table.name}: {c!r}' for c in constraints if c.name is None]
            unnamed += [f'{table.name}: {i!r}' for i in table.indexes if i.name is None]

        # Verify
        # ===========================================================
        assert not unnamed

        # Clean up - None
        # ===========================================================
