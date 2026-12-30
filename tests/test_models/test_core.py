# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `models.core`."""

# Local
from elsabio.models import DEFAULT_ROLES

# =================================================================================================
# Tests
# =================================================================================================


class TestDefaultRoles:
    r"""Tests of the default roles."""

    def test_names_and_ranks(self) -> None:
        r"""Test that the default roles have the names and the ranks of the domain."""

        # Setup
        # ===========================================================
        roles_exp = [('Pending', 0), ('Viewer', 1), ('User', 2), ('Superuser', 3), ('Admin', 4)]

        # Exercise
        # ===========================================================
        roles = [(role.name, role.rank) for role in DEFAULT_ROLES]

        # Verify
        # ===========================================================
        assert roles == roles_exp

        # Clean up - None
        # ===========================================================
