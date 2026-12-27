# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The models of the core database tables."""

# Local
from elsabio.database.base import (
    NAMING_CONVENTION,
    SENSITIVE,
    AuditColumnsMixin,
    Base,
    MoneyPrice,
    MoneyTotal,
    Ratio,
    UtcDateTime,
    UtcNow,
)

from .default import (
    add_default_core_models_to_session,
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
    'NAMING_CONVENTION',
    'SENSITIVE',
    'AuditColumnsMixin',
    'Base',
    'MoneyPrice',
    'MoneyTotal',
    'Ratio',
    'UtcDateTime',
    'UtcNow',
    # default
    'add_default_core_models_to_session',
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
