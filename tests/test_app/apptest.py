# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""Helpers that reach into Streamlit where the public API of AppTest falls short.

The helpers depend on parts of Streamlit that are not public, for example private methods,
protobuf messages and the JSON layout of element configs. These may change in any
release of Streamlit. All such dependencies are gathered in this module so that an
upgrade of Streamlit breaks one place with a clear cause.
"""

# Standard library
import json

# Third party
from streamlit.testing.v1.element_tree import Dataframe


def column_timezone(df: Dataframe, column: str) -> str | None:
    r"""Get the timezone that a datetime column of a dataframe is rendered in.

    The timezone is set by the ``timezone`` parameter of ``st.column_config.DatetimeColumn``.
    AppTest exposes the column config only as the JSON that is sent to the browser.

    Parameters
    ----------
    df : streamlit.testing.v1.element_tree.Dataframe
        The rendered dataframe.

    column : str
        The name of the datetime column.

    Returns
    -------
    str or None
        The timezone of `column` and None if `column` has no timezone configured.

    Raises
    ------
    AssertionError
        If `df` has no configuration for `column`.
    """

    column_config = json.loads(df.proto.columns)
    assert column in column_config, f'The dataframe has no config for column {column!r}!'

    timezone: str | None = column_config[column].get('type_config', {}).get('timezone')

    return timezone
