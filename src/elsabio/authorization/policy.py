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

# The property of a subject that holds the rank of its role.
SUBJECT_RANK = 'rank'


def rule_key(*, action: Action, resource: Resource) -> RuleKey:
    r"""Make the key of the rule for an action on a resource.

    Parameters
    ----------
    action : elsabio.authorization.Action
        The action that the rule is for.

    resource : elsabio.authorization.Resource
        The resource that the rule is for.

    Returns
    -------
    elsabio.authorization.RuleKey
        The type of the resource, the ID of the resource and the name of the action.

    Examples
    --------
    >>> rule_key(action=Action(name='view'), resource=Resource(type='page', id='home'))
    ('page', 'home', 'view')
    """

    return resource.type, resource.id, action.name


class PolicyDecisionPoint(Protocol):
    r"""The interface of a decision point."""

    def evaluate(
        self,
        subject: Subject,
        action: Action,
        resource: Resource,
        context: Mapping[str, Any],
    ) -> Decision:
        r"""Decide if a subject can perform an action on a resource.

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

    The property :data:`SUBJECT_RANK` of the subject holds its rank. A request with no
    rule is denied, and so is a request from a subject with no rank.

    Parameters
    ----------
    rules : Mapping[elsabio.authorization.RuleKey, elsabio.models.Role]
        The role that each request requires. Make a key with :func:`rule_key`.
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

        required_role = self._rules.get(rule_key(action=action, resource=resource))
        rank = subject.properties.get(SUBJECT_RANK)

        if required_role is None or rank is None:
            return Decision(decision=False)

        return Decision(decision=rank >= required_role.rank)
