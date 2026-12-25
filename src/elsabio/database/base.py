# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The base class, the audit columns and the shared column types of the table models."""

# Standard library
from datetime import datetime
from typing import Any, ClassVar
from uuid import UUID

# Third party
from sqlalchemy import DateTime, MetaData, Numeric, inspect
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.orm.base import NO_VALUE
from sqlalchemy.sql.compiler import SQLCompiler
from sqlalchemy.sql.functions import FunctionElement

MoneyTotal = Numeric(20, 3)  # Currency in totals (milli-minor unit precision)
MoneyPrice = Numeric(20, 6)  # Currency per unit (e.g., per SEK/kWh)
Ratio = Numeric(9, 6)  # Ratios like reactive power / active power

# A migration can only change a constraint that has a known name.
# A check constraint must have a name, which the convention extends with the table name.
NAMING_CONVENTION = {
    'pk': '%(table_name)s_pk',
    'fk': '%(table_name)s_%(column_0_N_name)s_fk',
    'uq': '%(table_name)s_%(column_0_N_name)s_uq',
    'ck': '%(table_name)s_%(constraint_name)s_ck',
    'ix': '%(table_name)s_%(column_0_N_name)s_ix',
}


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
    A table model inherits from this class before :class:`Base`.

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
    columns__repr__ : ClassVar[tuple[str, ...]], default ()
        The names of the columns that should be part of the `__repr__` method output.
        Each model should define this variable. If columns are defined on :class:`Base`
        they should not be part of `columns__repr__`.

    indent_space__repr__ : ClassVar[str], default ' ' * 4
        The indentation space used for each column in the `__repr__` method.
    """

    columns__repr__: ClassVar[tuple[str, ...]] = ()
    indent_space__repr__: ClassVar[str] = ' ' * 4

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    __mapper_args__ = {'eager_defaults': True}  # noqa: RUF012

    def __repr__(self) -> str:
        r"""A string representation of the model."""

        indent = self.indent_space__repr__
        output = f'{self.__class__.__name__}(\n'
        state = inspect(self, raiseerr=True)

        for col in self.columns__repr__:
            if (lv := state.attrs[col].loaded_value) is NO_VALUE:
                if state.transient or state.pending:
                    value = 'None'
                elif col in state.expired_attributes:
                    value = '<expired>'
                elif col in state.unloaded:
                    value = '<deferred>'
                else:
                    value = '<unknown>'
            else:
                value = _column_to_str(lv)

            output += f'{indent}{col}={value},\n'

        output += ')'

        return output
