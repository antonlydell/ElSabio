# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The models of the core database tables."""

# Local
from elsabio.database.base import AuditColumnsMixin, Base, MoneyPrice, MoneyTotal, Ratio

from .default import (
    add_default_core_models_to_session,
    create_default_roles,
    default_currencies,
    default_serie_types,
    default_units,
)
from .models import (
    Currency,
    CustomRole,
    ExternalIdentity,
    Invitation,
    Role,
    SerieType,
    Unit,
    User,
    UserCustomRoleLink,
    WebLogin,
)

# The Public API
__all__ = [
    # base
    'AuditColumnsMixin',
    'Base',
    'MoneyPrice',
    'MoneyTotal',
    'Ratio',
    # default
    'add_default_core_models_to_session',
    'create_default_roles',
    'default_currencies',
    'default_serie_types',
    'default_units',
    # models
    'Currency',
    'CustomRole',
    'ExternalIdentity',
    'Invitation',
    'Role',
    'SerieType',
    'Unit',
    'User',
    'UserCustomRoleLink',
    'WebLogin',
]
