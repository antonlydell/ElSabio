# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The access checks of the web app.

The checks ask the decision point of the web app about the logged-in user.
"""

# Standard library
from collections.abc import Callable, Mapping
from functools import wraps
from typing import Any, overload

# Third party
import streamlit as st
from streamlit.navigation.page import StreamlitPage

# Local
from elsabio.app._pages import VIEW, Pages, page_resource
from elsabio.app.authentication import get_current_user
from elsabio.app.resources import pdp
from elsabio.authorization import Action, Decision, Resource, decide
from elsabio.models import AdminRole as AdminRole
from elsabio.models import PendingRole as PendingRole
from elsabio.models import Role as Role
from elsabio.models import SuperuserRole as SuperuserRole
from elsabio.models import User
from elsabio.models import UserRole as UserRole
from elsabio.models import ViewerRole as ViewerRole


def evaluate(
    action: Action,
    resource: Resource,
    context: Mapping[str, Any] | None = None,
    user: User | None = None,
) -> Decision:
    r"""Decide if a user can do an action on a resource.

    Parameters
    ----------
    action : elsabio.authorization.Action
        What the user wants to do.

    resource : elsabio.authorization.Resource
        What the user wants to access.

    context : Mapping[str, Any] or None, default None
        The attributes of the request that do not belong to the user, the action
        or the resource. None means that the request has no such attributes.

    user : elsabio.models.User or None, default None
        The user that asks for access. If None the logged-in user is used.

    Returns
    -------
    elsabio.authorization.Decision
        The decision of the request. A request with no logged-in user is denied.
    """

    return decide(
        pdp,
        user=get_current_user() if user is None else user,
        action=action,
        resource=resource,
        context=context,
    )


# The type checker can infer the parameters P from a callable only. The first overload has
# no callable, so it takes P from the decorated function instead.
@overload
def authorized[**P, R](
    action: Action,
    resource: Resource,
    context: Mapping[str, Any] | None = None,
    redirect: str | StreamlitPage | None = None,
) -> Callable[[Callable[P, R]], Callable[P, R | None]]: ...


@overload
def authorized[**P, R](
    action: Action,
    resource: Callable[P, Resource],
    context: Mapping[str, Any] | Callable[P, Mapping[str, Any]] | None = None,
    redirect: str | StreamlitPage | None = None,
) -> Callable[[Callable[P, R]], Callable[P, R | None]]: ...


@overload
def authorized[**P, R](
    action: Action,
    resource: Resource,
    context: Callable[P, Mapping[str, Any]],
    redirect: str | StreamlitPage | None = None,
) -> Callable[[Callable[P, R]], Callable[P, R | None]]: ...


def authorized[**P, R](
    action: Action,
    resource: Resource | Callable[P, Resource],
    context: Mapping[str, Any] | Callable[P, Mapping[str, Any]] | None = None,
    redirect: str | StreamlitPage | None = None,
) -> Callable[[Callable[P, R]], Callable[P, R | None]]:
    r"""Run a function only if the logged-in user can do an action on a resource.

    Parameters
    ----------
    action : elsabio.authorization.Action
        What the user wants to do.

    resource : elsabio.authorization.Resource or Callable[P, elsabio.authorization.Resource]
        What the user wants to access. A callable gets
        the arguments of the decorated function.

    context : Mapping[str, Any] or Callable[P, Mapping[str, Any]] or None, default None
        The attributes of the request that do not belong to the user, the action
        or the resource. A callable gets the arguments of the decorated function.

    redirect : str or streamlit.navigation.page.StreamlitPage or None, default None
        The page to go to when the request is denied. See :func:`streamlit.switch_page`.
        If None the decorated function returns None when the request is denied.

    Returns
    -------
    Callable[[Callable[P, R]], Callable[P, R | None]]
        The decorator of the function to guard.
    """

    def decorator(func: Callable[P, R]) -> Callable[P, R | None]:
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R | None:
            decision = evaluate(
                action=action,
                resource=resource(*args, **kwargs) if callable(resource) else resource,
                context=context(*args, **kwargs) if callable(context) else context,
            )

            if decision.decision:
                return func(*args, **kwargs)

            if redirect is not None:
                st.switch_page(redirect)

            return None

        return wrapper

    return decorator


def can_view(user: User | None, page: Pages) -> bool:
    r"""Check if a user can view a page.

    Parameters
    ----------
    user : elsabio.models.User or None
        The user that asks for access. None means that no user is logged in.

    page : elsabio.app._pages.Pages
        The page to view.

    Returns
    -------
    bool
        True if the user can view the page and False otherwise.
    """

    if user is None:
        return False

    return evaluate(action=VIEW, resource=page_resource(page), user=user).decision
