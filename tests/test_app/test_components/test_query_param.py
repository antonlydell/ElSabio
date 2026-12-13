# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `app.components.query_param`."""

# Standard library
from enum import StrEnum

# Third party
import pytest

# Local
from elsabio.app.components import Selection, resolve_query_param


class Color(StrEnum):
    r"""The options of a component that is bound to a query parameter with an enum."""

    RED = 'red'
    GREEN = 'green'


# =================================================================================================
# Tests
# =================================================================================================


class TestResolveQueryParam:
    r"""Tests for the function `resolve_query_param`."""

    @pytest.mark.parametrize('param_value', [None, ''], ids=['missing', 'empty'])
    def test_no_value_resolves_to_the_first_option(self, param_value: str | None) -> None:
        r"""Test that a missing or empty value is no choice and resolves to the first option."""

        # Setup
        # ===========================================================
        selection_exp = Selection(value=1, unknown=False)

        # Exercise
        # ===========================================================
        selection = resolve_query_param(param_value=param_value, values=[1, 2], parse=int)

        # Verify
        # ===========================================================
        assert selection == selection_exp

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize('param_value', ['2', '02'], ids=['standard-form', 'leading-zero'])
    def test_a_known_value_resolves_to_its_option(self, param_value: str) -> None:
        r"""Test that a known value resolves to its option, also in a non-standard form."""

        # Setup
        # ===========================================================
        selection_exp = Selection(value=2, unknown=False)

        # Exercise
        # ===========================================================
        selection = resolve_query_param(param_value=param_value, values=[1, 2], parse=int)

        # Verify
        # ===========================================================
        assert selection == selection_exp

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize('param_value', ['abc', '999'], ids=['not-parsable', 'not-an-option'])
    def test_an_unknown_value_resolves_to_the_first_option(self, param_value: str) -> None:
        r"""Test that an unknown value resolves to the first option and is marked as unknown."""

        # Setup
        # ===========================================================
        selection_exp = Selection(value=1, unknown=True)

        # Exercise
        # ===========================================================
        selection = resolve_query_param(param_value=param_value, values=[1, 2], parse=int)

        # Verify
        # ===========================================================
        assert selection == selection_exp

        # Clean up - None
        # ===========================================================

    def test_an_unknown_enum_value_resolves_to_the_first_option(self) -> None:
        r"""Test that a value that is not a member of the enum resolves to the first option."""

        # Setup
        # ===========================================================
        selection_exp = Selection(value=Color.RED, unknown=True)

        # Exercise
        # ===========================================================
        selection = resolve_query_param(param_value='blue', values=list(Color), parse=Color)

        # Verify
        # ===========================================================
        assert selection == selection_exp

        # Clean up - None
        # ===========================================================
