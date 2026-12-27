# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Fixtures for testing ElSabio."""

# Standard library
import io
import logging
from collections.abc import Callable, Iterator
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

# Third party
import pytest
from sqlalchemy import create_engine, make_url
from sqlalchemy.orm import sessionmaker

# Local
import elsabio.config.config
import elsabio.operations.file
from elsabio.config import (
    BITWARDEN_PASSWORDLESS_API_URL,
    LOGGING_DEFAULT_DATETIME_FORMAT,
    LOGGING_DEFAULT_FORMAT,
    Language,
    LogLevel,
    Stream,
)
from elsabio.config.tariff_analyzer import (
    DEFAULT_DATA_DIR,
    DEFAULT_ERROR_DIR_IMPORT,
    DEFAULT_ERROR_DIR_MAP_FACILITIES,
    DEFAULT_ERROR_DIR_TARIFF_VALUE,
    DEFAULT_METER_DATA_DIR,
    DEFAULT_TARIFF_VALUE_FACILITY_DIR,
    DEFAULT_TARIFF_VALUE_TOTAL_DIR,
)
from elsabio.database import URL, SessionFactory, init
from elsabio.database.models import Base
from tests.config import STATIC_FILES_CONFIG_BASE_DIR

# =================================================================================================
# Config
# =================================================================================================

LOGGER = logging.getLogger()


@pytest.fixture(autouse=True)
def reset_log_handlers() -> Iterator[None]:
    r"""Ensure that log handlers are reset after every test.

    This fixture makes sure that tests that use the `capsys` fixture do not cause
    failures for other tests downstream. When `capsys` is torn down at the end
    of a test it closes the stream it captures and thus subsequent tests that
    tries to write to stdout or stderr will try to write to a closed stream,
    which will raise: "ValueError: I/O operation on closed file." and fail the test.
    """

    before_handlers = list(LOGGER.handlers)
    yield
    LOGGER.handlers = before_handlers


@pytest.fixture
def remove_config_file_env_var(monkeypatch: pytest.MonkeyPatch) -> None:
    r"""Remove the config file environment variable ELSABIO_CONFIG_FILE."""

    monkeypatch.delenv(elsabio.config.config.CONFIG_FILE_ENV_VAR, raising=False)


@pytest.fixture
def config_data(tmp_path: Path) -> tuple[str, dict[str, Any]]:
    r"""An ElSabio configuration with a SQLite database.

    Returns
    -------
    config_data_str : str
        The configuration as a string of toml.

    config_exp : dict[str, Any]
        The expected configuration after loading and parsing `config_data_str`.
    """

    source_filename = 'ElSabio.toml'
    source_config_file_path = STATIC_FILES_CONFIG_BASE_DIR / source_filename

    assert source_config_file_path.exists(), f'File "{source_config_file_path}" does not exist!'

    config_data_str = source_config_file_path.read_text()

    db_path = tmp_path / 'ElSabio.db'
    db_url_str = f'sqlite:///{db_path!s}'
    web_log_file_path = tmp_path / 'ElSabio.log'

    config_data_str = config_data_str.replace(':db_url', db_url_str).replace(
        ':web_log_file_path', str(web_log_file_path)
    )

    database_config = {
        'url': tuple(make_url(db_url_str)),
        'autoflush': False,
        'expire_on_commit': True,
        'create_database': True,
        'connect_args': {'timeout': 30},
        'engine_config': {'echo': True},
    }

    bwp_config = {
        'public_key': 'bwp_public_key',
        'private_key': 'bwp_private_key',
        'url': BITWARDEN_PASSWORDLESS_API_URL,
    }
    tariff_analyzer = {
        'enabled': True,
        'data_dir': DEFAULT_DATA_DIR,
        'meter_data_dir': DEFAULT_METER_DATA_DIR,
        'tariff_value_facility_dir': DEFAULT_TARIFF_VALUE_FACILITY_DIR,
        'tariff_value_total_dir': DEFAULT_TARIFF_VALUE_TOTAL_DIR,
        'tariff_value_error_dir': DEFAULT_ERROR_DIR_TARIFF_VALUE,
        'map_facilities_error_dir': DEFAULT_ERROR_DIR_MAP_FACILITIES,
        'import_error_dir': DEFAULT_ERROR_DIR_IMPORT,
        'error_file_col_sep': ';',
        'error_file_encoding': 'utf-8',
        'data': {},
    }
    logging_config = {
        'disabled': False,
        'min_log_level': LogLevel.INFO,
        'format': LOGGING_DEFAULT_FORMAT,
        'datetime_format': LOGGING_DEFAULT_DATETIME_FORMAT,
        'stream': {
            'stdout': {
                'stream': Stream.STDOUT,
                'disabled': False,
                'min_log_level': LogLevel.INFO,
                'format': LOGGING_DEFAULT_FORMAT,
                'datetime_format': LOGGING_DEFAULT_DATETIME_FORMAT,
            },
            'stderr': {
                'stream': Stream.STDERR,
                'disabled': False,
                'min_log_level': LogLevel.ERROR,
                'format': LOGGING_DEFAULT_FORMAT,
                'datetime_format': LOGGING_DEFAULT_DATETIME_FORMAT,
            },
        },
        'file': {
            'web': {
                'unique': False,
                'path': web_log_file_path,
                'max_bytes': 1_200_000,
                'backup_count': 5,
                'mode': 'a',
                'encoding': 'UTF-8',
                'disabled': False,
                'min_log_level': LogLevel.INFO,
                'format': LOGGING_DEFAULT_FORMAT,
                'datetime_format': LOGGING_DEFAULT_DATETIME_FORMAT,
            }
        },
        'email': None,
    }

    config_exp = {
        'timezone': ZoneInfo('Europe/Stockholm'),
        'languages': (Language.EN,),
        'default_language': Language.EN,
        'database': database_config,
        'bwp': bwp_config,
        'tariff_analyzer': tariff_analyzer,
        'logging': logging_config,
    }

    return config_data_str, config_exp


@pytest.fixture
def config_file(
    config_data: tuple[str, dict[str, Any]], tmp_path: Path
) -> tuple[Path, str, dict[str, Any]]:
    r"""An ElSabio config file.

    Returns
    -------
    config_file_path : pathlib.Path
        The path to the config file.

    config_data_str : str
        The configuration written to `config_file_path` as a string of toml.

    config_exp : dict[str, Any]
        The expected configuration after loading `config_file_path`.
    """

    config_data_str, config_exp_original = config_data

    config_file_path = tmp_path / 'ElSabio.toml'
    config_file_path.write_text(config_data_str)

    config_exp = deepcopy(config_exp_original)
    config_exp['config_file_path'] = config_file_path

    return config_file_path, config_data_str, config_exp


@pytest.fixture
def config_in_stdin(
    config_data: tuple[str, dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> tuple[str, dict[str, Any]]:
    r"""An ElSabio configuration loaded into stdin.

    Returns
    -------
    config_data_str : str
        The configuration as a string of toml.

    config_exp : dict[str, Any]
        The expected configuration after loading and parsing `config_data_str`.
    """

    config_data_str, config_exp_original = config_data
    config_exp = deepcopy(config_exp_original)
    config_exp['config_file_path'] = Path('-')

    monkeypatch.setattr(elsabio.config.config.sys, 'stdin', io.StringIO(config_data_str))

    return config_data_str, config_exp


@pytest.fixture
def empty_stdin(monkeypatch: pytest.MonkeyPatch) -> None:
    r"""A mocked stdin that is empty."""

    monkeypatch.setattr(elsabio.config.config.sys, 'stdin', io.StringIO(''))


@pytest.fixture
def config_file_from_config_env_var(
    config_data: tuple[str, dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> tuple[Path, str, dict[str, Any]]:
    r"""The config file environment variable ELSABIO_CONFIG_FILE is defined.

    The config file environment variable points to an ElSabio config file
    with a SQLite database defined.

    Returns
    -------
    config_file_path : pathlib.Path
        The path to the config file defined in the environment variable.

    config_data_str : str
        The configuration written to `config_file_path` as a string of toml.

    config_exp : dict[str, Any]
        The expected configuration after loading `config_file_path`.
    """

    config_data_str, config_exp_original = config_data

    config_file_path = tmp_path / 'ElSabio_from_env_var.toml'
    config_file_path.write_text(config_data_str)

    config_exp = deepcopy(config_exp_original)
    config_exp['config_file_path'] = config_file_path

    monkeypatch.setenv(elsabio.config.config.CONFIG_FILE_ENV_VAR, str(config_file_path))

    return config_file_path, config_data_str, config_exp


@pytest.fixture
def config_file_from_default_location(
    config_data: tuple[str, dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> tuple[Path, str, dict[str, Any]]:
    r"""A config file at the default config file location of ElSabio.

    The true default config file location is "~/.config/ElSabio/ElSabio.toml"
    and it is mocked with a temporary directory.

    Returns
    -------
    config_file_path : pathlib.Path
        The path to the config file.

    config_data_str : str
        The configuration written to `config_file_path` as a string of toml.

    config_exp : dict[str, Any]
        The expected configuration after loading `config_file_path`.
    """

    config_data_str, config_exp_original = config_data

    config_file_path = tmp_path / 'ElSabio_from_default_location.toml'
    config_file_path.write_text(config_data_str)

    monkeypatch.setattr(elsabio.config.config, 'CONFIG_FILE_PATH', config_file_path)

    config_exp = deepcopy(config_exp_original)
    config_exp['config_file_path'] = config_file_path

    return config_file_path, config_data_str, config_exp


@pytest.fixture
def default_config_file_location_does_not_exist(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Path:
    r"""A mocked default config file location of ElSabio that does not exist.

    Returns
    -------
    config_file_path : pathlib.Path
        The path to the non-existing config file.
    """

    config_file_path = tmp_path / 'ElSabio_default_does_not_exist.toml'

    monkeypatch.setattr(elsabio.config.config, 'CONFIG_FILE_PATH', config_file_path)

    return config_file_path


@pytest.fixture
def config_file_with_syntax_error(tmp_path: Path) -> Path:
    r"""An ElSabio config file with syntax errors.

    Returns
    -------
    config_file_path : pathlib.Path
        The path to the config file with syntax errors.
    """

    source_filename = 'ElSabio_syntax_error.toml'
    source_config_file_path = STATIC_FILES_CONFIG_BASE_DIR / source_filename

    assert source_config_file_path.exists(), f'File "{source_config_file_path}" does not exist!'

    config_file_path = tmp_path / source_filename
    config_file_path.write_text(source_config_file_path.read_text())

    return config_file_path


# =================================================================================================
# Database
# =================================================================================================


@pytest.fixture
def empty_sqlite_db(tmp_path: Path) -> tuple[SessionFactory, URL]:
    r"""An empty SQLite database with all tables created.

    Returns
    -------
    session_factory : elsabio.db.SessionFactory
        The session factory that can produce new database sessions.

    db_url : elsabio.db.URL
        The database connection url.
    """

    path = tmp_path / 'ElSabio.db'
    engine = create_engine(url=f'sqlite:///{path}')
    db_url = make_url(f'sqlite:///{path}')
    session_factory = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    return session_factory, db_url


@pytest.fixture
def initialized_sqlite_db(
    empty_sqlite_db: tuple[SessionFactory, URL],
) -> tuple[SessionFactory, URL]:
    r"""An initialized SQLite database with all default data persisted.

    Returns
    -------
    session_factory : elsabio.db.SessionFactory
        The session factory that can produce new database sessions.

    db_url : elsabio.db.URL
        The database connection url.
    """

    session_factory, db_url = empty_sqlite_db

    with session_factory() as session:
        init(session=session)

    return session_factory, db_url


# =================================================================================================
# Datetime
# =================================================================================================


@pytest.fixture(scope='session')
def mocked_get_current_timestamp() -> tuple[Callable[[ZoneInfo | None], datetime], datetime]:
    r"""A mocked version of the function :func:`datetime.get_current_timestamp`.

    Returns
    -------
    mocked_get_current_timestamp : Callable[[zoneinfo.ZoneInfo | None], datetime]
        The mock function to use for replacing the real function.

    timestamp : datetime.datetime
        The mocked timestamp return from `mocked_get_current_timestamp`.
    """

    timestamp = datetime(2026, 1, 2, 20, 26, 24, tzinfo=ZoneInfo('Europe/Stockholm'))

    def mocked_get_current_timestamp(tz: ZoneInfo | None = None) -> datetime:  # noqa: ARG001
        r"""A mocked version of `datetime.get_current_timestamp`"""

        return timestamp

    return mocked_get_current_timestamp, timestamp


@pytest.fixture
def mocked_creation_datetime(
    monkeypatch: pytest.MonkeyPatch,
    mocked_get_current_timestamp: tuple[Callable[[ZoneInfo | None], datetime], datetime],
) -> tuple[str, datetime]:
    r"""A mocked creation datetime to use in filenames.

    Mocks the function :func:`elsabio.datetime.get_current_timestamp`.

    Returns
    -------
    str
        The string version of the creation datetime that can be used in filenames.

    datetime.datetime
        The datetime object of the creation datetime.
    """

    func, timestamp = mocked_get_current_timestamp

    monkeypatch.setattr(elsabio.operations.file, 'get_current_timestamp', func)

    return timestamp.isoformat(timespec='seconds').replace(':', '.'), timestamp
