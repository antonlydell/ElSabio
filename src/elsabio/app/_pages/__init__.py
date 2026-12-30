# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The pages of the ElSabio web app."""

# Standard library
from enum import StrEnum

# Local
from elsabio.authorization import Action, Resource
from elsabio.models import PendingRole, Role, SuperuserRole

VIEW = Action(name='view')


class Pages(StrEnum):
    r"""The pages of the application."""

    INIT = '_pages/init.py'
    HOME = '_pages/home.py'
    SIGN_IN = '_pages/sign_in.py'
    TARIFF_DESIGN = '_pages/tariff_analyzer/tariff_design.py'


# The role required to use a gated page. A user of a role of higher rank may use it too.
# Each gated page must have an entry, because a page with no required role is denied.
REQUIRED_ROLES: dict[Pages, Role] = {
    Pages.HOME: PendingRole,
    Pages.TARIFF_DESIGN: SuperuserRole,
}


def page_resource(page: Pages) -> Resource:
    r"""Make the resource of an access evaluation from a page.

    Parameters
    ----------
    page : elsabio.app._pages.Pages
        The page to access.

    Returns
    -------
    elsabio.authorization.Resource
        The resource. Its ID is the path of the page.
    """

    return Resource(type='page', id=page)


# The Public API
__all__ = ['REQUIRED_ROLES', 'VIEW', 'Pages', 'page_resource']
