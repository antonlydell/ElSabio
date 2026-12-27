# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Initialize a database with the tables and the default data."""

# Standard library
import logging

# Third party
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

# Local
from elsabio.core import OperationResult
from elsabio.database.core import Session, commit
from elsabio.database.models import Base, Role, add_default_core_models_to_session
from elsabio.database.models.tariff_analyzer import add_default_tariff_analyzer_models_to_session

logger = logging.getLogger(__name__)

# The code of the result when the database already has the default data.
ALREADY_INITIALIZED = 'already_initialized'


def init(session: Session) -> OperationResult:
    r"""Create the tables of a database and add the default data.

    Tables that exist are not changed. A database that already
    has the default data gives a failed result with the code :data:`ALREADY_INITIALIZED`.

    Parameters
    ----------
    session : elsabio.db.Session
        An active database session.

    Returns
    -------
    result : elsabio.OperationResult
        The result of initializing the database.
    """

    error_msg = 'Error initializing database!'

    try:
        Base.metadata.create_all(bind=session.connection())
        has_role = session.scalars(select(Role.role_id).limit(1)).first() is not None
    except SQLAlchemyError as e:
        session.rollback()
        long_msg = f'{error_msg}\n{e!s}'
        logger.exception(long_msg)

        return OperationResult(
            ok=False,
            short_msg=error_msg,
            long_msg=long_msg,
            code=f'{e.__module__}.{e.__class__.__name__}',
        )

    # The default data is added in one transaction, so a role means that all of it exists.
    if has_role:
        msg = 'The database is already initialized!'
        return OperationResult(ok=False, short_msg=msg, long_msg=msg, code=ALREADY_INITIALIZED)

    add_default_core_models_to_session(session=session)
    add_default_tariff_analyzer_models_to_session(session=session)

    return commit(session=session, error_msg=error_msg)
