# ElSabio
# Copyright (C) 2025-present Anton Lydell
# SPDX-License-Identifier: GPL-3.0-or-later
# See the LICENSE file in the project root for details.

r"""The core database tables."""

# Standard library
from datetime import datetime
from typing import ClassVar
from uuid import UUID, uuid4

# Third party
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    and_,
    or_,
)
from sqlalchemy.dialects.sqlite import INTEGER as SQLITE_INTEGER
from sqlalchemy.orm import (
    Mapped,
    attribute_keyed_dict,
    mapped_column,
    relationship,
)
from sqlalchemy.sql.expression import false, true

# Local
from elsabio.database.base import AuditColumnsMixin, Base
from elsabio.models import UserType


class Role(AuditColumnsMixin, Base):
    r"""The level of permission of a user.

    Attributes
    ----------
    role_id : int
        The unique ID of the role. The primary key of the table.

    name : str
        The unique name of the role. Is indexed. Max length of 64 characters.

    rank : int
        The unique rank of the role. Is indexed. A role with a higher rank
        holds all the permissions of the roles with a lower rank.

    description : str or None
        A description of the role.

    updated_at : datetime.datetime or None
        The timestamp at which the role was last updated (UTC).

    updated_by : uuid.UUID or None
        The ID of the user that last updated the role.

    created_at : datetime.datetime
        The timestamp at which the role was created (UTC).
        Defaults to current timestamp.

    created_by : uuid.UUID or None
        The ID of the user that created the role.

    users : list[elsabio.database.models.User]
        The users that have the role.
    """

    columns__repr__: ClassVar[tuple[str, ...]] = (
        'role_id',
        'name',
        'rank',
        'description',
        'updated_at',
        'updated_by',
        'created_at',
        'created_by',
    )

    __tablename__ = 'role'

    role_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    rank: Mapped[int] = mapped_column(unique=True)
    description: Mapped[str | None]

    users: Mapped[list['User']] = relationship(back_populates='role')


class CustomRole(AuditColumnsMixin, Base):
    r"""A label that adapts how the pages look for the work of a user.

    A custom role gives no permissions.

    Attributes
    ----------
    role_id : int
        The unique ID of the custom role. The primary key of the table.

    name : str
        The unique name of the custom role. Is indexed. Max length of 64 characters.

    rank : int
        The rank of the custom role. Two custom roles can have the same rank.

    description : str or None
        A description of the custom role.

    updated_at : datetime.datetime or None
        The timestamp at which the custom role was last updated (UTC).

    updated_by : uuid.UUID or None
        The ID of the user that last updated the custom role.

    created_at : datetime.datetime
        The timestamp at which the custom role was created (UTC).
        Defaults to current timestamp.

    created_by : uuid.UUID or None
        The ID of the user that created the custom role.

    users : dict[uuid.UUID, elsabio.database.models.User]
        The users that have the custom role. The key is the ID of the user.
    """

    columns__repr__: ClassVar[tuple[str, ...]] = (
        'role_id',
        'name',
        'rank',
        'description',
        'updated_at',
        'updated_by',
        'created_at',
        'created_by',
    )

    __tablename__ = 'custom_role'

    role_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    rank: Mapped[int]
    description: Mapped[str | None]

    users: Mapped[dict[UUID, 'User']] = relationship(
        secondary='user_custom_role_link',
        back_populates='custom_roles',
        passive_deletes=True,
        collection_class=attribute_keyed_dict('user_id'),
    )


class User(AuditColumnsMixin, Base):
    r"""A person, a machine or an agent that ElSabio knows and authorizes.

    Attributes
    ----------
    user_id : uuid.UUID
        The unique ID of the user. The primary key of the table.
        If not specified :func:`uuid.uuid4` is used to generate the ID.

    user_type : str, default 'human'
        The kind of the user, a value of :class:`elsabio.models.UserType`.
        Max length of 32 characters.

    displayname : str or None
        A name of the user that is easy for a person to recognize.
        Max length of 150 characters.

    role_id : int
        The ID of the role of the user. Is indexed.

    disabled : bool, default False
        True if the user is disabled and False otherwise. Is indexed.

    disabled_at : datetime.datetime or None
        The timestamp at which the user was disabled (UTC).

    updated_at : datetime.datetime or None
        The timestamp at which the user was last updated (UTC).

    updated_by : uuid.UUID or None
        The ID of the user that last updated the user.

    created_at : datetime.datetime
        The timestamp at which the user was created (UTC).
        Defaults to current timestamp.

    created_by : uuid.UUID or None
        The ID of the user that created the user.

    role : elsabio.database.models.Role
        The role of the user.

    custom_roles : dict[str, elsabio.database.models.CustomRole]
        The custom roles of the user. The key is the name of the custom role.

    external_identities : list[elsabio.database.models.ExternalIdentity]
        The identities of the user at the identity providers.

    Notes
    -----
    The table is not named `user`, because that is a reserved
    word in PostgreSQL and SQL Server.
    """

    columns__repr__: ClassVar[tuple[str, ...]] = (
        'user_id',
        'user_type',
        'displayname',
        'role_id',
        'disabled',
        'disabled_at',
        'updated_at',
        'updated_by',
        'created_at',
        'created_by',
    )

    __tablename__ = 'elsabio_user'

    user_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_type: Mapped[str] = mapped_column(String(32), server_default=UserType.HUMAN.value)
    displayname: Mapped[str | None] = mapped_column(String(150))
    role_id: Mapped[int] = mapped_column(ForeignKey(Role.role_id))
    disabled: Mapped[bool] = mapped_column(server_default=false())
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    role: Mapped[Role] = relationship(back_populates='users')
    custom_roles: Mapped[dict[str, CustomRole]] = relationship(
        secondary='user_custom_role_link',
        back_populates='users',
        passive_deletes=True,
        collection_class=attribute_keyed_dict('name'),
        order_by=CustomRole.rank.desc(),
    )
    external_identities: Mapped[list['ExternalIdentity']] = relationship(
        back_populates='user', cascade='all, delete-orphan', passive_deletes=True
    )


Index(f'{User.__tablename__}_role_id_ix', User.role_id)
Index(f'{User.__tablename__}_disabled_ix', User.disabled)


class UserCustomRoleLink(Base):
    r"""The link between a user and a custom role.

    Attributes
    ----------
    user_id : uuid.UUID
        The ID of the user. Part of the primary key of the table.
        A delete of the user deletes the link.

    role_id : int
        The ID of the custom role. Part of the primary key of the table.
    """

    columns__repr__: ClassVar[tuple[str, ...]] = ('user_id', 'role_id')

    __tablename__ = 'user_custom_role_link'

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey(User.user_id, ondelete='CASCADE'), primary_key=True
    )
    role_id: Mapped[int] = mapped_column(ForeignKey(CustomRole.role_id), primary_key=True)


Index(
    f'{UserCustomRoleLink.__tablename__}_role_id__user_id_ix',
    UserCustomRoleLink.role_id,
    UserCustomRoleLink.user_id,
)


class ExternalIdentity(AuditColumnsMixin, Base):
    r"""The identity of a user at one identity provider.

    The pair of `issuer` and `subject` is unique.

    Attributes
    ----------
    external_identity_id : int
        The unique ID of the external identity. The primary key of the table.

    user_id : uuid.UUID
        The ID of the user that the identity belongs to. Is indexed.
        A delete of the user deletes the identity.

    issuer : str
        The issuer that the identity provider gives. Max length of 255 characters.

    subject : str
        The subject that the identity provider gives. Max length of 255 characters.

    provider_name : str
        The name of the identity provider. Max length of 150 characters.

    preferred_username : str or None
        The username at the identity provider. Max length of 320 characters.

    email : str or None
        The email address at the identity provider. Max length of 320 characters.

    name : str or None
        The name of the person at the identity provider. Max length of 150 characters.

    last_logged_in_at : datetime.datetime
        The timestamp of the last login with the identity (UTC).

    updated_at : datetime.datetime or None
        The timestamp at which the external identity was last updated (UTC).

    updated_by : uuid.UUID or None
        The ID of the user that last updated the external identity.

    created_at : datetime.datetime
        The timestamp at which the external identity was created (UTC).
        Defaults to current timestamp.

    created_by : uuid.UUID or None
        The ID of the user that created the external identity.

    user : elsabio.database.models.User
        The user that the identity belongs to.
    """

    columns__repr__: ClassVar[tuple[str, ...]] = (
        'external_identity_id',
        'user_id',
        'issuer',
        'subject',
        'provider_name',
        'preferred_username',
        'email',
        'name',
        'last_logged_in_at',
        'updated_at',
        'updated_by',
        'created_at',
        'created_by',
    )

    __tablename__ = 'external_identity'

    external_identity_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey(User.user_id, ondelete='CASCADE'))
    issuer: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(255))
    provider_name: Mapped[str] = mapped_column(String(150))
    preferred_username: Mapped[str | None] = mapped_column(String(320))
    email: Mapped[str | None] = mapped_column(String(320))
    name: Mapped[str | None] = mapped_column(String(150))
    last_logged_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(back_populates='external_identities')


Index(
    f'{ExternalIdentity.__tablename__}_issuer__subject_uix',
    ExternalIdentity.issuer,
    ExternalIdentity.subject,
    unique=True,
)
Index(f'{ExternalIdentity.__tablename__}_user_id_ix', ExternalIdentity.user_id)


class Invitation(AuditColumnsMixin, Base):
    r"""An invitation for a person to log in as a user that already exists.

    Attributes
    ----------
    invitation_id : int
        The unique ID of the invitation. The primary key of the table.

    user_id : uuid.UUID
        The ID of the invited user. Is indexed. A user can have several invitations.

    token_hash : str
        The unique hash of the token as a hex digest. Is indexed. Max length of 128 characters.

    token_hash_algorithm : str
        The name in :mod:`hashlib` of the algorithm of `token_hash`,
        e.g. 'sha256'. Max length of 32 characters.

    expires_at : datetime.datetime
        The timestamp at which the invitation expires (UTC).

    used_at : datetime.datetime or None
        The timestamp at which the invitation was used (UTC). None if it is not used.

    external_identity_id : int or None
        The ID of the external identity that used the invitation. None if it is not used.

    updated_at : datetime.datetime or None
        The timestamp at which the invitation was last updated (UTC).

    updated_by : uuid.UUID or None
        The ID of the user that last updated the invitation.

    created_at : datetime.datetime
        The timestamp at which the invitation was created (UTC).
        Defaults to current timestamp.

    created_by : uuid.UUID or None
        The ID of the user that created the invitation.

    user : elsabio.database.models.User
        The invited user.

    external_identity : elsabio.database.models.ExternalIdentity or None
        The external identity that used the invitation.
    """

    columns__repr__: ClassVar[tuple[str, ...]] = (
        'invitation_id',
        'user_id',
        'token_hash',
        'token_hash_algorithm',
        'expires_at',
        'used_at',
        'external_identity_id',
        'updated_at',
        'updated_by',
        'created_at',
        'created_by',
    )

    __tablename__ = 'invitation'

    invitation_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey(User.user_id))
    token_hash: Mapped[str] = mapped_column(String(128), unique=True)
    token_hash_algorithm: Mapped[str] = mapped_column(String(32))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    external_identity_id: Mapped[int | None] = mapped_column(
        ForeignKey(ExternalIdentity.external_identity_id)
    )

    user: Mapped[User] = relationship()
    external_identity: Mapped[ExternalIdentity | None] = relationship()


Index(f'{Invitation.__tablename__}_user_id_ix', Invitation.user_id)


class WebLogin(Base):
    r"""A record of an interactive login in the web app.

    A login that is rejected is also recorded. The combination of `issuer`,
    `subject` and `logged_in_at` is unique, so each login has one record.

    Attributes
    ----------
    web_login_id : int
        The unique ID of the web login. The primary key of the table.

    user_id : uuid.UUID or None
        The ID of the user that logged in. None if the identity is unknown.

    external_identity_id : int or None
        The ID of the external identity of the login. None if the identity is unknown.

    issuer : str
        The issuer that the identity provider gives. Max length of 255 characters.

    subject : str
        The subject that the identity provider gives. Max length of 255 characters.

    provider_name : str
        The name of the identity provider. Max length of 150 characters.

    logged_in_at : datetime.datetime
        The timestamp of the login (UTC).

    success : bool
        True if the login was accepted and False if it was rejected.

    error_code : str or None
        The code of the reason for the rejection. None if and only if
        `success` is True. Max length of 64 characters.

    reason : str or None
        A description of the reason for the rejection.

    user_agent : str or None
        The user agent of the browser. Max length of 512 characters.

    device : str
        The kind of device of the login. Max length of 64 characters.

    user : elsabio.database.models.User or None
        The user that logged in.

    external_identity : elsabio.database.models.ExternalIdentity or None
        The external identity of the login.
    """

    columns__repr__: ClassVar[tuple[str, ...]] = (
        'web_login_id',
        'user_id',
        'external_identity_id',
        'issuer',
        'subject',
        'provider_name',
        'logged_in_at',
        'success',
        'error_code',
        'reason',
        'user_agent',
        'device',
    )

    __tablename__ = 'web_login'

    web_login_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(SQLITE_INTEGER(), 'sqlite'), Identity(), primary_key=True
    )
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey(User.user_id))
    external_identity_id: Mapped[int | None] = mapped_column(
        ForeignKey(ExternalIdentity.external_identity_id)
    )
    issuer: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(255))
    provider_name: Mapped[str] = mapped_column(String(150))
    logged_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    success: Mapped[bool] = mapped_column()
    error_code: Mapped[str | None] = mapped_column(String(64))
    reason: Mapped[str | None] = mapped_column(Text)
    user_agent: Mapped[str | None] = mapped_column(String(512))
    device: Mapped[str] = mapped_column(String(64))

    user: Mapped[User | None] = relationship()
    external_identity: Mapped[ExternalIdentity | None] = relationship()

    __table_args__ = (
        CheckConstraint(
            or_(
                and_(success == true(), error_code.is_(None)),
                and_(success == false(), error_code.is_not(None)),
            ),
            name='ck_web_login_success_error_code',
        ),
    )


Index(
    f'{WebLogin.__tablename__}_issuer__subject__logged_in_at_uix',
    WebLogin.issuer,
    WebLogin.subject,
    WebLogin.logged_in_at,
    unique=True,
)
Index(
    f'{WebLogin.__tablename__}_user_id__logged_in_at_ix',
    WebLogin.user_id,
    WebLogin.logged_in_at,
)
Index(
    f'{WebLogin.__tablename__}_error_code__logged_in_at_ix',
    WebLogin.error_code,
    WebLogin.logged_in_at,
)


class Currency(AuditColumnsMixin, Base):
    r"""The currencies of the application.

    Parameters
    ----------
    currency_id : int
        The unique ID of the currency. The primary key of the table.

    iso_code : str
        The unique ISO code of the currency. Is indexed. Max length of 64 characters.

    name : str
        The name of the currency.

    minor_unit_name : str
        The name of the minor unit of the currency e.g. öre.

    minor_per_major : int
        The number of minor units that make up one major unit of the currency.
        E.g. 100 öre = 1 SEK.

    display_decimals : int, default 2
        The number of decimals to display for the currency.

    symbol : str
        The symbol of the currency.

    symbol_minor_unit : str or None
        The symbol of the minor unit of the currency.

    description : str or None
        A description of the currency.

    updated_at : datetime.datetime or None
        The timestamp at which the currency was last updated (UTC).

    updated_by : uuid.UUID or None
        The ID of the user that last updated the currency.

    created_at : datetime.datetime
        The timestamp at which the currency was created (UTC).
        Defaults to current timestamp.

    created_by : uuid.UUID or None
        The ID of the user that created the currency.
    """

    columns__repr__: ClassVar[tuple[str, ...]] = (
        'currency_id',
        'iso_code',
        'name',
        'minor_unit_name',
        'minor_per_major',
        'display_decimals',
        'symbol',
        'symbol_minor_unit',
        'description',
        'updated_at',
        'updated_by',
        'created_at',
        'created_by',
    )

    __tablename__ = 'currency'

    currency_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    iso_code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str]
    minor_unit_name: Mapped[str]
    minor_per_major: Mapped[int]
    display_decimals: Mapped[int] = mapped_column(server_default='2')
    symbol: Mapped[str | None]
    symbol_minor_unit: Mapped[str | None]
    description: Mapped[str | None]


class Unit(AuditColumnsMixin, Base):
    r"""The units of the application.

    Parameters
    ----------
    unit_id : int
        The unique ID of the unit. The primary key of the table.

    code : str
        The unique code of the unit. Is indexed. Max length of 64 characters.

    display_name : str
        The display name of the unit.

    description : str or None
        A description of the unit.

    updated_at : datetime.datetime or None
        The timestamp at which the unit was last updated (UTC).

    updated_by : uuid.UUID or None
        The ID of the user that last updated the unit.

    created_at : datetime.datetime
        The timestamp at which the unit was created (UTC).
        Defaults to current timestamp.

    created_by : uuid.UUID or None
        The ID of the user that created the unit.
    """

    columns__repr__: ClassVar[tuple[str, ...]] = (
        'unit_id',
        'code',
        'display_name',
        'description',
        'updated_at',
        'updated_by',
        'created_at',
        'created_by',
    )

    __tablename__ = 'unit'

    unit_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    display_name: Mapped[str]
    description: Mapped[str | None]


class SerieType(AuditColumnsMixin, Base):
    r"""The types of meter data series.

    Parameters
    ----------
    serie_type_id : int
        The unique ID of the serie type. The primary key of the table.

    code : str
        The unique code of the serie type. Is indexed. Max length of 64 characters.

    name : str or None
        A descriptive name of the serie type.

    external_id : str or None
        The unique external ID of the serie type. Is indexed. Max length of 150 characters.

    description : str or None
        A description of the serie type.

    updated_at : datetime.datetime or None
        The timestamp at which the serie type was last updated (UTC).

    updated_by : uuid.UUID or None
        The ID of the user that last updated the serie type.

    created_at : datetime.datetime
        The timestamp at which the serie type was created (UTC).
        Defaults to current timestamp.

    created_by : uuid.UUID or None
        The ID of the user that created the serie type.
    """

    columns__repr__: ClassVar[tuple[str, ...]] = (
        'serie_type_id',
        'code',
        'name',
        'external_id',
        'description',
        'updated_at',
        'updated_by',
        'created_at',
        'created_by',
    )

    __tablename__ = 'serie_type'

    serie_type_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str | None]
    external_id: Mapped[str | None] = mapped_column(String(150))
    description: Mapped[str | None]
