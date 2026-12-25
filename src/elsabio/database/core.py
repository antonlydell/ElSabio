# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The core database functionality."""

# Standard library
import logging
import sqlite3
from collections.abc import Mapping, Sequence
from typing import Any, cast

# Third party
import pandas as pd
from sqlalchemy import URL as URL
from sqlalchemy import Engine, create_engine, event, update
from sqlalchemy import make_url as make_url
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.orm import Session as Session
from sqlalchemy.pool import ConnectionPoolEntry
from sqlalchemy.sql.elements import TextClause
from sqlalchemy.sql.selectable import Select

# Local
from elsabio.core import OperationResult, has_required_columns
from elsabio.database.models.core.models import Base
from elsabio.models.core import DtypeMapping

type SessionFactory = sessionmaker[Session]
type SQLQuery = str | Select | TextClause

logger = logging.getLogger(__name__)


@event.listens_for(Engine, 'connect')
def enable_sqlite_foreign_keys(
    dbapi_connection: DBAPIConnection,
    connection_record: ConnectionPoolEntry,  # noqa: ARG001
) -> None:
    r"""Enable the foreign key constraints when a new connection to a SQLite database is made.

    Parameters
    ----------
    dbapi_connection : sqlalchemy.engine.interfaces.DBAPIConnection
        The new connection. A connection to another database than SQLite is not changed.

    connection_record : sqlalchemy.pool.ConnectionPoolEntry
        The record of the connection in the connection pool.
    """

    if type(dbapi_connection).__module__ != 'sqlite3':
        return

    cursor = dbapi_connection.cursor()

    try:
        cursor.execute('PRAGMA foreign_keys=ON')
    except sqlite3.Error:
        logger.exception(
            'Error enabling foreign keys for SQLite!\n'
            'Is your version of SQLite < v3.6.19 or compiled with the SQLITE_OMIT_FOREIGN_KEY '
            'or SQLITE_OMIT_TRIGGER symbols enabled?'
        )

    cursor.close()


def create_session_factory(
    url: str | URL,
    autoflush: bool = False,
    expire_on_commit: bool = False,
    create_database: bool = True,
    base: type[DeclarativeBase] | None = None,
    connect_args: dict[Any, Any] | None = None,
    **engine_config: Any,
) -> SessionFactory:
    r"""Create the session factory, which can produce database sessions.

    The database engine is bound to each session produced by the factory.

    Parameters
    ----------
    url : str or elsabio.db.URL
        The SQLAlchemy database url.

    autoflush : bool, default False
        Automatically flush pending changes within the session to the database
        before executing new SQL statements.

    expire_on_commit : bool, default False
        If True make the connection between the models and the database expire after a
        transaction within a session has been committed and if False make the database models
        accessible after the commit.

    create_database : bool, default True
        If True the database table schema will be created if it does not exist.

    base : type[sqlalchemy.orm.DeclarativeBase] or None, default None
        The declarative base class that contains the metadata of the tables to create
        if `create_database` is True. If None :class:`elsabio.database.models.Base` is used.

    connect_args : dict[Any, Any] or None, default None
        Additional arguments sent to the database driver upon
        connection that further customizes the connection.

    **engine_config : Any
        Additional keyword arguments passed to the :func:`sqlalchemy.create_engine` function.

    Returns
    -------
    session_factory : elsabio.db.SessionFactory
        The session factory that can produce new database sessions.
    """

    engine = create_engine(url=url, connect_args=connect_args or {}, **engine_config)
    session_factory = sessionmaker(
        bind=engine, autoflush=autoflush, expire_on_commit=expire_on_commit
    )

    if create_database:
        _base = Base if base is None else base
        _base.metadata.create_all(bind=engine)

    return session_factory


def commit(session: Session, error_msg: str = 'Error committing transaction!') -> OperationResult:
    r"""Commit a database transaction.

    session : elsabio.db.Session
        An active database session.

    error_msg : str, default 'Error committing transaction!'
        An error message to add if an exception is raised when committing the transaction.

    Returns
    -------
    result : elsabio.OperationResult
        The result of committing the transaction.
    """

    try:
        session.commit()
    except SQLAlchemyError as e:
        long_msg = f'{error_msg}\n{e!s}'
        logger.exception(long_msg)
        result = OperationResult(
            ok=False,
            short_msg=error_msg,
            long_msg=long_msg,
            code=f'{e.__module__}.{e.__class__.__name__}',
        )
        session.rollback()
    else:
        result = OperationResult(ok=True)

    return result


def load_sql_query_as_dataframe(
    query: SQLQuery,
    session: Session,
    dtypes: DtypeMapping,
    parse_dates: list[str] | None = None,
    index_cols: str | list[str] | None = None,
    error_msg: str = '',
) -> tuple[pd.DataFrame, OperationResult]:
    r"""Load the result of a SQL query into a :class:`pandas.DataFrame`.

    Parameters
    ----------
    query : elsabio.db.SQLQuery
        The SQL query to execute.

    session : elsabio.db.Session
        An active database session.

    dtypes : elsabio.models.DtypeMapping
        The datatypes of the columns of the `query`.

    parse_dates : list[str] or None, default None
        The columns to parse as datetime columns.

    index_cols : str or list[str] or None, default None
        The column(s) to set as the index of the DataFrame.

    error_msg : str, default ''
        An optional error message to include if an exception is raised when executing the query.

    Returns
    -------
    df : pandas.DataFrame
        The loaded dataset.

    result : elsabio.core.OperationResult
        The result of loading the dataset from the database.
    """

    try:
        df = pd.read_sql_query(
            sql=query,
            con=session.get_bind(),
            dtype=dtypes,
            parse_dates=parse_dates,
            index_col=index_cols,
            dtype_backend='pyarrow',
        )
    except SQLAlchemyError as e:
        long_msg = f'{error_msg}\n{e!s}' if error_msg else str(e)
        logger.exception(long_msg)
        result = OperationResult(
            ok=False,
            short_msg=error_msg,
            long_msg=long_msg,
            code=f'{e.__module__}.{e.__class__.__name__}',
        )
        df = pd.DataFrame()
    else:
        result = OperationResult(ok=True)

    return df, result


def bulk_insert_to_table(
    session: Session,
    table: str,
    df: pd.DataFrame,
    index: bool = False,
    required_cols: set[str] | None = None,
) -> OperationResult:
    r"""Bulk insert a DataFrame into a table.

    Parameters
    ----------
    session : elsabio.db.Session
        An open session to the database.

    table : str
        The name of the table to insert into.

    df : pandas.DataFrame
        The dataset to insert into `table`.

    index : bool, default False
        True if the index column(s) of the DataFrame should be included.

    required_cols : set[str] or None, default None
        The required columns that must exist in `df`. If None column validation is omitted.

    Returns
    -------
    result : elsabio.core.OperationResult
        The result of inserting the data into the database.
    """

    if required_cols:
        result = has_required_columns(cols=set(df.columns), required_cols=required_cols)
        if not result.ok:
            return result

    try:
        df.to_sql(name=table, con=session.get_bind(), if_exists='append', index=index)
    except SQLAlchemyError as e:
        short_msg = f'Unable to save DataFrame to table "{table}"'
        long_msg = f'{short_msg}!\n{e!s}'
        logger.exception(long_msg)
        result = OperationResult(
            ok=False,
            short_msg=short_msg,
            long_msg=long_msg,
            code=f'{e.__module__}.{e.__class__.__name__}',
        )
    else:
        result = OperationResult(ok=True)

    return result


def bulk_update_table[T: Base](
    session: Session, model: type[T], df: pd.DataFrame, required_cols: set[str] | None = None
) -> OperationResult:
    r"""Bulk update a table by primary key from the contents of a DataFrame.

    Parameters
    ----------
    session : elsabio.db.Session
        An open session to the database.

    model : elsabio.database.models.Base
        The SQLALchemy ORM model representing the database table to update.
        Should be a subclass of :class:`elsabio.db.models.Base`.

    df : pandas.DataFrame
        The dataset to use for updating `model`. Note that the primary key of `model`
        must exist for every row in `df` since the update is done by primary key.

    required_cols : set[str] or None, default None
        The required columns that must exist in `df`. If None column validation is omitted.

    Returns
    -------
    elsabio.core.OperationResult
        The result of updating the existing records in the database.
    """

    if required_cols:
        result = has_required_columns(cols=set(df.columns), required_cols=required_cols)
        if not result.ok:
            return result

    records = cast(Sequence[Mapping[str, Any]], df.to_dict(orient='records'))

    try:
        session.execute(update(model), records)
        session.commit()
    except SQLAlchemyError as e:
        session.rollback()
        short_msg = f'Unable to update table {model.__tablename__}!'
        long_msg = f'{short_msg}!\n{e!s}'
        logger.exception(long_msg)
        result = OperationResult(
            ok=False,
            short_msg=short_msg,
            long_msg=long_msg,
            code=f'{e.__module__}.{e.__class__.__name__}',
        )
    else:
        result = OperationResult(ok=True)

    return result
