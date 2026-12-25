# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The models of an access evaluation.

The names of the models and their fields come from the OpenID AuthZEN Authorization API 1.0.
"""

# Standard library
from collections.abc import Mapping
from typing import Any

# Third party
from pydantic import Field

# Local
from elsabio.models.core import BaseModel


class Subject(BaseModel):
    r"""The user that asks for access.

    The pair of `type` and `id` is unique.

    Attributes
    ----------
    type : str
        The type of the subject.

    id : str
        The ID of the subject.

    properties : Mapping[str, Any], default {}
        The attributes of the subject to base the decision on.
    """

    type: str
    id: str
    properties: Mapping[str, Any] = Field(default_factory=dict)


class Action(BaseModel):
    r"""What the subject wants to do.

    Attributes
    ----------
    name : str
        The name of the action.

    properties : Mapping[str, Any], default {}
        The attributes of the action to base the decision on.
    """

    name: str
    properties: Mapping[str, Any] = Field(default_factory=dict)


class Resource(BaseModel):
    r"""What the subject wants to access.

    The pair of `type` and `id` is unique.

    Attributes
    ----------
    type : str
        The type of the resource.

    id : str
        The ID of the resource.

    properties : Mapping[str, Any], default {}
        The attributes of the resource to base the decision on.
    """

    type: str
    id: str
    properties: Mapping[str, Any] = Field(default_factory=dict)


class Decision(BaseModel):
    r"""The answer to an access evaluation.

    Attributes
    ----------
    decision : bool
        True if the request is permitted and False if it is denied.

    context : Mapping[str, Any], default {}
        More information about the decision.
    """

    decision: bool
    context: Mapping[str, Any] = Field(default_factory=dict)
