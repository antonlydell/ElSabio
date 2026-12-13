# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The views of the Tariff Design page."""

# Third party
import streamlit as st

# Local
from elsabio.app.components import ICON_INFO

EXPLAINER = """\
A **Tariff** describes the prices that grid customers will pay for grid usage during its validity
period. It is composed of the parts described below.

A customer has a facility connected to the grid and a contract with the grid company that governs
how the facility can use the grid. **Customer Groups** are categories of facilities that share
contract characteristics such as fuse size or subscribed power. Customer groups are the basis for
how the prices of a tariff are set.

A **Tariff Cost Group** is a named part of a tariff that carries one set of prices. A customer
group belongs to at most one cost group in a tariff to avoid double counting. Several customer
groups can belong to the same cost group.

A **Tariff Component Type** describes what is charged for and how it is computed. For example a
fixed monthly fee, a price per kWh or a charge for exceeding the subscribed power. Component types
are shared by all tariffs. Each tariff selects the types it may use, which forms its **Component
Type Palette**.

A **Tariff Component** is the price of one component type within one cost group.
"""


def title() -> None:
    r"""Render the title view of the Tariff Design page."""

    st.title('Tariff Design')
    st.subheader('Create, price and calculate the tariffs of the grid company')


def explainer() -> None:
    r"""Render the view that explains how the objects of a tariff fit together."""

    with st.expander('How a tariff fits together', icon=ICON_INFO):
        st.markdown(EXPLAINER)
