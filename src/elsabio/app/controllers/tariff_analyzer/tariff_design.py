# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The controller of the Tariff Design page."""

# Local
from elsabio.app.views.tariff_analyzer.tariff_design import explainer, title


def controller() -> None:
    r"""Render the Tariff Design page."""

    title()
    explainer()
