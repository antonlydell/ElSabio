# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Functions for working with the `ExternalIdentity` model."""

# Standard library
from datetime import datetime
from typing import Any, cast

# Third party
from sqlalchemy import CursorResult, select, update
from sqlalchemy.orm import joinedload, selectinload

# Local
from elsabio.core import OperationResult
from elsabio.database.core import Session, SQLAlchemyError, failed_result
from elsabio.database.models.core import ExternalIdentity, User


def load_external_identity(
    *, session: Session, issuer: str, subject: str
) -> tuple[ExternalIdentity | None, OperationResult]:
    r"""Load an external identity with its user.

    The role and the custom roles of the user are loaded too. The values are
    read from the database also when the session already has the models.

    Parameters
    ----------
    session : elsabio.db.Session
        An active database session.

    issuer : str
        The issuer of the external identity.

    subject : str
        The subject of the external identity.

    Returns
    -------
    identity : elsabio.database.models.ExternalIdentity or None
        The external identity. None if it does not exist or if the query failed.

    result : elsabio.core.OperationResult
        The result of the query. It is successful also when the identity does not exist.
    """

    user = joinedload(ExternalIdentity.user, innerjoin=True)
    query = (
        select(ExternalIdentity)
        .where(ExternalIdentity.issuer == issuer, ExternalIdentity.subject == subject)
        .options(
            user.joinedload(User.role, innerjoin=True),
            user.options(selectinload(User.custom_roles)),
        )
        .execution_options(populate_existing=True)
    )

    try:
        identity = session.scalars(query).one_or_none()
    except SQLAlchemyError as e:
        error_msg = 'Error loading the external identity from the database!'
        return None, failed_result(error=e, error_msg=error_msg)

    return identity, OperationResult(ok=True)


def lock_external_identity(
    *, session: Session, external_identity_id: int, logged_in_at: datetime
) -> tuple[bool, OperationResult]:
    r"""Lock an external identity until the end of the transaction, unless a newer login is saved.

    No value of the external identity is changed. Models of the external identity that
    the session already has can be older than the locked row.

    Parameters
    ----------
    session : elsabio.db.Session
        An active database session.

    external_identity_id : int
        The ID of the external identity to lock.

    logged_in_at : datetime.datetime
        The timestamp of the login. It must have a timezone.

    Returns
    -------
    is_locked : bool
        True if the external identity is locked. False if a newer login is
        saved, if the external identity does not exist or if the query failed.

    result : elsabio.core.OperationResult
        The result of the query. It is successful also when a newer login is saved.

    Notes
    -----
    The lock is an update statement that changes no value, because SQLite has no
    `SELECT ... FOR UPDATE`. The comparison with the saved login is a part of the statement.
    Another session could save a newer login between a separate comparison and the lock.
    """

    query = (
        update(ExternalIdentity)
        .where(
            ExternalIdentity.external_identity_id == external_identity_id,
            ExternalIdentity.last_logged_in_at <= logged_in_at,
        )
        # A value for `updated_at` prevents that the column gets the current timestamp.
        .values(updated_at=ExternalIdentity.updated_at)
        .execution_options(synchronize_session=False)
    )

    try:
        cursor = cast(CursorResult[Any], session.execute(query))
    except SQLAlchemyError as e:
        error_msg = 'Error locking the external identity!'
        return False, failed_result(error=e, error_msg=error_msg)

    return cursor.rowcount > 0, OperationResult(ok=True)
