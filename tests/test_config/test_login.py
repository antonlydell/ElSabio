# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module config.login."""

# Standard library
from datetime import timedelta
from typing import Any

# Third party
import pytest

# Local
from elsabio import exceptions
from elsabio.config import ConfigManager, LoginConfig, UserRegistration


class TestLoginConfig:
    r"""Tests for the class `elsabio.config.LoginConfig`."""

    def test_defaults(self) -> None:
        r"""Test the login policy of an installation with no `[login]` section."""

        # Setup
        # ===========================================================
        exp_result = {
            'user_registration': UserRegistration.PENDING,
            'allowed_issuers': (),
            'max_session_age': timedelta(hours=8),
            'invitation_validity': timedelta(hours=48),
            'base_url': None,
        }

        # Exercise
        # ===========================================================
        cm = ConfigManager()

        # Verify
        # ===========================================================
        assert cm.login.model_dump() == exp_result

        # Clean up - None
        # ===========================================================

    def test_all_options(self) -> None:
        r"""Test to set each option with the types that a toml file gives."""

        # Setup
        # ===========================================================
        login = {
            'user_registration': 'invitation',
            'allowed_issuers': ['https://idp.example.com', 'https://idp.example.com/realm/'],
            'max_session_age': '01:30:00',
            'invitation_validity': 'PT24H',
            'base_url': 'https://elsabio.example.com/app/',
        }
        exp_result = {
            'user_registration': UserRegistration.INVITATION,
            'allowed_issuers': ('https://idp.example.com', 'https://idp.example.com/realm/'),
            'max_session_age': timedelta(hours=1, minutes=30),
            'invitation_validity': timedelta(hours=24),
            'base_url': 'https://elsabio.example.com/app',
        }

        # Exercise
        # ===========================================================
        cm = ConfigManager.model_validate({'login': login})

        # Verify
        # ===========================================================
        assert cm.login.model_dump() == exp_result

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    @pytest.mark.parametrize('option', ['max_session_age', 'invitation_validity'])
    @pytest.mark.parametrize(
        'value',
        [
            pytest.param(8, id='int'),
            pytest.param(8.5, id='float'),
            pytest.param(True, id='bool'),
            pytest.param('8', id='number in a str'),
            pytest.param(' 8.5 ', id='number in a str with spaces'),
            pytest.param('00:00:00', id='zero'),
            pytest.param('-PT8H', id='negative'),
            pytest.param('eight hours', id='text'),
        ],
    )
    def test_invalid_duration(self, option: str, value: Any) -> None:
        r"""Test that a bare number and a duration of zero or less are rejected."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ConfigError) as exc_info:
            LoginConfig.model_validate({option: value})

        # Verify
        # ===========================================================
        assert option in exc_info.value.message

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    @pytest.mark.parametrize(
        'base_url',
        [
            pytest.param('elsabio.example.com', id='no scheme'),
            pytest.param('ftp://elsabio.example.com', id='other scheme'),
            pytest.param(' https://elsabio.example.com', id='leading space'),
            pytest.param('ht\ntps://elsabio.example.com', id='newline in the scheme'),
            pytest.param('https://', id='no host'),
            pytest.param('https://:8501', id='port only'),
            pytest.param('', id='empty'),
        ],
    )
    def test_invalid_base_url(self, base_url: str) -> None:
        r"""Test that a base URL must be an http or https URL with a host name."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ConfigError) as exc_info:
            LoginConfig(base_url=base_url)

        # Verify
        # ===========================================================
        assert 'base_url' in exc_info.value.message

        # Clean up - None
        # ===========================================================
