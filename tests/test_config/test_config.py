# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module config.config."""

# Standard library
from pathlib import Path
from typing import Any, ClassVar
from zoneinfo import ZoneInfo

# Third party
import pytest

# Local
from elsabio import exceptions
from elsabio.config import (
    SECRETS_FILE_ENV_VAR,
    ConfigManager,
    load_config,
)


class TestConfigManagerTimezone:
    r"""Tests for timezone field of `elsabio.config.ConfigManager`."""

    default_tz: ClassVar[ZoneInfo] = ZoneInfo('Europe/Stockholm')

    def test_default_value(self) -> None:
        r"""Test the default value of the timezone field."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        cm = ConfigManager()

        # Verify
        # ===========================================================
        assert cm.timezone == self.default_tz

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize(
        'timezone',
        [
            pytest.param(None, id='None'),
            pytest.param('', id='""'),
            pytest.param('    ', id='spaces'),
        ],
    )
    def test_empty_values(self, timezone: str | None) -> None:
        r"""Test empty values such as None and "", which should yield the default timezone."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        cm = ConfigManager(timezone=timezone)

        # Verify
        # ===========================================================
        assert cm.timezone == self.default_tz

        # Clean up - None
        # ===========================================================

    @pytest.mark.parametrize(
        ('timezone', 'exp_timezone'),
        [
            pytest.param('Europe/Berlin', ZoneInfo('Europe/Berlin'), id='str'),
            pytest.param(ZoneInfo('America/Denver'), ZoneInfo('America/Denver'), id='ZoneInfo'),
        ],
    )
    def test_valid_timezone(self, timezone: str | ZoneInfo, exp_timezone: ZoneInfo) -> None:
        r"""Test to supply a valid timezone."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        cm = ConfigManager(timezone=timezone)

        # Verify
        # ===========================================================
        assert cm.timezone == exp_timezone

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_invalid_timezone(self) -> None:
        r"""Test to to supply an invalid timezone."""

        # Setup
        # ===========================================================
        error_msg_exp = (
            'Failed to load timezone "invalid". Either the IANA timezone key is invalid '
            'or the system timezone database is missing. Install the tzdata package '
            'for your system or provide a valid timezone like "Europe/Stockholm".'
        )

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ConfigError) as exc_info:
            ConfigManager(timezone='invalid')

        # Verify
        # ===========================================================
        error_msg = exc_info.value.args[0]
        print(error_msg)

        assert error_msg_exp in error_msg

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_unsupported_type(self) -> None:
        r"""Test to to supply an unsupported type."""

        # Setup
        # ===========================================================
        error_msg_exp = 'Invalid timezone: "[]". Expected str or zoneinfo.ZoneInfo, got "list".'

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ConfigError) as exc_info:
            ConfigManager(timezone=[])

        # Verify
        # ===========================================================
        error_msg = exc_info.value.args[0]
        print(error_msg)

        assert error_msg_exp in error_msg

        # Clean up - None
        # ===========================================================


class TestConfigManagerEnvVarsAndSecrets:
    r"""Tests to set config keys with environment variables and the secrets file."""

    def test_load_from_env_vars(self, monkeypatch: pytest.MonkeyPatch) -> None:
        r"""Test to supply part of the configuration from environment variables.

        Configuration passed to the constructor should override values
        from environment variables.
        """

        # Setup
        # ===========================================================
        tz = 'UTC'
        db_url_env = 'sqlite:///ElSabio_from_env.db'
        db_url_init = 'sqlite:///ElSabio_from_init.db'

        monkeypatch.setenv('ElSabio_database__url', db_url_env)
        monkeypatch.setenv('elsabio_database__connect_args', '{"timeout": 30}')
        monkeypatch.setenv('ELSABIO_Database__engine_config', '{"echo": true}')
        monkeypatch.setenv('elsabio_timezone', tz)

        # Exercise
        # ===========================================================
        cm = ConfigManager(database={'url': db_url_init})

        # Verify
        # ===========================================================
        print(f'result\n{cm}\n')

        assert str(cm.timezone) == tz, 'cm.timezone is incorrect!'
        assert str(cm.database.url) == db_url_init, 'cm.database.url is incorrect!'
        assert cm.database.connect_args == {'timeout': 30}, 'cm.database.connect_args is incorrect!'
        assert cm.database.engine_config == {'echo': True}, (
            'cm.database.engine_config is incorrect!'
        )

        # Clean up - None
        # ===========================================================

    def test_secrets_file(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        r"""Test to load part of the configuration from a secrets file.

        The order in which the configuration sources should override each other:
        1. Values passed to the constructor
        2. Environment variables
        3. Values from the secrets file
        """

        # Setup
        # ===========================================================
        db_url_file = 'sqlite:///ElSabio_from_secret.db'
        db_url_env = 'sqlite:///ElSabio_from_env.db'
        db_url_init = 'sqlite:///ElSabio_from_init.db'
        secrets_file_content = f"""\
timezone = 'UTC'

[database]
url = '{db_url_file}'
connect_args = {{ timeout = 10 }}
engine_config = {{ echo = true }}
"""
        secrets_file = tmp_path / '.elsabio'
        secrets_file.write_text(secrets_file_content)

        monkeypatch.setenv('ELSABIO_DATABASE__URL', db_url_env)
        monkeypatch.setenv('ELSABIO_DATABASE__CONNECT_ARGS', '{"timeout": 30}')
        monkeypatch.setenv(SECRETS_FILE_ENV_VAR, str(secrets_file))

        # Exercise
        # ===========================================================
        cm = ConfigManager(database={'url': db_url_init})

        # Verify
        # ===========================================================
        print(f'result\n{cm}\n')

        assert str(cm.timezone) == 'UTC', 'cm.timezone is not from the secrets file!'
        assert str(cm.database.url) == db_url_init, 'cm.database.url is not from the constructor!'
        assert cm.database.connect_args == {'timeout': 30}, (
            'cm.database.connect_args is not from the env var!'
        )
        assert cm.database.engine_config == {'echo': True}, (
            'cm.database.engine_config is not from the secrets file!'
        )

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_secrets_file_is_dir(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        r"""Test to load secrets from a path that is a directory."""

        # Setup
        # ===========================================================
        error_msg_exp = f'The secrets file "{tmp_path}" must be a file not a directory!'

        monkeypatch.setenv(SECRETS_FILE_ENV_VAR, str(tmp_path))

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.SecretsFileNotFoundError) as exc_info:
            ConfigManager()

        # Verify
        # ===========================================================
        error_msg = exc_info.value.args[0]
        print(error_msg)

        assert error_msg_exp == error_msg

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_secrets_file_does_not_exist(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        r"""The to load secrets from a file that does not exist."""

        # Setup
        # ===========================================================
        secrets_file = tmp_path / 'does_not_exist'
        error_msg_exp = f'The secrets file "{secrets_file}" does not exist!'

        monkeypatch.setenv(SECRETS_FILE_ENV_VAR, str(secrets_file))

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.SecretsFileNotFoundError) as exc_info:
            ConfigManager()

        # Verify
        # ===========================================================
        error_msg = exc_info.value.args[0]
        print(error_msg)

        assert error_msg == error_msg_exp

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_secrets_file_with_syntax_errors(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        r"""Test to load secrets from a file with syntax errors."""

        # Setup
        # ===========================================================
        secrets_file_content = """\
        [database
        url = 'sqlite:///ElSabio_from_secret.db'
"""
        secrets_file = tmp_path / '.elsabio'
        secrets_file.write_text(secrets_file_content)

        monkeypatch.setenv(SECRETS_FILE_ENV_VAR, str(secrets_file))
        error_msg_exp = f'Toml syntax error in secrets file : "{secrets_file}"!'

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ParseConfigError) as exc_info:
            ConfigManager()

        # Verify
        # ===========================================================
        error_msg = exc_info.value.args[0]
        print(error_msg)

        assert error_msg_exp in error_msg

        # Clean up - None
        # ===========================================================


class TestConfigManagerUnknownOption:
    r"""Tests of a section and an option that the configuration does not know."""

    @pytest.mark.raises
    def test_the_section_is_rejected(self) -> None:
        r"""Test that a config with the removed section `bwp` fails with an error that names it."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ConfigError) as exc_info:
            ConfigManager(bwp={'public_key': 'public_key', 'private_key': 'private_key'})

        # Verify
        # ===========================================================
        error_msg = exc_info.exconly()

        assert 'bwp' in error_msg, 'error_msg does not name the section'
        assert 'Extra inputs are not permitted' in error_msg, 'error_msg does not give the reason'

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_an_option_of_a_section_is_rejected(self) -> None:
        r"""Test that a config with the removed option `autoflush` fails with a clear error."""

        # Setup - None
        # ===========================================================

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ConfigError) as exc_info:
            ConfigManager(database={'autoflush': True})

        # Verify
        # ===========================================================
        error_msg = exc_info.exconly()

        assert 'DatabaseConfig\nautoflush' in error_msg, 'error_msg does not name the option'
        assert 'Extra inputs are not permitted' in error_msg, 'error_msg does not give the reason'

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_an_option_from_an_env_var_is_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        r"""Test that an environment variable for an unknown option fails with a clear error."""

        # Setup
        # ===========================================================
        monkeypatch.setenv('ELSABIO_DATABASE__INVALID', 'invalid')

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ConfigError) as exc_info:
            ConfigManager()

        # Verify
        # ===========================================================
        error_msg = exc_info.exconly()

        assert 'DatabaseConfig\ninvalid' in error_msg, 'error_msg does not name the option'
        assert 'Extra inputs are not permitted' in error_msg, 'error_msg does not give the reason'

        # Clean up - None
        # ===========================================================


class TestLoadConfig:
    r"""Tests for the function `elsabio.config.load_config`."""

    @pytest.mark.usefixtures(
        'config_in_stdin', 'config_file_from_config_env_var', 'config_file_from_default_location'
    )
    def test_load_from_config_file(self, config_file: tuple[Path, str, dict[str, Any]]) -> None:
        r"""Test to load the config from a direct path to a config file.

        The config is also present in:
        1. stdin,
        2. the config file environment variable,
        3. the default config file location.

        These locations should be ignored since supplying a direct path
        to a config file should take precedence over the other options.
        """

        # Setup
        # ===========================================================
        config_file_path, _, exp_result = config_file

        # Exercise
        # ===========================================================
        cm = load_config(path=config_file_path)

        # Verify
        # ===========================================================
        print(f'result\n{cm}\n')
        print(f'exp_result\n{exp_result}')

        assert cm.model_dump() == exp_result

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('config_file_from_config_env_var', 'config_file_from_default_location')
    def test_load_from_stdin(self, config_in_stdin: tuple[str, dict[str, Any]]) -> None:
        r"""Test to load the config from stdin.

        The config is also present in:
        1. the config file environment variable,
        2. the default config file location.

        These locations should be ignored since stdin will take precedence over the other two.
        """

        # Setup
        # ===========================================================
        _, exp_result = config_in_stdin

        # Exercise
        # ===========================================================
        cm = load_config(path=Path('-'))

        # Verify
        # ===========================================================
        print(f'result\n{cm}\n')
        print(f'exp_result\n{exp_result}')

        assert cm.model_dump() == exp_result

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures(
        'remove_config_file_env_var', 'default_config_file_location_does_not_exist'
    )
    def test_path_is_none_and_config_in_stdin(
        self, config_in_stdin: tuple[str, dict[str, Any]]
    ) -> None:
        r"""Test to not specify a config file path while config exists in stdin.

        The config should be loaded from stdin.
        """

        # Setup
        # ===========================================================
        _, exp_result = config_in_stdin

        # Exercise
        # ===========================================================
        cm = load_config()

        # Verify
        # ===========================================================
        print(f'result\n{cm}\n')
        print(f'exp_result\n{exp_result}')

        assert cm.model_dump() == exp_result

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('config_file_from_default_location')
    def test_load_from_config_file_env_var(
        self, config_file_from_config_env_var: tuple[Path, str, dict[str, Any]]
    ) -> None:
        r"""Test specifying the config file environment variable ELSABIO_CONFIG_FILE.

        A config file in the default config file location is also present, but it
        should not be touched since the environment variable will take precedence.
        """

        # Setup
        # ===========================================================
        _, _, exp_result = config_file_from_config_env_var

        # Exercise
        # ===========================================================
        cm = load_config()

        # Verify
        # ===========================================================
        print(f'result\n{cm}\n')
        print(f'exp_result\n{exp_result}')

        assert cm.model_dump() == exp_result

        # Clean up - None
        # ===========================================================

    @pytest.mark.usefixtures('remove_config_file_env_var')
    def test_load_from_default_location(
        self, config_file_from_default_location: tuple[Path, str, dict[str, Any]]
    ) -> None:
        r"""Test to load the config from a config file in the default location.

        No other configuration sources are defined.
        """

        # Setup
        # ===========================================================
        _, _, exp_result = config_file_from_default_location

        # Exercise
        # ===========================================================
        cm = load_config()

        # Verify
        # ===========================================================
        print(f'result\n{cm}\n')
        print(f'exp_result\n{exp_result}')

        assert cm.model_dump() == exp_result

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    @pytest.mark.usefixtures(
        'remove_config_file_env_var', 'empty_stdin', 'default_config_file_location_does_not_exist'
    )
    def test_no_config_sources(self) -> None:
        r"""Test to load the configuration when no config sources exist."""

        # Setup
        # ===========================================================
        error_msg_exp = 'No configuration found! Check your sources!'

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ConfigError) as exc_info:
            load_config()

        # Verify
        # ===========================================================
        error_msg = exc_info.value.args[0]
        print(error_msg)

        assert error_msg_exp == error_msg

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_from_config_file_is_dir(self, tmp_path: Path) -> None:
        r"""Test to load the config from a path that is a directory."""

        # Setup
        # ===========================================================
        error_msg_exp = f'The config file "{tmp_path}" must be a file not a directory!'

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ConfigFileNotFoundError) as exc_info:
            load_config(path=tmp_path)

        # Verify
        # ===========================================================
        error_msg = exc_info.exconly()
        print(error_msg)

        assert error_msg_exp in error_msg

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_from_config_file_does_not_exist(self, tmp_path: Path) -> None:
        r"""Test to load the config from a config file that does not exist."""

        # Setup
        # ===========================================================
        config_file_path = tmp_path / 'does_not_exist.toml'
        error_msg_exp = f'The config file "{config_file_path}" does not exist!'

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ConfigFileNotFoundError) as exc_info:
            load_config(path=config_file_path)

        # Verify
        # ===========================================================
        error_msg = exc_info.exconly()
        print(error_msg)

        assert error_msg_exp in error_msg

        # Clean up - None
        # ===========================================================

    @pytest.mark.raises
    def test_config_with_syntax_errors(self, config_file_with_syntax_error: Path) -> None:
        r"""Test to load a config file with syntax errors."""

        # Setup
        # ===========================================================
        error_msg_exp = 'Syntax error in config :'

        # Exercise
        # ===========================================================
        with pytest.raises(exceptions.ParseConfigError) as exc_info:
            load_config(path=config_file_with_syntax_error)

        # Verify
        # ===========================================================
        error_msg = exc_info.exconly()
        print(error_msg)

        assert error_msg_exp in error_msg

        # Clean up - None
        # ===========================================================
