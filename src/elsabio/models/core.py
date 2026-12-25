# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The core data models of ElSabio."""

# Standard library
from collections.abc import Hashable
from datetime import datetime
from enum import StrEnum
from typing import Any, ClassVar
from uuid import UUID

# Third party
import pandas as pd
from pydantic import BaseModel as PydanticBaseModel
from pydantic import ConfigDict, Field, ValidationError

# Local
from elsabio.exceptions import ElSabioError

type DtypeMapping = dict[Hashable, str]
type ColumnList = list[str]


class SerieTypeEnum(StrEnum):
    r"""The available meter data serie types.

    Members
    -------
    ACTIVE_ENERGY_CONS
        Active energy consumption.

    ACTIVE_ENERGY_PROD
        Active energy production.

    REACTIVE_ENERGY_CONS
        Reactive energy consumption.

    REACTIVE_ENERGY_PROD
        Reactive energy production.

    APPARENT_ENERGY_CONS
        Apparent energy consumption.

    APPARENT_ENERGY_PROD
        Apparent energy production.

    ACTIVE_POWER_CONS
        Active power consumption.

    ACTIVE_POWER_PROD
        Active power production.

    REACTIVE_POWER_CONS
        Reactive power consumption.

    REACTIVE_POWER_PROD
        Reactive power production.

    APPARENT_POWER_CONS
        Apparent power consumption.

    APPARENT_POWER_PROD
        Apparent power production.

    MAX_ACTIVE_POWER_CONS
        Maximum active power consumption.

    MAX_ACTIVE_POWER_PROD
        Maximum active power production.

    MAX_REACTIVE_POWER_CONS
        Maximum reactive power consumption.

    MAX_REACTIVE_POWER_PROD
        Maximum reactive power production.

    MAX_APPARENT_POWER_CONS
        Maximum apparent power consumption.

    MAX_APPARENT_POWER_PROD
        Maximum apparent power production.

    MAX_DEB_ACTIVE_POWER_CONS_HIGH_LOAD
        Maximum debitable active power consumption during the high load period.

    MAX_DEB_ACTIVE_POWER_CONS_LOW_LOAD
        Maximum debitable active power consumption during the low load period.
    """

    ACTIVE_ENERGY_CONS = 'active_energy_cons'
    ACTIVE_ENERGY_PROD = 'active_energy_prod'
    REACTIVE_ENERGY_CONS = 'reactive_energy_cons'
    REACTIVE_ENERGY_PROD = 'reactive_energy_prod'
    APPARENT_ENERGY_CONS = 'apparent_energy_cons'
    APPARENT_ENERGY_PROD = 'apparent_energy_prod'

    ACTIVE_POWER_CONS = 'active_power_cons'
    ACTIVE_POWER_PROD = 'active_power_prod'
    REACTIVE_POWER_CONS = 'reactive_power_cons'
    REACTIVE_POWER_PROD = 'reactive_power_prod'
    APPARENT_POWER_CONS = 'apparent_power_cons'
    APPARENT_POWER_PROD = 'apparent_power_prod'

    MAX_ACTIVE_POWER_CONS = 'max_active_power_cons'
    MAX_ACTIVE_POWER_PROD = 'max_active_power_prod'
    MAX_REACTIVE_POWER_CONS = 'max_reactive_power_cons'
    MAX_REACTIVE_POWER_PROD = 'max_reactive_power_prod'
    MAX_APPARENT_POWER_CONS = 'max_apparent_power_cons'
    MAX_APPARENT_POWER_PROD = 'max_apparent_power_prod'

    MAX_DEB_ACTIVE_POWER_CONS_HIGH_LOAD = 'max_deb_active_power_cons_high_load'
    MAX_DEB_ACTIVE_POWER_CONS_LOW_LOAD = 'max_deb_active_power_cons_low_load'


class BaseModel(PydanticBaseModel):
    r"""The BaseModel that all models inherit from."""

    model_config = ConfigDict(from_attributes=True, arbitrary_types_allowed=True, frozen=True)

    def __init__(self, **kwargs: Any) -> None:
        try:
            super().__init__(**kwargs)
        except ValidationError as e:
            raise ElSabioError(str(e)) from None


class RoleName(StrEnum):
    r"""The names of the default roles.

    Members
    -------
    PENDING
        A user that an Admin has not approved yet.

    VIEWER
        A user that can look at data but change nothing.

    USER
        The normal role.

    SUPERUSER
        A user that manages domain objects such as tariffs.

    ADMIN
        A user that administrates the ElSabio installation.
    """

    PENDING = 'Pending'
    VIEWER = 'Viewer'
    USER = 'User'
    SUPERUSER = 'Superuser'
    ADMIN = 'Admin'


class UserType(StrEnum):
    r"""The kinds of users.

    Members
    -------
    HUMAN
        A person.

    MACHINE
        A program of the grid company.

    AGENT
        An AI agent with its own identity at the identity provider.
    """

    HUMAN = 'human'
    MACHINE = 'machine'
    AGENT = 'agent'


class Role(BaseModel):
    r"""The level of permission of a user.

    Compare `name` with :class:`RoleName` or compare `rank`.
    Never compare two roles with ``==``.

    Attributes
    ----------
    name : str
        The unique name of the role.

    rank : int
        The unique rank of the role. A role with a higher rank
        holds all the permissions of the roles with a lower rank.

    description : str or None, default None
        A description of the role.

    Notes
    -----
    The operator ``==`` compares all the fields. Two roles with the same name
    and rank but with different descriptions are therefore not equal.
    """

    name: str
    rank: int
    description: str | None = None


PendingRole = Role(
    name=RoleName.PENDING,
    rank=0,
    description='A user who has logged in but whom an Admin has not approved yet.',
)
ViewerRole = Role(
    name=RoleName.VIEWER,
    rank=1,
    description='A person who may look at data but change nothing.',
)
UserRole = Role(
    name=RoleName.USER,
    rank=2,
    description='A person who runs calculations, compares tariffs and makes exports.',
)
SuperuserRole = Role(
    name=RoleName.SUPERUSER,
    rank=3,
    description='A domain expert who may create, modify and delete domain objects such as tariffs.',
)
AdminRole = Role(
    name=RoleName.ADMIN,
    rank=4,
    description='A person who administrates the ElSabio installation and its users.',
)

DEFAULT_ROLES = (PendingRole, ViewerRole, UserRole, SuperuserRole, AdminRole)


class CustomRole(BaseModel):
    r"""A label that adapts how the pages look for the work of a user.

    A custom role gives no permissions.

    Attributes
    ----------
    name : str
        The unique name of the custom role.

    rank : int
        The rank of the custom role. Two custom roles can have the same rank.

    description : str or None, default None
        A description of the custom role.
    """

    name: str
    rank: int
    description: str | None = None


class User(BaseModel):
    r"""A person, a machine or an agent that ElSabio knows and authorizes.

    Attributes
    ----------
    user_id : uuid.UUID
        The unique ID of the user.

    role : elsabio.models.Role
        The role of the user.

    user_type : elsabio.models.UserType, default elsabio.models.UserType.HUMAN
        The kind of the user.

    displayname : str or None, default None
        A name of the user that is easy for a person to recognize.

    custom_roles : dict[str, elsabio.models.CustomRole], default {}
        The custom roles of the user. The key is the name of the custom role.

    disabled : bool, default False
        True if the user is disabled and False otherwise.

    disabled_at : datetime.datetime or None, default None
        The timestamp at which the user was disabled (UTC).
    """

    user_id: UUID
    role: Role
    user_type: UserType = UserType.HUMAN
    displayname: str | None = None
    custom_roles: dict[str, CustomRole] = Field(default_factory=dict)
    disabled: bool = False
    disabled_at: datetime | None = None

    def is_authorized(self, role: Role | None) -> bool:
        r"""Check if the role of the user has at least the rank of a required role.

        Parameters
        ----------
        role : elsabio.models.Role or None
            The required role. If None each user is authorized.

        Returns
        -------
        bool
            True if the user is authorized and False otherwise.
        """

        return role is None or self.role.rank >= role.rank


class BaseDataFrameModel(BaseModel):
    r"""The base model that all DataFrame models will inherit from.

    A DataFrame model represents a database table, a query or some other table like structure.
    using a :class:`pandas.DataFrame`. The DataFrame is accessible from the `df` attribute.
    Each column name of the DataFrame should be implemented as a class variable starting with
    the prefix "c_", e.g. `c_name: ClassVar[str] = 'name'` for a name column. The class variables
    listed below should be defined for each subclass of this model.

    Class Variables
    ---------------
    dtypes : ClassVar[dict[str, str]]
        The mapping of column names to their pandas data types.

    duckdb_dtypes : ClassVar[dict[str, str]]
        The mapping of column names to their DuckDB data types.

    index_cols : ClassVar[list[str]]
        The index columns of the DataFrame.

    parse_dates : ClassVar[list[str]]
        The columns of the DataFrame that should be parsed into datetime columns.

    Parameters
    ----------
    df : pandas.DataFrame
        The contents of the model as a DataFrame.
    """

    dtypes: ClassVar[DtypeMapping] = {}
    duckdb_dtypes: ClassVar[DtypeMapping] = {}
    index_cols: ClassVar[ColumnList] = []
    parse_dates: ClassVar[ColumnList] = []

    df: pd.DataFrame

    @property
    def shape(self) -> tuple[int, int]:
        r"""The shape (rows, cols) of the DataFrame."""

        return self.df.shape

    @property
    def index(self) -> pd.Index:
        r"""The index column(s) of the DataFrame."""

        return self.df.index

    @property
    def row_count(self) -> int:
        r"""The number of rows of the DataFrame."""

        return self.df.shape[0]

    @property
    def empty(self) -> bool:
        r"""Check if the DataFrame is empty or not."""

        return self.row_count == 0

    @property
    def col_dtypes(self) -> pd.Series:
        r"""The dtypes of the columns of the DataFrame."""

        return self.df.dtypes


class SerieTypeMappingDataFrameModel(BaseDataFrameModel):
    r"""A model of the serie types for mapping `code` to `serie_type_id`.

    Parameters
    ----------
    serie_type_id : int
        The unique ID of the serie type.

    code : str
        The unique code of the serie type.
    """

    c_serie_type_id: ClassVar[str] = 'serie_type_id'
    c_code: ClassVar[str] = 'code'

    dtypes: ClassVar[DtypeMapping] = {
        c_serie_type_id: 'uint32[pyarrow]',
        c_code: 'string[pyarrow]',
    }
