# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `database.tariff_analyzer.crud.tariff`."""

# Standard library
from datetime import date

# Third party
import pandas as pd

# Local
from elsabio.database import URL, SessionFactory
from elsabio.database.tariff_analyzer import load_tariff_model
from elsabio.models.tariff_analyzer import TariffDataFrameModel

# =================================================================================================
# Tests
# =================================================================================================


class TestLoadTariffModel:
    r"""Tests for the function `load_tariff_model`."""

    def test_load_the_tariffs_of_the_database(self, sqlite_db_with_tariffs: SessionFactory) -> None:
        r"""Test to load all tariffs of the database."""

        # Setup
        # ===========================================================
        tariff_names_exp = ['Tariff 1', 'Tariff 2']
        tariff_ids_exp = [1, 2]
        currency_iso_codes_exp = ['SEK', 'SEK']
        validity_starts_exp = [pd.Timestamp(date(2025, 10, 1)), pd.NaT]
        df_shape_exp = (2, 6)

        # Exercise
        # ===========================================================
        with sqlite_db_with_tariffs() as session:
            model, result = load_tariff_model(session=session)

        # Verify
        # ===========================================================
        df = model.df
        tariff_names = df[TariffDataFrameModel.c_name].tolist()
        tariff_ids = df[TariffDataFrameModel.c_tariff_id].tolist()
        currency_iso_codes = df[TariffDataFrameModel.c_currency_iso_code].tolist()
        validity_starts = df[TariffDataFrameModel.c_validity_start].tolist()
        validity_ends = df[TariffDataFrameModel.c_validity_end]
        last_edited_ats = df[TariffDataFrameModel.c_last_edited_at]

        assert result.ok, f'result.ok is False: {result.short_msg}'
        assert df.shape == df_shape_exp, f'df.shape is not {df_shape_exp}: {df.shape}'
        assert tariff_names == tariff_names_exp, 'tariff_names is not the names of the tariffs'
        assert tariff_ids == tariff_ids_exp, 'tariff_ids is not the IDs of the tariffs'
        assert currency_iso_codes == currency_iso_codes_exp, (
            'currency_iso_codes is not the currencies of the tariffs'
        )
        assert validity_starts == validity_starts_exp, (
            'validity_starts is not the start dates of the tariffs'
        )
        assert validity_ends.isna().all(), 'validity_ends has a value that is not missing'
        assert last_edited_ats.notna().all(), 'last_edited_ats has a missing value'

        # Clean up - None
        # ===========================================================

    def test_load_from_a_database_without_tariffs(
        self, initialized_sqlite_db: tuple[SessionFactory, URL]
    ) -> None:
        r"""Test to load the tariffs from a database that has no tariffs defined."""

        # Setup
        # ===========================================================
        session_factory, _ = initialized_sqlite_db

        # Exercise
        # ===========================================================
        with session_factory() as session:
            model, result = load_tariff_model(session=session)

        # Verify
        # ===========================================================
        assert result.ok, f'result.ok is False: {result.short_msg}'
        assert model.empty, 'model.empty is False'

        # Clean up - None
        # ===========================================================
