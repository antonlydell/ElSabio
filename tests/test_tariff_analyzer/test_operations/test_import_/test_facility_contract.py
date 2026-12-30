# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Unit tests for the module `operations.tariff_analyzer.import_.facility_contract`."""

# Standard library
from datetime import date

# Third party
import duckdb

# Local
from elsabio.models.tariff_analyzer import FacilityContractImportDataFrameModel
from elsabio.operations.tariff_analyzer import get_facility_contract_import_interval

# =================================================================================================
# Tests
# =================================================================================================


class TestGetFacilityContractImportInterval:
    r"""Tests for the operation `get_facility_contract_import_interval`."""

    def test_interval_of_import_data(
        self, facility_contract_model_to_import: FacilityContractImportDataFrameModel
    ) -> None:
        r"""Get the first and last month of the facility contracts to import."""

        # Setup
        # ===========================================================
        import_model = duckdb.from_df(facility_contract_model_to_import.df)

        # Exercise
        # ===========================================================
        start_date, end_date, result = get_facility_contract_import_interval(
            import_model=import_model
        )

        # Verify
        # ===========================================================
        assert result.ok, f'result.ok is False: {result.short_msg}'
        assert start_date == date(2025, 10, 1), 'start_date is not 2025-10-01'
        assert end_date == date(2025, 12, 1), 'end_date is not 2025-12-01'

        # Clean up - None
        # ===========================================================

    def test_import_data_without_rows(
        self, facility_contract_model_to_import: FacilityContractImportDataFrameModel
    ) -> None:
        r"""Import data without rows gives a failed result and no interval."""

        # Setup
        # ===========================================================
        import_model = duckdb.from_df(facility_contract_model_to_import.df).limit(0)

        # Exercise
        # ===========================================================
        _, _, result = get_facility_contract_import_interval(import_model=import_model)

        # Verify
        # ===========================================================
        assert not result.ok, 'result.ok is True'

        # Clean up - None
        # ===========================================================
