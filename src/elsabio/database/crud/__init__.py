# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Functions to perform CREATE, READ, UPDATE and DELETE operations on the core database models."""

# Local
from .external_identity import load_external_identity, lock_external_identity
from .role import load_role_by_name
from .serie_type import load_serie_type_mapping_model
from .web_login import load_web_login

# The Public API
__all__ = [
    # external_identity
    'load_external_identity',
    'lock_external_identity',
    # role
    'load_role_by_name',
    # serie_type
    'load_serie_type_mapping_model',
    # web_login
    'load_web_login',
]
