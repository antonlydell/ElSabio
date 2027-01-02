# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The database of ElSabio."""

# Local
from . import models
from .core import (
    URL,
    IntegrityError,
    Session,
    SessionFactory,
    SQLAlchemyError,
    SQLQuery,
    bulk_insert_to_table,
    bulk_update_table,
    commit,
    create_session_factory,
    failed_result,
    load_sql_query_as_dataframe,
    make_url,
)
from .init import ALREADY_INITIALIZED, init

# The Public API
__all__ = [
    # core
    'URL',
    'IntegrityError',
    'Session',
    'SessionFactory',
    'SQLAlchemyError',
    'SQLQuery',
    'bulk_insert_to_table',
    'bulk_update_table',
    'commit',
    'create_session_factory',
    'failed_result',
    'load_sql_query_as_dataframe',
    'make_url',
    # init
    'ALREADY_INITIALIZED',
    'init',
    # models
    'models',
]
