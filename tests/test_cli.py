# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the package `cli` as a whole."""

# Standard library
import subprocess
import sys


def test_the_cli_does_not_import_streamlit() -> None:
    r"""Test that the CLI can run without Streamlit.

    The import runs in a process of its own, because
    the test suite itself has imported Streamlit.
    """

    # Setup
    # ===========================================================
    code = "import elsabio.cli.main, sys; assert 'streamlit' not in sys.modules"

    # Exercise
    # ===========================================================
    process = subprocess.run(  # noqa: S603
        [sys.executable, '-c', code], capture_output=True, text=True, check=False
    )

    # Verify
    # ===========================================================
    assert process.returncode == 0, f'process.returncode is not 0: {process.stderr}'

    # Clean up - None
    # ===========================================================
