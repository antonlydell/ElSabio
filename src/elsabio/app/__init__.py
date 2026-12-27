# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The ElSabio web app."""

# Standard library
from pathlib import Path

APP_PATH = Path(__file__).parent / 'main.py'

# The Public API
__all__ = ['APP_PATH']
