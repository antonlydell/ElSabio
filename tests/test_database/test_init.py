# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `database.init`"""

# Standard library
from pathlib import Path

# Third party
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

# Local
import elsabio.database.models.core as core_models
import elsabio.database.models.tariff_analyzer as ta_models
from elsabio.database import (
    ALREADY_INITIALIZED,
    URL,
    SessionFactory,
    create_session_factory,
    init,
)
from elsabio.models import RoleName

# =============================================================================================
# Tests
# =============================================================================================


class TestInit:
    r"""Tests for the function `init`."""

    def test_initialize_sqlite_database(self, tmp_path: Path) -> None:
        r"""Test to initialize a SQLite database."""

        # Setup
        # ===========================================================
        db = tmp_path / 'ElSabio.db'
        url = f'sqlite:///{db!s}'
        session_factory = create_session_factory(url=url)

        get_tables_query = text("SELECT name FROM sqlite_master WHERE type = 'table'")
        tables_exp = set(core_models.Base.metadata.tables)
        user_tables_exp = {
            'custom_role',
            'elsabio_user',
            'external_identity',
            'invitation',
            'role',
            'user_custom_role_link',
            'web_login',
        }

        # Tables with default records.
        queries = {
            # core
            'Role': select(func.count()).select_from(core_models.Role),
            'Currency': select(func.count()).select_from(core_models.Currency),
            'Unit': select(func.count()).select_from(core_models.Unit),
            'SerieType': select(func.count()).select_from(core_models.SerieType),
            # tariff_analyzer
            'FacilityType': select(func.count()).select_from(ta_models.FacilityType),
            'CustomerType': select(func.count()).select_from(ta_models.CustomerType),
            'CustomerGroupMappingStrategy': select(func.count()).select_from(
                ta_models.CustomerGroupMappingStrategy
            ),
            'CalcStrategy': select(func.count()).select_from(ta_models.CalcStrategy),
            'PeriodizeStrategy': select(func.count()).select_from(ta_models.PeriodizeStrategy),
        }

        # Exercise
        # ===========================================================
        with session_factory() as session:
            result = init(session=session)

        # Verify
        # ===========================================================
        with session_factory() as session:
            tables = set(session.scalars(get_tables_query))
            counts = {table: session.scalars(query).one() for table, query in queries.items()}

        missing_user_tables = user_tables_exp - tables
        empty_tables = [table for table, count in counts.items() if count == 0]

        assert result.ok, 'result.ok is False!'
        assert result.short_msg == '', 'result.short_msg is incorrect!'
        assert result.long_msg == '', 'result.long_msg is incorrect!'
        assert result.code is None, 'result.code is not None!'
        assert not empty_tables, f'empty_tables is not empty: {empty_tables}'
        assert tables == tables_exp, 'tables is not the tables of the metadata'
        assert not missing_user_tables, f'missing_user_tables is not empty: {missing_user_tables}'

        # Clean up - None
        # ===========================================================

    def test_initialize_already_initialized_database(self, tmp_path: Path) -> None:
        r"""Test to initialize an already initialized database."""

        # Setup
        # ===========================================================
        db = tmp_path / 'ElSabio.db'
        url = f'sqlite:///{db!s}'
        session_factory = create_session_factory(url=url)

        # Exercise
        # ===========================================================
        with session_factory() as session:
            init(session=session)
            result = init(session=session)

        # Verify
        # ===========================================================
        assert result.ok is False, 'result.ok is True!'
        assert result.short_msg == 'The database is already initialized!', (
            'result.short_msg is incorrect!'
        )
        assert result.code == ALREADY_INITIALIZED, 'result.code is incorrect!'

        # Clean up - None
        # ===========================================================

    def test_a_database_with_other_data_is_not_already_initialized(
        self, empty_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that a conflict with a row in a database without roles gives a general error."""

        # Setup
        # ===========================================================
        session_factory, _ = empty_sqlite_db
        currency = core_models.Currency(
            iso_code='SEK', name='Krona', minor_unit_name='öre', minor_per_major=100
        )

        # Exercise
        # ===========================================================
        with session_factory() as session:
            session.add(currency)
            session.commit()
            result = init(session=session)

        # Verify
        # ===========================================================
        assert result.ok is False, 'result.ok is True'
        assert result.short_msg == 'Error initializing database!', 'result.short_msg is incorrect'
        assert result.code == 'sqlalchemy.exc.IntegrityError', 'result.code is incorrect'

        # Clean up - None
        # ===========================================================

    def test_a_database_that_cannot_be_opened_gives_a_failed_result(self, tmp_path: Path) -> None:
        r"""Test that a failure to create the tables does not raise."""

        # Setup
        # ===========================================================
        url = f'sqlite:///{tmp_path / "does_not_exist" / "ElSabio.db"}'
        session_factory = create_session_factory(url=url)

        # Exercise
        # ===========================================================
        with session_factory() as session:
            result = init(session=session)

        # Verify
        # ===========================================================
        assert result.ok is False, 'result.ok is True'
        assert result.short_msg == 'Error initializing database!', 'result.short_msg is incorrect'
        assert result.code == 'sqlalchemy.exc.OperationalError', 'result.code is incorrect'

        # Clean up - None
        # ===========================================================

    def test_the_default_roles_are_found_by_name(self, tmp_path: Path) -> None:
        r"""Test that the init creates the default roles with their names and ranks."""

        # Setup
        # ===========================================================
        url = f'sqlite:///{tmp_path / "ElSabio.db"}'
        session_factory = create_session_factory(url=url)
        ranks_exp = {
            RoleName.PENDING: 0,
            RoleName.VIEWER: 1,
            RoleName.USER: 2,
            RoleName.SUPERUSER: 3,
            RoleName.ADMIN: 4,
        }

        # Exercise
        # ===========================================================
        with session_factory() as session:
            init(session=session)

        # Verify
        # ===========================================================
        with session_factory() as session:
            ranks = {
                name: session.scalars(
                    select(core_models.Role.rank).where(core_models.Role.name == name)
                ).one()
                for name in RoleName
            }
            nr_roles = session.scalars(select(func.count()).select_from(core_models.Role)).one()

        assert ranks == ranks_exp, 'ranks is incorrect'
        assert nr_roles == len(ranks_exp), 'nr_roles is not the number of default roles'

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_sqlite_foreign_key_constraints_enabled(
        self, empty_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test that foreign key constraints are enabled in a SQLite database."""

        # Setup
        # ===========================================================
        session_factory, _ = empty_sqlite_db

        # Exercise
        # ===========================================================
        with session_factory() as session:
            session.add(ta_models.Facility(facility_id=1, ean=1, facility_type_id=1))

            with pytest.raises(IntegrityError) as exc_info:
                session.commit()

        # Verify
        # ===========================================================
        error_msg = exc_info.exconly()
        print(error_msg)

        assert 'FOREIGN KEY constraint failed' in error_msg

        # Clean up - None
        # ===========================================================
