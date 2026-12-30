# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The base class, the audit columns and the shared column types of the table models."""

# Standard library
from datetime import UTC, datetime
from typing import Any, ClassVar
from uuid import UUID

# Third party
from sqlalchemy import DateTime, Dialect, MetaData, Numeric, TypeDecorator, inspect
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.orm.base import NO_VALUE
from sqlalchemy.sql.compiler import SQLCompiler
from sqlalchemy.sql.functions import FunctionElement

MoneyTotal = Numeric(20, 3)  # Currency in totals (milli-minor unit precision)
MoneyPrice = Numeric(20, 6)  # Currency per unit (e.g., per SEK/kWh)
Ratio = Numeric(9, 6)  # Ratios like reactive power / active power

# The `info` of a column with a value that must not reach a log,
# such as a secret or personal data.
SENSITIVE = {'sensitive': True}

# A migration can only change a constraint that has a known name.
# A check constraint must have a name, which the convention extends with the table name.
# PostgreSQL allows 63 characters in a name. Set a shorter name where the convention gives more.
NAMING_CONVENTION = {
    'pk': '%(table_name)s_pk',
    'fk': '%(table_name)s_%(column_0_N_name)s_fk',
    'uq': '%(table_name)s_%(column_0_N_name)s_uq',
    'ck': '%(table_name)s_%(constraint_name)s_ck',
    'ix': '%(table_name)s_%(column_0_N_name)s_ix',
}


class UtcDateTime(TypeDecorator[datetime]):
    r"""A timestamp that is written and read in UTC.

    A timestamp with another timezone is converted to UTC before it is written.
    A timestamp without a timezone is rejected with a :exc:`ValueError`, because its instant
    is unknown. SQLAlchemy raises it as a :exc:`sqlalchemy.exc.StatementError`.

    Notes
    -----
    SQLite has no timezone type. It drops the offset of a timestamp without a conversion.
    The same instant in two timezones would then give two different values.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:  # noqa: ARG002
        r"""Convert a timestamp to UTC before it is written to the database."""

        if value is None:
            return None

        if value.utcoffset() is None:
            raise ValueError('The timestamp has no timezone!')

        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:  # noqa: ARG002
        r"""Give a timestamp from the database the timezone UTC."""

        if value is None:
            return None

        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class UtcNow(FunctionElement[datetime]):
    r"""The SQL function that gives the current timestamp of the database in UTC.

    Notes
    -----
    On SQL Server, CURRENT_TIMESTAMP is the local time of the server without an offset.
    A column with a timezone would store it as UTC, which is the wrong instant.
    SYSUTCDATETIME is used there instead.
    """

    type = DateTime(timezone=True)
    inherit_cache = True


@compiles(UtcNow)
def _compile_utc_now(element: UtcNow, compiler: SQLCompiler, **kwargs: Any) -> str:  # noqa: ARG001
    r"""Compile the function for a database where CURRENT_TIMESTAMP is the correct instant."""

    return 'CURRENT_TIMESTAMP'


@compiles(UtcNow, 'mssql')
def _compile_utc_now_mssql(
    element: UtcNow,  # noqa: ARG001
    compiler: SQLCompiler,  # noqa: ARG001
    **kwargs: Any,  # noqa: ARG001
) -> str:
    r"""Compile the function for SQL Server."""

    return 'SYSUTCDATETIME()'


class AuditColumnsMixin:
    r"""The audit columns of a table.

    The columns are not loaded by default in queries. Access to a column that is not
    loaded raises an exception. The columns belong to the deferred group `audit`.

    The timestamps are the instant of the change in UTC. A database without
    a timezone type, such as SQLite, returns them without a timezone.

    Attributes
    ----------
    updated_at : datetime.datetime or None
        The timestamp at which the record was last updated (UTC).

    updated_by : uuid.UUID or None
        The ID of the user that last updated the record.

    created_at : datetime.datetime
        The timestamp at which the record was created (UTC).
        Defaults to current timestamp.

    created_by : uuid.UUID or None
        The ID of the user that created the record.
    """

    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        onupdate=UtcNow(),
        deferred=True,
        deferred_raiseload=True,
        deferred_group='audit',
    )
    updated_by: Mapped[UUID | None] = mapped_column(
        deferred=True, deferred_raiseload=True, deferred_group='audit'
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=UtcNow(),
        deferred=True,
        deferred_raiseload=True,
        deferred_group='audit',
    )
    created_by: Mapped[UUID | None] = mapped_column(
        deferred=True, deferred_raiseload=True, deferred_group='audit'
    )


def _column_to_str(col: object) -> str:
    r"""Convert a column value to string format."""

    return col.isoformat() if isinstance(col, datetime) else repr(col)


class Base(DeclarativeBase):
    r"""The base model all database models will inherit from.

    Class Variables
    ---------------
    indent_space__repr__ : ClassVar[str], default ' ' * 4
        The indentation space used for each column in the `__repr__` method.

    Notes
    -----
    The `__repr__` method shows the columns of the model in the order of the table.
    It never loads a value from the database. A column that is not loaded is left out.
    A column that a commit expired has the value `<expired>`. A column that has no value yet
    in a new object has the value `None`, unless the column is deferred.

    A column with `info=SENSITIVE` is always left out. The mark is on the column itself,
    because a separate list of names is easy to forget when a column gets a new name.
    """

    indent_space__repr__: ClassVar[str] = ' ' * 4

    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    def __repr__(self) -> str:
        r"""A string representation of the model."""

        indent = self.indent_space__repr__
        output = f'{self.__class__.__name__}(\n'
        state = inspect(self, raiseerr=True)

        for name, column in state.mapper.columns.items():
            if column.info.get('sensitive', False):
                continue

            if (loaded_value := state.attrs[name].loaded_value) is not NO_VALUE:
                value = _column_to_str(loaded_value)
            elif state.mapper.column_attrs[name].deferred:
                continue  # A commit also expires the deferred columns.
            elif name in state.expired_attributes:
                value = '<expired>'
            elif state.transient or state.pending:
                value = 'None'
            else:
                continue

            output += f'{indent}{name}={value},\n'

        output += ')'

        return output
