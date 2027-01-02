# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the maximum lengths of the values of a login."""

# Third party
import pytest
from sqlalchemy import String
from sqlalchemy.orm import InstrumentedAttribute

# Local
from elsabio.authentication.login import (
    MAX_LENGTH_CLAIM,
    MAX_LENGTH_KEY,
    MAX_LENGTH_PROVIDER_NAME,
    MAX_LENGTH_USER_AGENT,
)
from elsabio.database.models import ExternalIdentity, User, WebLogin

# =================================================================================================
# Tests
# =================================================================================================


class TestMaximumLength:
    r"""Tests for the maximum lengths of the values of a login."""

    @pytest.mark.parametrize(
        ('column', 'max_length'),
        [
            pytest.param(ExternalIdentity.issuer, MAX_LENGTH_KEY, id='identity issuer'),
            pytest.param(ExternalIdentity.subject, MAX_LENGTH_KEY, id='identity subject'),
            pytest.param(
                ExternalIdentity.provider_name,
                MAX_LENGTH_PROVIDER_NAME,
                id='identity provider_name',
            ),
            pytest.param(
                ExternalIdentity.preferred_username,
                MAX_LENGTH_CLAIM,
                id='identity preferred_username',
            ),
            pytest.param(ExternalIdentity.email, MAX_LENGTH_CLAIM, id='identity email'),
            pytest.param(ExternalIdentity.name, MAX_LENGTH_CLAIM, id='identity name'),
            pytest.param(User.displayname, MAX_LENGTH_CLAIM, id='user displayname'),
            pytest.param(WebLogin.issuer, MAX_LENGTH_KEY, id='web login issuer'),
            pytest.param(WebLogin.subject, MAX_LENGTH_KEY, id='web login subject'),
            pytest.param(
                WebLogin.provider_name, MAX_LENGTH_PROVIDER_NAME, id='web login provider_name'
            ),
            pytest.param(WebLogin.user_agent, MAX_LENGTH_USER_AGENT, id='web login user_agent'),
        ],
    )
    def test_maximum_length_is_the_length_of_the_column(
        self, column: InstrumentedAttribute[str | None], max_length: int
    ) -> None:
        r"""Test that a value with the maximum length fits in its column.

        SQLite does not enforce the length of a column, so a login
        against SQLite cannot show that a value is too long.
        """

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        column_type = column.type

        # Verify
        # ===========================================================
        assert isinstance(column_type, String), 'column_type is not String'
        assert column_type.length == max_length, 'column_type.length is not the maximum length'

        # Clean up - None
        # ===========================================================
