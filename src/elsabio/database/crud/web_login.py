# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Functions for working with the `WebLogin` model."""

# Standard library
from datetime import datetime

# Third party
from sqlalchemy import select

# Local
from elsabio.core import OperationResult
from elsabio.database.core import Session, SQLAlchemyError, failed_result
from elsabio.database.models.core import WebLogin


def load_web_login(
    *, session: Session, issuer: str, subject: str, logged_in_at: datetime
) -> tuple[WebLogin | None, OperationResult]:
    r"""Load the record of a web login.

    Parameters
    ----------
    session : elsabio.db.Session
        An active database session.

    issuer : str
        The issuer of the login.

    subject : str
        The subject of the login.

    logged_in_at : datetime.datetime
        The timestamp of the login. It must have a timezone.

    Returns
    -------
    web_login : elsabio.database.models.WebLogin or None
        The record of the login. None if it does not exist or if the query failed.

    result : elsabio.core.OperationResult
        The result of the query. It is successful also when the record does not exist.
    """

    query = select(WebLogin).where(
        WebLogin.issuer == issuer,
        WebLogin.subject == subject,
        WebLogin.logged_in_at == logged_in_at,
    )

    try:
        web_login = session.scalars(query).one_or_none()
    except SQLAlchemyError as e:
        error_msg = 'Error loading the web login from the database!'
        return None, failed_result(error=e, error_msg=error_msg)

    return web_login, OperationResult(ok=True)
