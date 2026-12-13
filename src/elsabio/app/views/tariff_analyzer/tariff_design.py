# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The views of the Tariff Design page."""

# Standard library
from zoneinfo import ZoneInfo

# Third party
import pandas as pd
import streamlit as st

# Local
from elsabio.app.components import ICON_INFO
from elsabio.models.tariff_analyzer import TariffDataFrameModel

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

NO_TARIFFS_DEFINED = """\
No tariffs are defined yet. Create one to start designing its content.
"""


def title() -> None:
    r"""Render the title view of the Tariff Design page."""

    st.title('Tariff Design')
    st.subheader('Create, price and calculate the tariffs of the grid company')


def explainer(expanded: bool = False) -> None:
    r"""Render the view that explains how the objects of a tariff fit together.

    Parameters
    ----------
    expanded : bool, default False
        True to open the explainer and False to leave it for the reader to open.
    """

    with st.expander('How a tariff fits together', icon=ICON_INFO, expanded=expanded):
        st.markdown(EXPLAINER)


def no_tariffs_defined() -> None:
    r"""Render the view of the Tariff Design page when no tariffs are defined."""

    st.info(NO_TARIFFS_DEFINED, icon=ICON_INFO)


def tariff_list(model: TariffDataFrameModel, timezone: ZoneInfo) -> None:
    r"""Render the view of the list of the tariffs.

    Parameters
    ----------
    model : elsabio.models.tariff_analyzer.TariffDataFrameModel
        The dataset of the tariffs to list.

    timezone : zoneinfo.ZoneInfo
        The configured business timezone of the app used for displaying
        the datetime columns.
    """

    st.dataframe(
        _tariff_list_for_display(model=model),
        hide_index=True,
        width='stretch',
        column_order=(
            TariffDataFrameModel.c_name,
            TariffDataFrameModel.c_currency_iso_code,
            TariffDataFrameModel.c_validity_start,
            TariffDataFrameModel.c_validity_end,
            TariffDataFrameModel.c_last_edited_at,
        ),
        column_config={
            TariffDataFrameModel.c_name: st.column_config.TextColumn(label='Tariff'),
            TariffDataFrameModel.c_currency_iso_code: st.column_config.TextColumn(label='Currency'),
            TariffDataFrameModel.c_validity_start: st.column_config.DateColumn(label='Valid from'),
            TariffDataFrameModel.c_validity_end: st.column_config.DateColumn(label='Valid until'),
            TariffDataFrameModel.c_last_edited_at: st.column_config.DatetimeColumn(
                label='Last edited', timezone=str(timezone)
            ),
        },
    )


def _tariff_list_for_display(model: TariffDataFrameModel) -> pd.DataFrame:
    r"""Prepare the dataset of the tariffs for display in the list of the tariffs.

    The date of the validity_end column of `model` is converted from exclusive to
    inclusive to make it display the last day on which the tariff is valid.

    Parameters
    ----------
    model : elsabio.models.tariff_analyzer.TariffDataFrameModel
        The dataset of the tariffs.

    Returns
    -------
    pandas.DataFrame
        The tariffs ready for display.
    """

    df = model.df

    return df.assign(
        **{
            TariffDataFrameModel.c_validity_end: (
                df[TariffDataFrameModel.c_validity_end] - pd.Timedelta(1, unit='D')
            ),
        }
    )
