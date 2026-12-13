# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Cached loaders of the reference data of the app.

Each loader caches its result with the caching of Streamlit. A loader clears
its own cache after a failed load, and has a function that clears its cache.
"""
