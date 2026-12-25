# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The models of the database tables."""

# Local
from .core import (
    AuditColumnsMixin,
    Base,
    Currency,
    CustomRole,
    ExternalIdentity,
    Invitation,
    Role,
    Unit,
    User,
    UserCustomRoleLink,
    WebLogin,
    add_default_core_models_to_session,
    create_default_roles,
)

# The Public API
__all__ = [
    # core
    'AuditColumnsMixin',
    'Base',
    'Currency',
    'CustomRole',
    'ExternalIdentity',
    'Invitation',
    'Role',
    'Unit',
    'User',
    'UserCustomRoleLink',
    'WebLogin',
    'add_default_core_models_to_session',
    'create_default_roles',
]
