# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Functions for working with the `Role` model."""

# Third party
from sqlalchemy import select

# Local
from elsabio.core import OperationResult
from elsabio.database.core import Session, SQLAlchemyError, failed_result
from elsabio.database.models.core import Role
from elsabio.models import RoleName


def load_role_by_name(*, session: Session, name: RoleName) -> tuple[Role | None, OperationResult]:
    r"""Load a role by its name.

    Parameters
    ----------
    session : elsabio.db.Session
        An active database session.

    name : elsabio.models.RoleName
        The name of the role to load.

    Returns
    -------
    role : elsabio.database.models.Role or None
        The role. None if it does not exist or if the query failed.

    result : elsabio.core.OperationResult
        The result of the query. It is successful also when the role does not exist.
    """

    try:
        role = session.scalars(select(Role).where(Role.name == name.value)).one_or_none()
    except SQLAlchemyError as e:
        error_msg = f'Error loading the role "{name}" from the database!'
        return None, failed_result(error=e, error_msg=error_msg)

    return role, OperationResult(ok=True)
