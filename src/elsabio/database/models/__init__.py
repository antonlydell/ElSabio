# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The models of the database tables."""

# Local
from .core import (
    AuditColumnsMixin,
    AuditColumnsMixinBase,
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
    audit_columns_mixin_factory,
    create_default_roles,
)

# The Public API
__all__ = [
    # core
    'AuditColumnsMixin',
    'AuditColumnsMixinBase',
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
    'audit_columns_mixin_factory',
    'create_default_roles',
]
