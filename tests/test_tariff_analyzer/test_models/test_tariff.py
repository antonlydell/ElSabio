# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `models.tariff_analyzer.tariff`"""

# Third party
import pandas as pd
from pandas.api.typing import NaTType

# Local
from elsabio.models.tariff_analyzer import TariffDataFrameModel


def tariff_model(validity_end: pd.Timestamp | NaTType) -> TariffDataFrameModel:
    r"""Create a model of one tariff with `validity_end`."""

    df = pd.DataFrame({TariffDataFrameModel.c_validity_end: pd.Series([validity_end])})

    return TariffDataFrameModel(df=df)


# =================================================================================================
# Tests
# =================================================================================================


class TestTariffDataFrameModelLastValidDay:
    r"""Tests for the method `TariffDataFrameModel.last_valid_day`."""

    def test_valid_until_is_the_last_day_the_tariff_is_valid(self) -> None:
        r"""Test that the last valid day is the day before the exclusive validity_end."""

        # Setup
        # ===========================================================
        model = tariff_model(validity_end=pd.Timestamp(2027, 1, 1))

        # Exercise
        # ===========================================================
        last_valid_day = model.last_valid_day()

        # Verify
        # ===========================================================
        assert last_valid_day.tolist() == [pd.Timestamp(2026, 12, 31)]

        # Clean up - None
        # ===========================================================

    def test_an_open_ended_tariff_has_no_valid_until(self) -> None:
        r"""Test that a tariff without a validity_end has no last valid day."""

        # Setup
        # ===========================================================
        model = tariff_model(validity_end=pd.NaT)

        # Exercise
        # ===========================================================
        last_valid_day = model.last_valid_day()

        # Verify
        # ===========================================================
        assert last_valid_day.isna().all()

        # Clean up - None
        # ===========================================================
