# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `database.base`."""

# Standard library
from datetime import UTC, datetime, timedelta, timezone

# Third party
import pytest
from sqlalchemy import Constraint, Dialect, select, update
from sqlalchemy.dialects import mssql, postgresql, sqlite
from sqlalchemy.exc import IntegrityError, InvalidRequestError, StatementError
from sqlalchemy.orm import undefer_group
from sqlalchemy.schema import CreateTable

# Local
from elsabio.database import URL, SessionFactory
from elsabio.database.models import Base, Currency, Unit, WebLogin

NOON_UTC = datetime(2026, 1, 2, 12, 0, 0, tzinfo=UTC)
NOON_UTC_IN_SWEDEN = datetime(2026, 1, 2, 13, 0, 0, tzinfo=timezone(timedelta(hours=1)))


def make_web_login(logged_in_at: datetime) -> WebLogin:
    r"""Make a record of a web login of an unknown identity."""

    return WebLogin(
        issuer='https://idp.example.com',
        subject='subject',
        provider_name='keycloak',
        logged_in_at=logged_in_at,
        success=True,
        device='desktop',
    )


def is_now_in_utc(timestamp: datetime) -> bool:
    r"""Check if a timestamp from SQLite is the current time in UTC, within one minute."""

    return abs(datetime.now(UTC) - timestamp.replace(tzinfo=UTC)) < timedelta(minutes=1)


# =================================================================================================
# Tests
# =================================================================================================


class TestUtcDateTime:
    r"""Tests of the column type `UtcDateTime`."""

    def test_a_timestamp_is_read_in_utc(self, empty_sqlite_db: tuple[SessionFactory, URL]) -> None:
        r"""Test that a timestamp in another timezone is read as the same instant in UTC."""

        # Setup
        # ===========================================================
        session_factory, _ = empty_sqlite_db

        # Exercise
        # ===========================================================
        with session_factory() as session:
            session.add(make_web_login(logged_in_at=NOON_UTC_IN_SWEDEN))
            session.commit()

        # Verify
        # ===========================================================
        with session_factory() as session:
            logged_in_at = session.scalars(select(WebLogin.logged_in_at)).one()

        assert logged_in_at == NOON_UTC, 'logged_in_at is not the same instant'
        assert logged_in_at.tzinfo is UTC, 'logged_in_at.tzinfo is not UTC'

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_the_same_instant_in_two_timezones_is_not_unique(
        self, empty_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that a unique constraint finds the same instant in another timezone."""

        # Setup
        # ===========================================================
        session_factory, _ = empty_sqlite_db

        # Exercise
        # ===========================================================
        with session_factory() as session:
            session.add_all(make_web_login(t) for t in (NOON_UTC, NOON_UTC_IN_SWEDEN))

            with pytest.raises(IntegrityError) as exc_info:
                session.commit()

        # Verify
        # ===========================================================
        assert 'UNIQUE constraint failed' in exc_info.exconly()

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_a_timestamp_without_a_timezone_is_rejected(
        self, empty_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that a timestamp with an unknown instant is not written."""

        # Setup
        # ===========================================================
        session_factory, _ = empty_sqlite_db

        # Exercise
        # ===========================================================
        with session_factory() as session:
            session.add(make_web_login(logged_in_at=NOON_UTC.replace(tzinfo=None)))

            with pytest.raises(StatementError) as exc_info:
                session.commit()

        # Verify
        # ===========================================================
        assert 'The timestamp has no timezone!' in exc_info.exconly()

        # Clean up - None
        # ===========================================================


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
        created_at_is_now = is_now_in_utc(currency.created_at)

        assert created_at_is_now, f'created_at_is_now is False: {currency.created_at}'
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

        assert updated_at is not None, 'updated_at is None'
        assert is_now_in_utc(updated_at), f'updated_at is not the current time in UTC: {updated_at}'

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

    def test_an_expired_value_is_shown_as_expired(
        self, initialized_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that the output shows the values that a commit expired."""

        # Setup
        # ===========================================================
        session_factory, _ = initialized_sqlite_db

        # Exercise
        # ===========================================================
        with session_factory(expire_on_commit=True) as session:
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

    def test_no_name_is_longer_than_the_limit_of_postgresql(self) -> None:
        r"""Test that a constraint or an index has the same name on each database."""

        # Setup
        # ===========================================================
        max_length = 63

        # Exercise
        # ===========================================================
        names = []
        for table in Base.metadata.sorted_tables:
            names += [str(c.name) for c in table.constraints if isinstance(c, Constraint)]
            names += [str(i.name) for i in table.indexes]

        # Verify
        # ===========================================================
        too_long = [name for name in names if len(name) > max_length]

        assert not too_long

        # Clean up - None
        # ===========================================================
