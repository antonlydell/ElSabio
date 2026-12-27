# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The enforcement logic that asks a decision point about a user."""

# Standard library
from collections.abc import Mapping
from typing import Any

# Local
from elsabio.authorization.models import Action, Decision, Resource, Subject
from elsabio.authorization.policy import SUBJECT_RANK, PolicyDecisionPoint
from elsabio.models import User


def subject_from_user(user: User) -> Subject:
    r"""Make the subject of an access evaluation from a user.

    Parameters
    ----------
    user : elsabio.models.User
        The user that asks for access.

    Returns
    -------
    elsabio.authorization.Subject
        The subject. Its properties are the name of the role in `role`, the
        rank of the role in `rank` and the names of the custom roles in `custom_roles`.
    """

    return Subject(
        type=user.user_type,
        id=str(user.user_id),
        properties={
            'role': user.role.name,
            SUBJECT_RANK: user.role.rank,
            'custom_roles': list(user.custom_roles),
        },
    )


def decide(
    pdp: PolicyDecisionPoint,
    user: User | None,
    action: Action,
    resource: Resource,
    context: Mapping[str, Any] | None = None,
) -> Decision:
    r"""Decide if a user can perform an action on a resource.

    A request with no user is denied without a call to the decision point.

    Parameters
    ----------
    pdp : elsabio.authorization.PolicyDecisionPoint
        The decision point to ask.

    user : elsabio.models.User or None
        The user that asks for access. None means that no user is logged in.

    action : elsabio.authorization.Action
        What the user wants to do.

    resource : elsabio.authorization.Resource
        What the user wants to access.

    context : Mapping[str, Any] or None, default None
        The attributes of the request that do not belong to the user, the action
        or the resource. None means that the request has no such attributes.

    Returns
    -------
    elsabio.authorization.Decision
        The decision of the request.
    """

    if user is None:
        return Decision(decision=False)

    return pdp.evaluate(
        subject=subject_from_user(user),
        action=action,
        resource=resource,
        context={} if context is None else context,
    )
