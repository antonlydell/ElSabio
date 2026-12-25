# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The decision points that permit or deny an access evaluation."""

# Standard library
from collections.abc import Mapping
from typing import Any, Protocol

# Local
from elsabio.authorization.models import Action, Decision, Resource, Subject
from elsabio.models import Role

# The type of the resource, the ID of the resource and the name of the action.
type RuleKey = tuple[str, str, str]


class PolicyDecisionPoint(Protocol):
    r"""The interface of a decision point."""

    def evaluate(
        self,
        subject: Subject,
        action: Action,
        resource: Resource,
        context: Mapping[str, Any],
    ) -> Decision:
        r"""Decide if a subject can do an action on a resource.

        Parameters
        ----------
        subject : elsabio.authorization.Subject
            The user that asks for access.

        action : elsabio.authorization.Action
            What the subject wants to do.

        resource : elsabio.authorization.Resource
            What the subject wants to access.

        context : Mapping[str, Any]
            The attributes of the request that do not belong to
            the subject, the action or the resource.

        Returns
        -------
        elsabio.authorization.Decision
            The decision of the request.
        """


class RankPolicy:
    r"""A decision point that compares the rank of the subject with a required role.

    The property `rank` of the subject holds its rank. A request with no
    rule is denied, and so is a request from a subject with no rank.

    Parameters
    ----------
    rules : Mapping[elsabio.authorization.RuleKey, elsabio.models.Role]
        The role that each request requires. The key is the type
        of the resource, the ID of the resource and the name of the action.
    """

    def __init__(self, rules: Mapping[RuleKey, Role]) -> None:
        self._rules = dict(rules)

    def evaluate(
        self,
        subject: Subject,
        action: Action,
        resource: Resource,
        context: Mapping[str, Any],  # noqa: ARG002
    ) -> Decision:
        r"""Permit the request if the subject has at least the rank of the required role.

        Parameters
        ----------
        subject : elsabio.authorization.Subject
            The user that asks for access. Its type does not affect the decision.

        action : elsabio.authorization.Action
            What the subject wants to do.

        resource : elsabio.authorization.Resource
            What the subject wants to access.

        context : Mapping[str, Any]
            Does not affect the decision.

        Returns
        -------
        elsabio.authorization.Decision
            The decision of the request.
        """

        required_role = self._rules.get((resource.type, resource.id, action.name))
        rank = subject.properties.get('rank')

        if required_role is None or rank is None:
            return Decision(decision=False)

        return Decision(decision=rank >= required_role.rank)
