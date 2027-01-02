# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The core database functionality."""

# Standard library
import logging
from collections.abc import Mapping, Sequence
from typing import Any, cast

# Third party
import pandas as pd
from sqlalchemy import URL as URL
from sqlalchemy import Engine, create_engine, event, update
from sqlalchemy import make_url as make_url
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.exc import IntegrityError as IntegrityError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session as Session
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import ConnectionPoolEntry
from sqlalchemy.sql.elements import TextClause
from sqlalchemy.sql.selectable import Select

# Local
from elsabio.core import OperationResult, has_required_columns
from elsabio.database.base import Base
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

    An error is logged if the constraints are still disabled afterwards.

    Parameters
    ----------
    dbapi_connection : sqlalchemy.engine.interfaces.DBAPIConnection
        The new connection. A connection to another database than SQLite is not changed.

    connection_record : sqlalchemy.pool.ConnectionPoolEntry
        The record of the connection in the connection pool.

    Notes
    -----
    SQLite gives no error when it ignores the pragma. It does so inside a transaction and
    when it is compiled without foreign key support. The pragma is therefore read back.
    """

    if type(dbapi_connection).__module__ != 'sqlite3':
        return

    cursor = dbapi_connection.cursor()

    try:
        cursor.execute('PRAGMA foreign_keys=ON')
        cursor.execute('PRAGMA foreign_keys')
        row = cursor.fetchone()
    finally:
        cursor.close()

    if row != (1,):
        logger.error(
            'The foreign key constraints of the SQLite database are not enabled!\n'
            'Is the connection argument "autocommit" False, or is SQLite compiled '
            'without support for foreign keys?'
        )


def create_session_factory(
    *,
    url: str | URL,
    connect_args: dict[Any, Any] | None = None,
    hide_parameters: bool = True,
    **engine_config: Any,
) -> SessionFactory:
    r"""Create the session factory, which can produce database sessions.

    The database engine is bound to each session produced by the factory.
    The function does not connect to the database and creates no tables.

    Parameters
    ----------
    url : str or elsabio.db.URL
        The SQLAlchemy database url.

    connect_args : dict[Any, Any] or None, default None
        Additional arguments for the database driver. None means no additional arguments.

    hide_parameters : bool, default True
        True if the values of the statement parameters should be hidden in the errors and
        the logs of the engine. Set it to False to show the values when you look for a fault.

    **engine_config : Any
        Additional keyword arguments passed to the :func:`sqlalchemy.create_engine` function.

    Returns
    -------
    session_factory : elsabio.db.SessionFactory
        The session factory that can produce new database sessions.

    Notes
    -----
    A session writes its pending changes to the database before each query, because the
    query would otherwise miss them without an error. The models keep their values after
    a commit. They can then be read after the session is closed.

    The parameters are hidden by default because they can hold personal data and secrets.
    An error still shows its reason and the SQL statement. The message of the database driver
    is not changed, and some drivers put values in it.

    Hidden parameters do not hide the rows that a query returns. The engine option
    `echo='debug'` logs these rows and shows the data of the database.
    """

    engine = create_engine(
        url=url,
        connect_args=connect_args or {},
        hide_parameters=hide_parameters,
        **engine_config,
    )

    return sessionmaker(bind=engine, autoflush=True, expire_on_commit=False)


def failed_result(*, error: SQLAlchemyError, error_msg: str = '') -> OperationResult:
    r"""Log a database error and make a failed result of it.

    Parameters
    ----------
    error : elsabio.db.SQLAlchemyError
        The error that the database operation raised.

    error_msg : str, default ''
        A message that describes the operation that failed. Safe to display to the user.

    Returns
    -------
    result : elsabio.core.OperationResult
        The failed result. Its `long_msg` has the text of the error
        and its `code` is the full name of the class of the error.
    """

    long_msg = f'{error_msg}\n{error!s}' if error_msg else str(error)
    logger.error(long_msg, exc_info=error)

    return OperationResult(
        ok=False,
        short_msg=error_msg,
        long_msg=long_msg,
        code=f'{error.__module__}.{error.__class__.__name__}',
    )


def commit(session: Session, error_msg: str = 'Error committing transaction!') -> OperationResult:
    r"""Commit a database transaction.

    Parameters
    ----------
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
        result = failed_result(error=e, error_msg=error_msg)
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
        result = failed_result(error=e, error_msg=error_msg)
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
        error_msg = f'Unable to save DataFrame to table "{table}"'
        result = failed_result(error=e, error_msg=error_msg)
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
        error_msg = f'Unable to update table {model.__tablename__}!'
        result = failed_result(error=e, error_msg=error_msg)
    else:
        result = OperationResult(ok=True)

    return result
