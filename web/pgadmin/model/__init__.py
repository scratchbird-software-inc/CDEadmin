##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Defines the models for the configuration database.

If any of the models are updated, you (yes, you, the developer) MUST do two
things:

1) Increment SCHEMA_VERSION below

2) Create an Alembic migratio to ensure that the appropriate changes are
   made to the config database to upgrade it to the new version.
"""

from flask_babel import gettext
from flask_security import UserMixin, RoleMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.ext.mutable import MutableDict
import sqlalchemy.types as types
import json
import uuid
import config

##########################################################################
#
# The schema version is used to track when upgrades are needed to the
# configuration database. Increment this whenever changes are made to the
# model or data, AND ensure the upgrade code is added to setup.py
#
##########################################################################

# 60 (2026-11-05): user_preferences.value is unbounded text
# (migration cde_user_preference_text_v1).
# 61 (2026-11-15): cde_project.parent_project_id hierarchical project DAG
# (migration cde_project_hierarchy_v1).
# 62 (2026-12-01): BI jobs, their saved connections and deprecation records
# (migration cde_bi_jobs_v1).
# 65 (2026-12-02): BI job library organisation and sharing (migration cde_bi_jobs_v4).
# 66 (2026-12-02): BI job delivery: alerts and subscriptions on a job's displays and dashboards (migration cde_bi_jobs_v5).
# 67 (2026-12-02): BI job embeds: signed, off-by-default embeds of a job's display or dashboard (migration cde_bi_jobs_v6).
# 68 (2026-12-02): BI job publications to the dashboard server and their devices (migration cde_bi_jobs_v7).
# 69 (2026-12-02): user-defined AI provider records for Analytics drafting; never a key (migration cde_bi_jobs_v8).
SCHEMA_VERSION = 69

##########################################################################
#
# And now we return to our regularly scheduled programming:
#
##########################################################################

db = SQLAlchemy(
    engine_options={
        'pool_size': config.CONFIG_DATABASE_CONNECTION_POOL_SIZE,
        'max_overflow': config.CONFIG_DATABASE_CONNECTION_MAX_OVERFLOW})


USER_ID = 'user.id'
SERVER_ID = 'server.id'
ENDPOINT_ID = 'cde_endpoint.id'
WORKSPACE_ID = 'cde_workspace.id'
PROJECT_ID = 'cde_project.id'
CASCADE_STR = "all, delete-orphan"


class UserScopedMixin:
    """Mixin for models that store per-user data.

    Provides for_user() as the default scoped query entry point.
    Models with a 'user_id' column or a 'uid' column are supported
    automatically — the mixin detects which column name is used.

    Usage:
        # Instead of:
        Process.query.filter_by(user_id=current_user.id, pid=pid)
        # Use:
        Process.for_user(pid=pid)
    """

    @classmethod
    def _user_column(cls):
        """Return the user-scoping column for this model."""
        if hasattr(cls, 'user_id'):
            return cls.user_id
        if hasattr(cls, 'uid'):
            return cls.uid
        raise AttributeError(
            f"{cls.__name__} has no user_id or uid column"
        )

    @classmethod
    def _user_column_name(cls):
        """Return the column name string ('user_id' or 'uid')."""
        if hasattr(cls, 'user_id'):
            return 'user_id'
        if hasattr(cls, 'uid'):
            return 'uid'
        raise AttributeError(
            f"{cls.__name__} has no user_id or uid column"
        )

    @classmethod
    def for_user(cls, user_id=None, **kwargs):
        """Query scoped to a specific user (defaults to current_user).

        Args:
            user_id: Explicit user ID. If None, uses current_user.id.
            **kwargs: Additional filter_by arguments.

        Returns:
            A SQLAlchemy query filtered by the user's ID.
        """
        from flask_security import current_user as cu
        uid = user_id if user_id is not None else cu.id
        kwargs[cls._user_column_name()] = uid
        return cls.query.filter_by(**kwargs)


# Define models
roles_users = db.Table(
    'roles_users',
    db.Column('user_id', db.Integer(), db.ForeignKey(USER_ID)),
    db.Column('role_id', db.Integer(), db.ForeignKey('role.id'))
)


class PgAdminDbArrayString(types.TypeDecorator):
    cache_ok = True
    impl = types.String

    def process_bind_param(self, value, dialect):
        try:
            if len(value) == 0:
                return None

            return ",".join(value)
        except Exception as _:
            return None

    def process_result_value(self, value, dialect):
        try:
            if value == '':
                return []

            return value.split(',')
        except Exception as _:
            return []


class PgAdminDbBinaryString(types.TypeDecorator):
    """
    To make binary string storing compatible with both
    SQLite and PostgreSQL, convert the bin data to hex
    to store and convert hex back to binary to get
    """
    cache_ok = True
    impl = types.String

    def process_bind_param(self, value, dialect):
        return value.hex() if hasattr(value, 'hex') \
            else value

    def process_result_value(self, value, dialect):
        try:
            return bytes.fromhex(value)
        except Exception as _:
            return value


class Version(db.Model):
    """Version numbers for reference/upgrade purposes"""
    __tablename__ = 'version'
    name = db.Column(db.String(32), primary_key=True)
    value = db.Column(db.Integer(), nullable=False)


class Role(db.Model, RoleMixin):
    """Define a security role"""
    __tablename__ = 'role'
    id = db.Column(db.Integer(), primary_key=True)
    name = db.Column(db.String(128), unique=True, nullable=False)
    description = db.Column(db.String(256), nullable=False)
    # permissions needs to be an array, use custom type to support
    # both SQLite and PostgreSQL
    permissions = db.Column(PgAdminDbArrayString())

    def get_permissions(self):
        from pgadmin.tools.user_management.PgAdminPermissions \
            import AllPermissionTypes
        if self.name == 'Administrator':
            return set(AllPermissionTypes.list())

        return set(AllPermissionTypes.canonical(super().get_permissions()))


# We override the default UserMixin to change behaviour of has_permission
# Administrator has all permissions
class CustomUserMixin(UserMixin):
    def has_permission(self, permission: str) -> bool:
        if 'Administrator' in self.roles:
            return True

        return super().has_permission(permission)


class User(db.Model, CustomUserMixin):
    """Define a user object"""
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(256), nullable=True)
    username = db.Column(db.String(64), unique=True, nullable=False, server_default='')
    password = db.Column(PgAdminDbBinaryString())
    active = db.Column(db.Boolean(), nullable=False)
    confirmed_at = db.Column(db.DateTime())
    masterpass_check = db.Column(PgAdminDbBinaryString())
    roles = db.relationship('Role', secondary=roles_users,
                            backref=db.backref('users', lazy='dynamic'))
    auth_source = db.Column(db.String(16), unique=True, nullable=False, server_default='internal')
    # fs_uniquifier is required by flask-security-too >= 4.
    fs_uniquifier = db.Column(db.String(255), unique=True, nullable=False,
                              default=(lambda _: uuid.uuid4().hex))
    login_attempts = db.Column(db.Integer, default=0)
    locked = db.Column(db.Boolean(), default=False)

    @property
    def is_active(self):
        # Treat a locked account as inactive so Flask-Login's login_user()
        # refuses to mint a session, regardless of which view authenticated
        # the password. Without this, a lockout set by /authenticate/login
        # is bypassed by a direct POST to Flask-Security's /login.
        return self.active and not self.locked

    def is_locked(self, form_error=None):
        # Flask-Security's LoginForm.validate() calls this after password
        # verification and fails validation when it returns True, so True
        # means "locked, refuse the login". Flask-Security-Too up to and
        # including 5.8.1 had that test inverted (fixed upstream in 5.8.2 by
        # pallets-eco/flask-security#1267), which is why requirements.txt
        # floors the dependency at 5.8.2: on an older release the value
        # below would be read backwards and every unlocked user would be
        # refused a session.
        if self.locked:
            if form_error is not None:
                form_error.append(gettext(
                    'Your account is locked. Please contact the '
                    'Administrator.'))
            return True
        return False


class Setting(db.Model, UserScopedMixin):
    """Define a setting object"""
    __tablename__ = 'setting'
    user_id = db.Column(db.Integer, db.ForeignKey(USER_ID), primary_key=True)
    setting = db.Column(db.String(256), primary_key=True)
    value = db.Column(db.Text())


class ServerGroup(db.Model, UserScopedMixin):
    """Define a server group for the treeview"""
    __tablename__ = 'servergroup'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey(USER_ID), nullable=False)

    name = db.Column(db.String(128), nullable=False)
    __table_args__ = (db.UniqueConstraint('user_id', 'name'),)

    servers = db.relationship(
        'Server',
        back_populates='servergroup',
        lazy='select',
        cascade=CASCADE_STR
    )

    sharedservers = db.relationship(
        'SharedServer',
        back_populates='servergroup',
        lazy='select',
        cascade=CASCADE_STR
    )

    @property
    def serialize(self):
        """Return object data in easily serializable format"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'name': self.name,
        }


class Server(db.Model, UserScopedMixin):
    """Define a registered Postgres server"""
    __tablename__ = 'server'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey(USER_ID),
        nullable=False
    )
    servergroup_id = db.Column(
        db.Integer,
        db.ForeignKey('servergroup.id'),
        nullable=False
    )
    servergroup = db.relationship(
        'ServerGroup',
        back_populates='servers',
        lazy='joined'
    )
    name = db.Column(db.String(128), nullable=False)
    host = db.Column(db.String(128), nullable=True)
    port = db.Column(
        db.Integer(),
        db.CheckConstraint('port >= 1 AND port <= 65534'),
        nullable=False)
    maintenance_db = db.Column(db.String(1024), nullable=True)
    username = db.Column(db.String(64), nullable=False)
    password = db.Column(PgAdminDbBinaryString())
    save_password = db.Column(
        db.Integer(),
        db.CheckConstraint('save_password >= 0 AND save_password <= 1'),
        nullable=False,
        server_default='0'
    )
    role = db.Column(db.String(64), nullable=True)
    comment = db.Column(db.String(1024), nullable=True)
    discovery_id = db.Column(db.String(128), nullable=True)
    db_res = db.Column(db.Text(), nullable=True)
    db_res_type = db.Column(db.String(32), default='databases')
    passexec_cmd = db.Column(db.Text(), nullable=True)
    passexec_expiration = db.Column(db.Integer(), nullable=True)
    bgcolor = db.Column(db.String(10), nullable=True)
    fgcolor = db.Column(db.String(10), nullable=True)
    service = db.Column(db.Text(), nullable=True)
    use_ssh_tunnel = db.Column(
        db.Integer(),
        db.CheckConstraint('use_ssh_tunnel >= 0 AND use_ssh_tunnel <= 1'),
        nullable=False,
        server_default='0'
    )
    tunnel_host = db.Column(db.String(128), nullable=True)
    tunnel_port = db.Column(
        db.Integer(),
        db.CheckConstraint('port <= 65534'),
        nullable=True, default=22)
    tunnel_username = db.Column(db.String(64), nullable=True)
    tunnel_authentication = db.Column(
        db.Integer(),
        db.CheckConstraint('tunnel_authentication >= 0 AND '
                           'tunnel_authentication <= 1'),
        nullable=False,
        server_default='0'
    )
    tunnel_identity_file = db.Column(db.String(64), nullable=True)
    tunnel_prompt_password = db.Column(
        db.Integer(), db.CheckConstraint(
            'tunnel_prompt_password >= 0 AND tunnel_prompt_password <= 1'),
        nullable=False,
        server_default='0'
    )
    tunnel_password = db.Column(PgAdminDbBinaryString())
    tunnel_keep_alive = db.Column(db.Integer(), nullable=True, default=0)
    shared = db.Column(
        db.Boolean(), nullable=False, server_default=db.false()
    )
    shared_username = db.Column(db.String(64), nullable=True)
    kerberos_conn = db.Column(db.Boolean(), nullable=False, default=0)
    cloud_status = db.Column(db.Integer(), nullable=False, default=0)
    connection_params = db.Column(MutableDict.as_mutable(types.JSON))
    prepare_threshold = db.Column(db.Integer(), nullable=True)
    tags = db.Column(types.JSON)
    is_adhoc = db.Column(
        db.Integer(),
        db.CheckConstraint('is_adhoc >= 0 AND is_adhoc <= 1'),
        nullable=False, default=0
    )
    post_connection_sql = db.Column(db.String(), nullable=True)
    endpoint_profile = db.relationship(
        'EndpointProfile',
        back_populates='legacy_server',
        uselist=False,
        cascade=CASCADE_STR
    )

    def clone(self):
        d = dict(self.__dict__)
        d.pop("id")  # get rid of id
        d.pop("_sa_instance_state")  # get rid of SQLAlchemy special attr
        copy = self.__class__(**d)
        return copy


class ModulePreference(db.Model):
    """Define a preferences table for any modules."""
    __tablename__ = 'module_preference'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(256), nullable=False)


class PreferenceCategory(db.Model):
    """Define a preferences category for each modules."""
    __tablename__ = 'preference_category'
    id = db.Column(db.Integer, primary_key=True)
    mid = db.Column(
        db.Integer,
        db.ForeignKey('module_preference.id'),
        nullable=False
    )
    name = db.Column(db.String(256), nullable=False)


class Preferences(db.Model):
    """Define a particular preference."""
    __tablename__ = 'preferences'
    id = db.Column(db.Integer, primary_key=True)
    cid = db.Column(
        db.Integer,
        db.ForeignKey('preference_category.id'),
        nullable=False
    )
    name = db.Column(db.String(1024), nullable=False)


class UserPreference(db.Model, UserScopedMixin):
    """Define the preference for a particular user."""
    __tablename__ = 'user_preferences'
    pid = db.Column(
        db.Integer, db.ForeignKey('preferences.id'), primary_key=True
    )
    uid = db.Column(
        db.Integer, db.ForeignKey(USER_ID), primary_key=True
    )
    # Unbounded since schema 60: validated JSON preference documents outgrow
    # 1024 characters (migration cde_user_preference_text_v1).
    value = db.Column(db.Text, nullable=False)


class DebuggerFunctionArguments(db.Model, UserScopedMixin):
    """Define the debugger input function arguments."""
    __tablename__ = 'debugger_function_arguments'
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID),
        nullable=False, primary_key=True
    )
    server_id = db.Column(db.Integer(), nullable=False, primary_key=True)
    database_id = db.Column(db.Integer(), nullable=False, primary_key=True)
    schema_id = db.Column(db.Integer(), nullable=False, primary_key=True)
    function_id = db.Column(db.Integer(), nullable=False, primary_key=True)
    arg_id = db.Column(db.Integer(), nullable=False, primary_key=True)
    is_null = db.Column(
        db.Integer(),
        db.CheckConstraint('is_null >= 0 AND is_null <= 1'),
        nullable=False
    )
    is_expression = db.Column(
        db.Integer(),
        db.CheckConstraint(
            'is_expression >= 0 AND is_expression <= 1'
        ),
        nullable=False
    )
    use_default = db.Column(
        db.Integer(),
        db.CheckConstraint(
            'use_default >= 0 AND use_default <= 1'
        ),
        nullable=False
    )

    value = db.Column(db.String(), nullable=True)


class Process(db.Model, UserScopedMixin):
    """Define the Process table."""
    __tablename__ = 'process'
    pid = db.Column(db.String(255), nullable=False, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey(USER_ID),
        nullable=False
    )
    command = db.Column(db.String(), nullable=False)
    desc = db.Column(db.String(), nullable=False)
    arguments = db.Column(db.String(), nullable=True)
    logdir = db.Column(db.String(), nullable=True)
    start_time = db.Column(db.String(), nullable=True)
    end_time = db.Column(db.String(), nullable=True)
    exit_code = db.Column(db.Integer(), nullable=True)
    acknowledge = db.Column(db.String(), nullable=True)
    utility_pid = db.Column(db.Integer, nullable=False, server_default='0')
    process_state = db.Column(db.Integer, nullable=False, server_default='0')
    server_id = db.Column(
        db.Integer,
        db.ForeignKey('server.id'),
        nullable=True
    )


class Keys(db.Model):
    """Define the keys table."""
    __tablename__ = 'keys'
    # Bounded: an unbounded string is a BLOB on Firebird and cannot be a key.
    name = db.Column(db.String(255), nullable=False, primary_key=True)
    value = db.Column(db.String(), nullable=False)


class QueryHistoryModel(db.Model, UserScopedMixin):
    """Define the history SQL table."""
    __tablename__ = 'query_history'
    srno = db.Column(db.Integer(), nullable=False, primary_key=True)
    uid = db.Column(
        db.Integer, db.ForeignKey(USER_ID), nullable=False, primary_key=True
    )
    sid = db.Column(
        db.Integer(), db.ForeignKey(SERVER_ID), nullable=False,
        primary_key=True)
    dbname = db.Column(db.String(255), nullable=False, primary_key=True)
    query_info = db.Column(PgAdminDbBinaryString(), nullable=False)
    last_updated_flag = db.Column(db.String(), nullable=False)


class ApplicationState(db.Model, UserScopedMixin):
    """Define the application state SQL table."""
    __tablename__ = 'application_state'
    uid = db.Column(db.Integer(), db.ForeignKey(USER_ID), nullable=False,
                    primary_key=True)
    id = db.Column(db.Integer(), nullable=False, primary_key=True)
    connection_info = db.Column(MutableDict.as_mutable(types.JSON))
    tool_data = db.Column(PgAdminDbBinaryString())


class CDEWorkspace(db.Model, UserScopedMixin):
    """Persist one owner-scoped CDEadmin application workspace."""
    __tablename__ = 'cde_workspace'
    __table_args__ = (
        db.UniqueConstraint(
            'user_id', 'name', name='uq_cde_workspace_owner_name'
        ),
        db.UniqueConstraint(
            'user_id', 'workspace_key', name='uq_cde_workspace_owner_key'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    workspace_key = db.Column(db.String(256), nullable=False)
    name = db.Column(db.String(128), nullable=False)
    revision = db.Column(db.Integer, nullable=False, default=0)
    layout_reference = db.Column(db.String(256), nullable=True)
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    updated_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now(),
        onupdate=db.func.now()
    )
    windows = db.relationship(
        'CDEWorkspaceWindow', back_populates='workspace',
        cascade=CASCADE_STR
    )
    tools = db.relationship(
        'CDEToolInstance', back_populates='workspace', cascade=CASCADE_STR
    )
    move_tokens = db.relationship(
        'CDEWorkspaceMoveToken', back_populates='workspace',
        cascade=CASCADE_STR
    )


class CDEWorkspaceWindow(db.Model, UserScopedMixin):
    """Persist a browser or desktop window participating in a workspace."""
    __tablename__ = 'cde_workspace_window'
    __table_args__ = (
        db.CheckConstraint(
            "role IN ('main', 'detached-tool', 'secondary-workspace')",
            name='ck_cde_workspace_window_role'
        ),
        db.UniqueConstraint(
            'workspace_id', 'window_key',
            name='uq_cde_workspace_window_scope'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    workspace_id = db.Column(
        db.String(36), db.ForeignKey(WORKSPACE_ID, ondelete='CASCADE'),
        nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    window_key = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(32), nullable=False, default='main')
    device_profile_id = db.Column(db.String(128), nullable=True)
    display_fingerprint = db.Column(db.String(256), nullable=True)
    placement = db.Column(db.Text(), nullable=False, default='{}')
    revision = db.Column(db.Integer, nullable=False, default=0)
    clean_close = db.Column(db.Boolean(), nullable=False, default=False)
    last_seen_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    updated_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now(),
        onupdate=db.func.now()
    )
    workspace = db.relationship('CDEWorkspace', back_populates='windows')


class CDEToolInstance(db.Model, UserScopedMixin):
    """Persist a secret-free tool descriptor and authoritative placement."""
    __tablename__ = 'cde_tool_instance'
    __table_args__ = (
        db.CheckConstraint(
            "placement_mode IN ('docked', 'floating', 'detached')",
            name='ck_cde_tool_placement_mode'
        ),
        db.UniqueConstraint(
            'workspace_id', 'restore_reference',
            name='uq_cde_tool_restore_reference'
        ),
        db.UniqueConstraint(
            'workspace_id', 'tool_key', name='uq_cde_tool_scope'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    workspace_id = db.Column(
        db.String(36), db.ForeignKey(WORKSPACE_ID, ondelete='CASCADE'),
        nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    tool_key = db.Column(db.String(256), nullable=False)
    tool_kind = db.Column(db.String(64), nullable=False)
    descriptor_schema = db.Column(db.String(64), nullable=False)
    descriptor = db.Column(db.Text(), nullable=False)
    restore_reference = db.Column(db.String(256), nullable=False)
    window_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_workspace_window.id', ondelete='CASCADE'),
        nullable=False
    )
    dock_area = db.Column(db.String(256), nullable=False)
    tab_order = db.Column(db.Integer, nullable=False, default=0)
    placement_mode = db.Column(db.String(16), nullable=False)
    placement_revision = db.Column(db.Integer, nullable=False, default=0)
    checkpoint_revision = db.Column(db.Integer, nullable=False, default=0)
    dirty = db.Column(db.Boolean(), nullable=False, default=False)
    transaction_state = db.Column(
        db.String(32), nullable=False, default='unknown'
    )
    connection_state = db.Column(
        db.String(32), nullable=False, default='unknown'
    )
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    updated_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now(),
        onupdate=db.func.now()
    )
    workspace = db.relationship('CDEWorkspace', back_populates='tools')
    checkpoints = db.relationship(
        'CDEToolCheckpoint', back_populates='tool', cascade=CASCADE_STR
    )
    move_tokens = db.relationship(
        'CDEWorkspaceMoveToken', back_populates='tool', cascade=CASCADE_STR
    )


class CDEToolCheckpoint(db.Model, UserScopedMixin):
    """Persist references needed to reconstruct a tool, never its payload."""
    __tablename__ = 'cde_tool_checkpoint'
    __table_args__ = (
        db.UniqueConstraint(
            'tool_instance_id', 'revision',
            name='uq_cde_tool_checkpoint_revision'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    tool_instance_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_tool_instance.id', ondelete='CASCADE'),
        nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    revision = db.Column(db.Integer, nullable=False)
    checkpoint_reference = db.Column(db.String(256), nullable=False)
    view_state = db.Column(db.Text(), nullable=False, default='{}')
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    tool = db.relationship('CDEToolInstance', back_populates='checkpoints')


class CDEWorkspaceMoveToken(db.Model, UserScopedMixin):
    """Persist an expiring, one-use, optimistic tool-move authorization."""
    __tablename__ = 'cde_workspace_move_token'
    __table_args__ = (
        db.CheckConstraint(
            "status IN ('prepared', 'acknowledged', 'committed', "
            "'aborted', 'expired')",
            name='ck_cde_workspace_move_token_status'
        ),
        db.UniqueConstraint(
            'user_id', 'idempotency_key',
            name='uq_cde_workspace_move_idempotency'
        ),
        db.UniqueConstraint(
            'token_digest', name='uq_cde_workspace_move_digest'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    token_digest = db.Column(db.String(64), nullable=False)
    workspace_id = db.Column(
        db.String(36), db.ForeignKey(WORKSPACE_ID, ondelete='CASCADE'),
        nullable=False
    )
    tool_instance_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_tool_instance.id', ondelete='CASCADE'),
        nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    source_window_id = db.Column(db.String(36), nullable=False)
    destination_window_id = db.Column(db.String(36), nullable=True)
    source_revision = db.Column(db.Integer, nullable=False)
    checkpoint_revision = db.Column(db.Integer, nullable=False)
    destination_placement = db.Column(db.Text(), nullable=False)
    idempotency_key = db.Column(db.String(128), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='prepared')
    expires_at = db.Column(db.DateTime(), nullable=False)
    acknowledged_at = db.Column(db.DateTime(), nullable=True)
    committed_at = db.Column(db.DateTime(), nullable=True)
    aborted_at = db.Column(db.DateTime(), nullable=True)
    failure_reason = db.Column(db.String(256), nullable=True)
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    workspace = db.relationship(
        'CDEWorkspace', back_populates='move_tokens'
    )
    tool = db.relationship('CDEToolInstance', back_populates='move_tokens')


class CDEProject(db.Model, UserScopedMixin):
    """Owner-scoped container for authored CDEadmin assets."""
    __tablename__ = 'cde_project'
    __table_args__ = (
        db.UniqueConstraint(
            'project_key', name='uq_cde_project_key'
        ),
        db.UniqueConstraint(
            'user_id', 'name', name='uq_cde_project_owner_name'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    parent_project_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_project.id', ondelete='SET NULL'),
        nullable=True,
    )
    project_key = db.Column(db.String(256), nullable=False)
    name = db.Column(db.String(128), nullable=False)
    description = db.Column(db.Text(), nullable=False, default='')
    classification_reference = db.Column(db.String(256), nullable=True)
    permission_reference = db.Column(db.String(256), nullable=True)
    source_control_eligible = db.Column(
        db.Boolean(), nullable=False, default=True
    )
    revision = db.Column(db.Integer(), nullable=False, default=0)
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    updated_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now(),
        onupdate=db.func.now()
    )
    assets = db.relationship(
        'CDEProjectAsset', back_populates='project', cascade=CASCADE_STR
    )
    members = db.relationship(
        'CDEProjectMember', back_populates='project', cascade=CASCADE_STR
    )


class CDEProjectMember(db.Model):
    """User or role access grant for one authored project."""
    __tablename__ = 'cde_project_member'
    __table_args__ = (
        db.CheckConstraint(
            "principal_type IN ('user', 'role')",
            name='ck_cde_project_member_principal_type'
        ),
        db.CheckConstraint(
            "access_level IN ('viewer', 'editor', 'manager')",
            name='ck_cde_project_member_access_level'
        ),
        db.UniqueConstraint(
            'project_id', 'principal_type', 'principal_id',
            name='uq_cde_project_member_principal'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    project_id = db.Column(
        db.String(36), db.ForeignKey(PROJECT_ID, ondelete='CASCADE'),
        nullable=False
    )
    principal_type = db.Column(db.String(16), nullable=False)
    principal_id = db.Column(db.Integer(), nullable=False)
    access_level = db.Column(db.String(16), nullable=False)
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    project = db.relationship('CDEProject', back_populates='members')


class CDEProjectAsset(db.Model, UserScopedMixin):
    """Current authoritative content and metadata for a project asset."""
    __tablename__ = 'cde_project_asset'
    __table_args__ = (
        db.CheckConstraint(
            "validation_state IN ('unknown', 'valid', 'warning', 'invalid')",
            name='ck_cde_project_asset_validation_state'
        ),
        db.UniqueConstraint(
            'project_id', 'asset_key', name='uq_cde_project_asset_key'
        ),
        db.UniqueConstraint(
            'project_id', 'path', name='uq_cde_project_asset_path'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    project_id = db.Column(
        db.String(36), db.ForeignKey(PROJECT_ID, ondelete='CASCADE'),
        nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    asset_key = db.Column(db.String(256), nullable=False)
    asset_type = db.Column(db.String(64), nullable=False)
    name = db.Column(db.String(256), nullable=False)
    path = db.Column(db.String(512), nullable=False)
    schema_name = db.Column(db.String(128), nullable=False)
    schema_version = db.Column(db.Integer(), nullable=False, default=1)
    version = db.Column(db.Integer(), nullable=False, default=0)
    # Include the previously loaded version in UPDATE/DELETE predicates. The
    # asset service assigns revision numbers; the ORM fences concurrent saves.
    __mapper_args__ = {'version_id_col': version, 'version_id_generator': False}
    content = db.Column(db.Text(), nullable=False)
    asset_metadata = db.Column(db.Text(), nullable=False, default='{}')
    dependency_references = db.Column(db.Text(), nullable=False, default='[]')
    resource_bindings = db.Column(db.Text(), nullable=False, default='[]')
    permission_reference = db.Column(db.String(256), nullable=True)
    classification_reference = db.Column(db.String(256), nullable=True)
    source_control_eligible = db.Column(
        db.Boolean(), nullable=False, default=True
    )
    editor_capable = db.Column(db.Boolean(), nullable=False, default=True)
    viewer_capable = db.Column(db.Boolean(), nullable=False, default=True)
    validation_state = db.Column(
        db.String(16), nullable=False, default='unknown'
    )
    validation_details = db.Column(db.Text(), nullable=False, default='[]')
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    updated_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now(),
        onupdate=db.func.now()
    )
    project = db.relationship('CDEProject', back_populates='assets')
    revisions = db.relationship(
        'CDEProjectAssetRevision', back_populates='asset',
        cascade=CASCADE_STR
    )


class CDEProjectAssetRevision(db.Model, UserScopedMixin):
    """Immutable saved revision of an authored project asset."""
    __tablename__ = 'cde_project_asset_revision'
    __table_args__ = (
        db.UniqueConstraint(
            'asset_id', 'version', name='uq_cde_project_asset_revision'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    asset_id = db.Column(
        db.String(36), db.ForeignKey('cde_project_asset.id',
                                     ondelete='CASCADE'), nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    version = db.Column(db.Integer(), nullable=False)
    schema_name = db.Column(db.String(128), nullable=False)
    schema_version = db.Column(db.Integer(), nullable=False)
    content = db.Column(db.Text(), nullable=False)
    asset_metadata = db.Column(db.Text(), nullable=False)
    dependency_references = db.Column(db.Text(), nullable=False)
    resource_bindings = db.Column(db.Text(), nullable=False)
    validation_state = db.Column(db.String(16), nullable=False)
    validation_details = db.Column(db.Text(), nullable=False)
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    asset = db.relationship('CDEProjectAsset', back_populates='revisions')


class Database(db.Model):
    """
    Define a Database.
    """
    __tablename__ = 'database'
    id = db.Column(db.BigInteger, primary_key=True)
    schema_res = db.Column(db.String(256), nullable=True)
    server = db.Column(
        db.Integer,
        db.ForeignKey(SERVER_ID),
        nullable=False,
        primary_key=True
    )


class SharedServer(db.Model, UserScopedMixin):
    """Define a shared Postgres server"""

    __tablename__ = 'sharedserver'
    __table_args__ = (
        db.UniqueConstraint('osid', 'user_id',
                            name='uq_sharedserver_osid_user'),
    )
    id = db.Column(db.Integer, primary_key=True)
    osid = db.Column(
        db.Integer,
        db.ForeignKey(SERVER_ID),
        nullable=False
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey(USER_ID)
    )
    server_owner = db.Column(
        db.String(128),
        db.ForeignKey('user.username')
    )
    servergroup_id = db.Column(
        db.Integer,
        db.ForeignKey('servergroup.id'),
        nullable=False
    )
    servergroup = db.relationship(
        'ServerGroup',
        back_populates='sharedservers',
        lazy='joined'
    )
    name = db.Column(db.String(128), nullable=False)
    host = db.Column(db.String(128), nullable=True)
    port = db.Column(
        db.Integer(),
        nullable=True)
    maintenance_db = db.Column(db.String(64), nullable=True)
    username = db.Column(db.String(64), nullable=False)
    password = db.Column(PgAdminDbBinaryString())
    save_password = db.Column(
        db.Integer(),
        db.CheckConstraint('save_password >= 0 AND save_password <= 1'),
        nullable=False,
        server_default='0'
    )
    role = db.Column(db.String(64), nullable=True)
    comment = db.Column(db.String(1024), nullable=True)
    discovery_id = db.Column(db.String(128), nullable=True)
    bgcolor = db.Column(db.String(10), nullable=True)
    fgcolor = db.Column(db.String(10), nullable=True)
    service = db.Column(db.Text(), nullable=True)
    use_ssh_tunnel = db.Column(
        db.Integer(),
        db.CheckConstraint('use_ssh_tunnel >= 0 AND use_ssh_tunnel <= 1'),
        nullable=False,
        server_default='0'
    )
    tunnel_host = db.Column(db.String(128), nullable=True)
    tunnel_port = db.Column(
        db.Integer(),
        db.CheckConstraint('port <= 65534'),
        nullable=True)
    tunnel_username = db.Column(db.String(64), nullable=True)
    tunnel_authentication = db.Column(
        db.Integer(),
        db.CheckConstraint('tunnel_authentication >= 0 AND '
                           'tunnel_authentication <= 1'),
        nullable=False,
        server_default='0'
    )
    tunnel_identity_file = db.Column(db.String(64), nullable=True)
    tunnel_prompt_password = db.Column(
        db.Integer(), db.CheckConstraint(
            'tunnel_prompt_password >= 0 AND tunnel_prompt_password <= 1'),
        nullable=False,
        server_default='0'
    )
    tunnel_password = db.Column(PgAdminDbBinaryString())
    tunnel_keep_alive = db.Column(db.Integer(), nullable=True)
    shared = db.Column(
        db.Boolean(), nullable=False, server_default=db.false()
    )
    connection_params = db.Column(MutableDict.as_mutable(types.JSON))
    prepare_threshold = db.Column(db.Integer(), nullable=True)
    passexec_cmd = db.Column(db.Text(), nullable=True)
    passexec_expiration = db.Column(db.Integer(), nullable=True)
    kerberos_conn = db.Column(
        db.Boolean(), nullable=False, default=False
    )
    tags = db.Column(types.JSON)
    post_connection_sql = db.Column(db.String(), nullable=True)
    endpoint_profile = db.relationship(
        'EndpointProfile',
        back_populates='legacy_shared_server',
        uselist=False,
        cascade=CASCADE_STR
    )


class EndpointProfile(db.Model):
    """Additive multi-engine identity for a registered endpoint."""
    __tablename__ = 'cde_endpoint'
    __table_args__ = (
        db.CheckConstraint(
            "endpoint_mode IN ('legacy_native', 'scratchbird_native')",
            name='ck_cde_endpoint_mode'
        ),
        db.CheckConstraint(
            '(legacy_server_id IS NOT NULL AND '
            'legacy_shared_server_id IS NULL) OR '
            '(legacy_server_id IS NULL)',
            name='ck_cde_endpoint_legacy_source'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey(USER_ID), nullable=True)
    legacy_server_id = db.Column(
        db.Integer,
        db.ForeignKey(SERVER_ID, ondelete='CASCADE'),
        nullable=True,
        unique=True
    )
    legacy_shared_server_id = db.Column(
        db.Integer,
        db.ForeignKey('sharedserver.id', ondelete='CASCADE'),
        nullable=True,
        unique=True
    )
    experience_family = db.Column(db.String(128), nullable=False)
    endpoint_mode = db.Column(db.String(40), nullable=False)
    provider_id = db.Column(db.String(128), nullable=False)
    provider_version = db.Column(db.String(64), nullable=True)
    profile_id = db.Column(db.String(128), nullable=False)
    profile_version = db.Column(db.String(64), nullable=True)
    profile_generation = db.Column(db.String(64), nullable=True)
    target_adapter_id = db.Column(db.String(128), nullable=False)
    target_adapter_version = db.Column(db.String(64), nullable=True)
    pool_namespace = db.Column(
        db.String(36), nullable=False, unique=True
    )
    session_namespace = db.Column(
        db.String(36), nullable=False, unique=True
    )
    cache_namespace = db.Column(
        db.String(36), nullable=False, unique=True
    )
    diagnostic_namespace = db.Column(
        db.String(36), nullable=False, unique=True
    )
    created_from = db.Column(db.String(32), nullable=False)

    legacy_server = db.relationship(
        'Server', back_populates='endpoint_profile'
    )
    legacy_shared_server = db.relationship(
        'SharedServer', back_populates='endpoint_profile'
    )
    runtime_identity = db.relationship(
        'EndpointRuntimeIdentity',
        back_populates='endpoint',
        uselist=False,
        cascade=CASCADE_STR
    )
    routes = db.relationship(
        'EndpointRoute', back_populates='endpoint', cascade=CASCADE_STR
    )
    database_targets = db.relationship(
        'EndpointDatabaseTarget', back_populates='endpoint',
        cascade=CASCADE_STR
    )
    secret_references = db.relationship(
        'EndpointSecretReference',
        back_populates='endpoint',
        cascade=CASCADE_STR
    )
    tls_profile = db.relationship(
        'EndpointTLSProfile',
        back_populates='endpoint',
        uselist=False,
        cascade=CASCADE_STR
    )
    evidence_snapshots = db.relationship(
        'EndpointEvidenceSnapshot',
        back_populates='endpoint',
        cascade=CASCADE_STR
    )
    extension_profile = db.relationship(
        'EndpointExtensionProfile',
        back_populates='endpoint',
        uselist=False,
        cascade=CASCADE_STR
    )
    semantic_models = db.relationship(
        'SemanticModelDefinition',
        back_populates='endpoint',
        cascade=CASCADE_STR
    )
    report_delivery_occurrences = db.relationship(
        'CDEReportDeliveryOccurrence',
        back_populates='endpoint',
        cascade=CASCADE_STR
    )
    report_delegations = db.relationship(
        'CDEReportDelegation', back_populates='endpoint', cascade=CASCADE_STR
    )


class SemanticModelDefinition(db.Model):
    """Current endpoint-scoped semantic model definition."""
    __tablename__ = 'cde_semantic_model'
    __table_args__ = (
        db.UniqueConstraint(
            'user_id', 'endpoint_id', 'name',
            name='uq_cde_semantic_model_name'
        ),
        db.CheckConstraint(
            "status IN ('draft', 'published', 'archived')",
            name='ck_cde_semantic_model_status'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    name = db.Column(db.String(256), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='draft')
    revision = db.Column(db.Integer, nullable=False, default=1)
    __mapper_args__ = {
        'version_id_col': revision,
        'version_id_generator': False,
    }
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    endpoint = db.relationship(
        'EndpointProfile', back_populates='semantic_models'
    )
    revisions = db.relationship(
        'SemanticModelRevision', back_populates='model',
        cascade=CASCADE_STR
    )


class SemanticModelRevision(db.Model):
    """Immutable semantic-model revision snapshot."""
    __tablename__ = 'cde_semantic_model_revision'
    __table_args__ = (
        db.UniqueConstraint(
            'model_id', 'revision', name='uq_cde_semantic_model_revision'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    model_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_semantic_model.id', ondelete='CASCADE'),
        nullable=False
    )
    revision = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(16), nullable=False)
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    model = db.relationship(
        'SemanticModelDefinition', back_populates='revisions'
    )


class BICollection(db.Model):
    """Owner-scoped hierarchical folder for saved questions."""
    __tablename__ = 'cde_bi_collection'
    __table_args__ = (
        db.Index('ix_cde_bi_collection_parent', 'user_id', 'parent_id'),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    parent_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_bi_collection.id', ondelete='CASCADE'),
        nullable=True
    )
    name = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text(), nullable=False, default='')
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)


class BISavedQuestion(db.Model):
    """Current endpoint-scoped saved question (builder state or SQL)."""
    __tablename__ = 'cde_bi_saved_question'
    __table_args__ = (
        db.CheckConstraint(
            "status IN ('active', 'archived')",
            name='ck_cde_bi_saved_question_status'
        ),
        db.Index(
            'ix_cde_bi_saved_question_scope',
            'user_id', 'endpoint_id', 'collection_id'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    collection_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_bi_collection.id', ondelete='SET NULL'),
        nullable=True
    )
    name = db.Column(db.String(256), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='active')
    semantic_model_id = db.Column(db.String(36), nullable=True)
    semantic_model_revision = db.Column(db.Integer, nullable=True)
    revision = db.Column(db.Integer, nullable=False, default=1)
    __mapper_args__ = {
        'version_id_col': revision,
        'version_id_generator': False,
    }
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    revisions = db.relationship(
        'BISavedQuestionRevision', back_populates='question',
        cascade=CASCADE_STR
    )


class BISavedQuestionRevision(db.Model):
    """Immutable saved-question revision snapshot."""
    __tablename__ = 'cde_bi_saved_question_revision'
    __table_args__ = (
        db.UniqueConstraint(
            'question_id', 'revision', name='uq_cde_bi_question_revision'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    question_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_bi_saved_question.id', ondelete='CASCADE'),
        nullable=False
    )
    revision = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(16), nullable=False)
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    # Who saved this revision (owner or a granted editor); additive column.
    actor_user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='SET NULL'),
        nullable=True
    )
    question = db.relationship(
        'BISavedQuestion', back_populates='revisions'
    )


@event.listens_for(BISavedQuestionRevision, 'before_update')
def _bi_revision_is_immutable(_mapper, _connection, _target):
    raise ValueError('saved question revisions are immutable')


class BIDashboard(db.Model):
    """Current endpoint-scoped, owner-only dashboard document."""
    __tablename__ = 'cde_bi_dashboard'
    __table_args__ = (
        db.CheckConstraint(
            "status IN ('active', 'archived')",
            name='ck_cde_bi_dashboard_status'
        ),
        db.Index(
            'ix_cde_bi_dashboard_scope',
            'user_id', 'endpoint_id', 'collection_id'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    collection_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_bi_collection.id', ondelete='SET NULL'),
        nullable=True
    )
    name = db.Column(db.String(256), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='active')
    revision = db.Column(db.Integer, nullable=False, default=1)
    __mapper_args__ = {
        'version_id_col': revision,
        'version_id_generator': False,
    }
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    revisions = db.relationship(
        'BIDashboardRevision', back_populates='dashboard',
        cascade=CASCADE_STR
    )


class BIDashboardRevision(db.Model):
    """Immutable dashboard revision snapshot."""
    __tablename__ = 'cde_bi_dashboard_revision'
    __table_args__ = (
        db.UniqueConstraint(
            'dashboard_id', 'revision', name='uq_cde_bi_dashboard_revision'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    dashboard_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_bi_dashboard.id', ondelete='CASCADE'),
        nullable=False
    )
    revision = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(16), nullable=False)
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    actor_user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='SET NULL'),
        nullable=True
    )
    dashboard = db.relationship(
        'BIDashboard', back_populates='revisions'
    )


@event.listens_for(BIDashboardRevision, 'before_update')
def _bi_dashboard_revision_is_immutable(_mapper, _connection, _target):
    raise ValueError('dashboard revisions are immutable')


class BIGrant(db.Model):
    """Endpoint-scoped access grant on a collection, question or dashboard.

    The principal is a real pgAdmin ``User`` or ``Role`` (exactly one of the
    two columns is set).  ``resource_id`` is polymorphic and has no foreign
    key; the BI service removes a resource's grants when it deletes it.
    """
    __tablename__ = 'cde_bi_grant'
    __table_args__ = (
        db.CheckConstraint(
            "resource_type IN ('collection', 'question', 'dashboard')",
            name='ck_cde_bi_grant_resource'
        ),
        db.CheckConstraint(
            "level IN ('view', 'edit', 'manage')",
            name='ck_cde_bi_grant_level'
        ),
        db.CheckConstraint(
            '(principal_user_id IS NOT NULL AND principal_role_id IS NULL)'
            ' OR (principal_user_id IS NULL AND '
            'principal_role_id IS NOT NULL)',
            name='ck_cde_bi_grant_principal'
        ),
        db.UniqueConstraint(
            'endpoint_id', 'resource_type', 'resource_id',
            'principal_user_id', name='uq_cde_bi_grant_user'
        ),
        db.UniqueConstraint(
            'endpoint_id', 'resource_type', 'resource_id',
            'principal_role_id', name='uq_cde_bi_grant_role'
        ),
        db.Index(
            'ix_cde_bi_grant_resource',
            'endpoint_id', 'resource_type', 'resource_id'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    resource_type = db.Column(db.String(16), nullable=False)
    resource_id = db.Column(db.String(36), nullable=False)
    principal_user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'),
        nullable=True
    )
    principal_role_id = db.Column(
        db.Integer, db.ForeignKey('role.id', ondelete='CASCADE'),
        nullable=True
    )
    level = db.Column(db.String(16), nullable=False)
    created_by = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='SET NULL'),
        nullable=True
    )
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)


class BIAccessOverride(db.Model):
    """Explicit override: the resource does not inherit collection grants."""
    __tablename__ = 'cde_bi_access_override'
    __table_args__ = (
        db.CheckConstraint(
            "resource_type IN ('collection', 'question', 'dashboard')",
            name='ck_cde_bi_access_override_resource'
        ),
        db.UniqueConstraint(
            'endpoint_id', 'resource_type', 'resource_id',
            name='uq_cde_bi_access_override'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    resource_type = db.Column(db.String(16), nullable=False)
    resource_id = db.Column(db.String(36), nullable=False)
    created_by = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='SET NULL'),
        nullable=True
    )
    created_at = db.Column(db.DateTime(), nullable=False)


class BIAuditEvent(db.Model):
    """Append-only record of BI grant, override and ownership changes."""
    __tablename__ = 'cde_bi_audit'
    __table_args__ = (
        db.Index('ix_cde_bi_audit_resource', 'resource_type', 'resource_id'),
    )
    id = db.Column(db.String(36), primary_key=True)
    actor_user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='SET NULL'),
        nullable=True
    )
    action = db.Column(db.String(48), nullable=False)
    endpoint_id = db.Column(db.String(36), nullable=True)
    resource_type = db.Column(db.String(16), nullable=False)
    resource_id = db.Column(db.String(36), nullable=False)
    target_type = db.Column(db.String(16), nullable=True)
    target_id = db.Column(db.Integer, nullable=True)
    detail = db.Column(db.Text(), nullable=False, default='{}')
    created_at = db.Column(db.DateTime(), nullable=False)


class CDEReportDeliveryOccurrence(db.Model):
    """Durable, secret-free record of one report delivery attempt."""
    __tablename__ = 'cde_report_delivery_occurrence'
    __table_args__ = (
        db.UniqueConstraint(
            'user_id', 'endpoint_id', 'request_key',
            name='uq_cde_report_delivery_request'
        ),
        db.CheckConstraint(
            "state IN ('prepared', 'delivering', 'delivered', 'failed', "
            "'outcome_unknown')",
            name='ck_cde_report_delivery_state'
        ),
        db.CheckConstraint(
            "channel IN ('smtp', 's3')",
            name='ck_cde_report_delivery_channel'
        ),
        db.CheckConstraint(
            "export_format IN ('csv', 'json', 'jsonl', 'xlsx', 'svg', "
            "'pdf')",
            name='ck_cde_report_delivery_format'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    request_key = db.Column(db.String(36), nullable=False)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    result_id = db.Column(db.String(128), nullable=False)
    profile_id = db.Column(db.String(128), nullable=False)
    channel = db.Column(db.String(16), nullable=False)
    export_format = db.Column(db.String(16), nullable=False)
    intent_digest = db.Column(db.String(64), nullable=False)
    target_summary = db.Column(db.Text(), nullable=False)
    state = db.Column(db.String(32), nullable=False)
    provider_receipt = db.Column(db.Text(), nullable=True)
    error_type = db.Column(db.String(128), nullable=True)
    created_at = db.Column(db.DateTime(), nullable=False)
    started_at = db.Column(db.DateTime(), nullable=True)
    completed_at = db.Column(db.DateTime(), nullable=True)
    endpoint = db.relationship(
        'EndpointProfile', back_populates='report_delivery_occurrences'
    )


class CDEReportDelegation(db.Model):
    """Revocable user authorization for one unattended report."""
    __tablename__ = 'cde_report_delegation'
    __table_args__ = (
        db.UniqueConstraint(
            'user_id', 'endpoint_id', 'model_id', 'report_id',
            name='uq_cde_report_delegation_scope'
        ),
        db.CheckConstraint(
            "state IN ('active', 'revoked', 'expired')",
            name='ck_cde_report_delegation_state'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    model_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_semantic_model.id', ondelete='CASCADE'),
        nullable=False
    )
    report_id = db.Column(db.String(128), nullable=False)
    schedule_id = db.Column(db.String(128), nullable=False)
    route_id = db.Column(db.String(128), nullable=False)
    primary_secret_kind = db.Column(db.String(128), nullable=True)
    endpoint_generation = db.Column(db.String(64), nullable=False)
    model_revision = db.Column(db.Integer, nullable=False)
    definition_digest = db.Column(db.String(64), nullable=False)
    delivery_scope = db.Column(db.Text(), nullable=False)
    state = db.Column(db.String(16), nullable=False)
    credential_generation = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    expires_at = db.Column(db.DateTime(), nullable=False)
    revoked_at = db.Column(db.DateTime(), nullable=True)
    endpoint = db.relationship(
        'EndpointProfile', back_populates='report_delegations'
    )
    credentials = db.relationship(
        'CDEReportDelegatedCredential', back_populates='delegation',
        cascade=CASCADE_STR
    )
    occurrences = db.relationship(
        'CDEReportScheduleOccurrence', back_populates='delegation',
        cascade=CASCADE_STR
    )


class CDEReportDelegatedCredential(db.Model):
    """One authenticated-encryption envelope scoped to a delegation."""
    __tablename__ = 'cde_report_delegated_credential'
    __table_args__ = (
        db.UniqueConstraint(
            'delegation_id', 'secret_kind',
            name='uq_cde_report_delegated_secret_kind'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    delegation_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_report_delegation.id', ondelete='CASCADE'),
        nullable=False
    )
    secret_kind = db.Column(db.String(128), nullable=False)
    key_id = db.Column(db.String(64), nullable=False)
    encrypted_value = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    delegation = db.relationship(
        'CDEReportDelegation', back_populates='credentials'
    )


class CDEReportScheduleOccurrence(db.Model):
    """Durable claim and provider-outcome record for one scheduled instant."""
    __tablename__ = 'cde_report_schedule_occurrence'
    __table_args__ = (
        db.UniqueConstraint(
            'delegation_id', 'scheduled_for',
            name='uq_cde_report_schedule_instant'
        ),
        db.CheckConstraint(
            "state IN ('scheduled', 'claimed', 'executing', 'delivering', "
            "'delivered', 'failed', 'cancel_requested', 'cancelled', "
            "'outcome_unknown')",
            name='ck_cde_report_schedule_state'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    delegation_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_report_delegation.id', ondelete='CASCADE'),
        nullable=False
    )
    scheduled_for = db.Column(db.DateTime(), nullable=False)
    state = db.Column(db.String(32), nullable=False)
    claim_token_digest = db.Column(db.String(64), nullable=True)
    claimed_by = db.Column(db.String(128), nullable=True)
    lease_expires_at = db.Column(db.DateTime(), nullable=True)
    phase = db.Column(db.String(32), nullable=False)
    progress = db.Column(db.Text(), nullable=False)
    delivery_occurrence_ids = db.Column(db.Text(), nullable=True)
    error_type = db.Column(db.String(128), nullable=True)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    completed_at = db.Column(db.DateTime(), nullable=True)
    delegation = db.relationship(
        'CDEReportDelegation', back_populates='occurrences'
    )


class BIAlert(db.Model):
    """Threshold alert or scheduled snapshot subscription on a BI resource.

    ``definition`` is the validated JSON (schedule, condition, channels);
    the unattended-run authority lives in ``BIAlertDelegation`` and reuses
    the report scheduler's credential envelope and lease machinery.
    """
    __tablename__ = 'cde_bi_alert'
    __table_args__ = (
        db.UniqueConstraint(
            'user_id', 'endpoint_id', 'kind', 'name',
            name='uq_cde_bi_alert_name'
        ),
        db.CheckConstraint(
            "kind IN ('alert', 'subscription')",
            name='ck_cde_bi_alert_kind'
        ),
        db.CheckConstraint(
            "resource_type IN ('question', 'dashboard')",
            name='ck_cde_bi_alert_resource'
        ),
        db.CheckConstraint(
            "status IN ('active', 'paused')", name='ck_cde_bi_alert_status'
        ),
        db.CheckConstraint(
            "breach_state IN ('unknown', 'ok', 'breach')",
            name='ck_cde_bi_alert_breach'
        ),
        db.Index(
            'ix_cde_bi_alert_resource',
            'endpoint_id', 'resource_type', 'resource_id'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    kind = db.Column(db.String(16), nullable=False)
    name = db.Column(db.String(256), nullable=False)
    resource_type = db.Column(db.String(16), nullable=False)
    resource_id = db.Column(db.String(36), nullable=False)
    resource_revision = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(16), nullable=False, default='active')
    pause_reason = db.Column(db.String(48), nullable=True)
    paused_at = db.Column(db.DateTime(), nullable=True)
    muted_until = db.Column(db.DateTime(), nullable=True)
    breach_state = db.Column(db.String(16), nullable=False, default='unknown')
    pending_notify = db.Column(db.Boolean(), nullable=False, default=False)
    last_value = db.Column(db.Text(), nullable=True)
    last_evaluated_at = db.Column(db.DateTime(), nullable=True)
    last_fired_at = db.Column(db.DateTime(), nullable=True)
    consecutive_failures = db.Column(
        db.Integer, nullable=False, default=0
    )
    schedule_anchor = db.Column(db.DateTime(), nullable=False)
    revision = db.Column(db.Integer, nullable=False, default=1)
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    delegation = db.relationship(
        'BIAlertDelegation', back_populates='alert', uselist=False,
        cascade=CASCADE_STR
    )
    events = db.relationship(
        'BIAlertEvent', back_populates='alert', cascade=CASCADE_STR
    )


class BIAlertDelegation(db.Model):
    """Revocable authority for unattended runs of one alert.

    Shaped like ``CDEReportDelegation`` so the report scheduler's
    repository and service operate on it unchanged.
    """
    __tablename__ = 'cde_bi_alert_delegation'
    __table_args__ = (
        db.UniqueConstraint('alert_id', name='uq_cde_bi_alert_delegation'),
        db.CheckConstraint(
            "state IN ('active', 'revoked', 'expired')",
            name='ck_cde_bi_alert_delegation_state'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    alert_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_alert.id', ondelete='CASCADE'),
        nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    route_id = db.Column(db.String(128), nullable=False)
    primary_secret_kind = db.Column(db.String(128), nullable=True)
    endpoint_generation = db.Column(db.String(64), nullable=False)
    state = db.Column(db.String(16), nullable=False)
    credential_generation = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    expires_at = db.Column(db.DateTime(), nullable=False)
    revoked_at = db.Column(db.DateTime(), nullable=True)
    alert = db.relationship('BIAlert', back_populates='delegation')
    endpoint = db.relationship('EndpointProfile')
    credentials = db.relationship(
        'BIAlertCredential', back_populates='delegation',
        cascade=CASCADE_STR
    )
    occurrences = db.relationship(
        'BIAlertOccurrence', back_populates='delegation',
        cascade=CASCADE_STR
    )


class BIAlertCredential(db.Model):
    """One authenticated-encryption envelope scoped to an alert delegation."""
    __tablename__ = 'cde_bi_alert_credential'
    __table_args__ = (
        db.UniqueConstraint(
            'delegation_id', 'secret_kind',
            name='uq_cde_bi_alert_secret_kind'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    delegation_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_bi_alert_delegation.id', ondelete='CASCADE'),
        nullable=False
    )
    secret_kind = db.Column(db.String(128), nullable=False)
    key_id = db.Column(db.String(64), nullable=False)
    encrypted_value = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    delegation = db.relationship(
        'BIAlertDelegation', back_populates='credentials'
    )


class BIAlertOccurrence(db.Model):
    """Durable claim and outcome record for one scheduled alert instant."""
    __tablename__ = 'cde_bi_alert_occurrence'
    __table_args__ = (
        db.UniqueConstraint(
            'delegation_id', 'scheduled_for',
            name='uq_cde_bi_alert_instant'
        ),
        db.CheckConstraint(
            "state IN ('scheduled', 'claimed', 'executing', 'delivering', "
            "'delivered', 'failed', 'cancel_requested', 'cancelled', "
            "'outcome_unknown')",
            name='ck_cde_bi_alert_occurrence_state'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    delegation_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_bi_alert_delegation.id', ondelete='CASCADE'),
        nullable=False
    )
    scheduled_for = db.Column(db.DateTime(), nullable=False)
    state = db.Column(db.String(32), nullable=False)
    claim_token_digest = db.Column(db.String(64), nullable=True)
    claimed_by = db.Column(db.String(128), nullable=True)
    lease_expires_at = db.Column(db.DateTime(), nullable=True)
    phase = db.Column(db.String(32), nullable=False)
    progress = db.Column(db.Text(), nullable=False)
    delivery_occurrence_ids = db.Column(db.Text(), nullable=True)
    error_type = db.Column(db.String(128), nullable=True)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    completed_at = db.Column(db.DateTime(), nullable=True)
    delegation = db.relationship(
        'BIAlertDelegation', back_populates='occurrences'
    )


class BIAlertEvent(db.Model):
    """Secret-free, SQL-free history of one evaluation and its deliveries."""
    __tablename__ = 'cde_bi_alert_event'
    __table_args__ = (
        db.Index('ix_cde_bi_alert_event_alert', 'alert_id', 'created_at'),
    )
    id = db.Column(db.String(36), primary_key=True)
    alert_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_alert.id', ondelete='CASCADE'),
        nullable=False
    )
    trigger = db.Column(db.String(16), nullable=False)
    outcome = db.Column(db.String(24), nullable=False)
    fired = db.Column(db.Boolean(), nullable=False, default=False)
    suppressed = db.Column(db.String(24), nullable=True)
    resource_revision = db.Column(db.Integer, nullable=True)
    value = db.Column(db.Text(), nullable=True)
    deliveries = db.Column(db.Text(), nullable=False, default='[]')
    error_class = db.Column(db.String(64), nullable=True)
    error_message = db.Column(db.String(300), nullable=True)
    created_at = db.Column(db.DateTime(), nullable=False)
    alert = db.relationship('BIAlert', back_populates='events')



class DDEtlSchedule(db.Model):
    """The unattended-run schedule of one Data Developer pipeline, capture flow or replication server (the subject is in its own store)."""
    __tablename__ = 'cde_dd_etl_schedule'
    __table_args__ = (
        db.UniqueConstraint(
            'user_id', 'subject_id', name='uq_cde_dd_etl_schedule_pipeline'
        ),
        db.CheckConstraint(
            "status IN ('active', 'paused')",
            name='ck_cde_dd_etl_schedule_status'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    kind = db.Column(
        db.String(16), nullable=False, default='pipeline',
        server_default='pipeline'
    )
    subject_id = db.Column(db.String(36), nullable=False)
    subject_version = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(256), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='active')
    pause_reason = db.Column(db.String(48), nullable=True)
    paused_at = db.Column(db.DateTime(), nullable=True)
    schedule = db.Column(db.Text(), nullable=False)
    schedule_anchor = db.Column(db.DateTime(), nullable=False)
    servers = db.Column(db.Text(), nullable=False)
    acknowledged = db.Column(db.Text(), nullable=False)
    consecutive_failures = db.Column(db.Integer, nullable=False, default=0)
    last_state = db.Column(db.String(16), nullable=True)
    last_run_at = db.Column(db.DateTime(), nullable=True)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    delegations = db.relationship(
        'DDEtlDelegation', back_populates='schedule', cascade=CASCADE_STR
    )


class DDEtlDelegation(db.Model):
    """Revocable authority for unattended runs on one server of a pipeline.

    Shaped like ``BIAlertDelegation`` so the report scheduler's repository and
    service operate on it; only the primary delegation carries occurrences.
    """
    __tablename__ = 'cde_dd_etl_delegation'
    __table_args__ = (
        db.UniqueConstraint(
            'schedule_id', 'endpoint_id', name='uq_cde_dd_etl_delegation'
        ),
        db.CheckConstraint(
            "state IN ('active', 'revoked', 'expired')",
            name='ck_cde_dd_etl_delegation_state'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    schedule_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_dd_etl_schedule.id', ondelete='CASCADE'),
        nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    is_primary = db.Column(db.Boolean(), nullable=False, default=False)
    writes = db.Column(db.Boolean(), nullable=False, default=False)
    route_id = db.Column(db.String(128), nullable=False)
    primary_secret_kind = db.Column(db.String(128), nullable=True)
    endpoint_generation = db.Column(db.String(64), nullable=False)
    state = db.Column(db.String(16), nullable=False)
    credential_generation = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    expires_at = db.Column(db.DateTime(), nullable=False)
    revoked_at = db.Column(db.DateTime(), nullable=True)
    schedule = db.relationship('DDEtlSchedule', back_populates='delegations')
    endpoint = db.relationship('EndpointProfile')
    credentials = db.relationship(
        'DDEtlCredential', back_populates='delegation', cascade=CASCADE_STR
    )
    occurrences = db.relationship(
        'DDEtlOccurrence', back_populates='delegation', cascade=CASCADE_STR
    )


class DDEtlCredential(db.Model):
    """One authenticated-encryption envelope scoped to a pipeline delegation."""
    __tablename__ = 'cde_dd_etl_credential'
    __table_args__ = (
        db.UniqueConstraint(
            'delegation_id', 'secret_kind', name='uq_cde_dd_etl_secret_kind'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    delegation_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_dd_etl_delegation.id', ondelete='CASCADE'),
        nullable=False
    )
    secret_kind = db.Column(db.String(128), nullable=False)
    key_id = db.Column(db.String(64), nullable=False)
    encrypted_value = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    delegation = db.relationship(
        'DDEtlDelegation', back_populates='credentials'
    )


class DDEtlOccurrence(db.Model):
    """Durable claim and outcome record for one scheduled pipeline instant."""
    __tablename__ = 'cde_dd_etl_occurrence'
    __table_args__ = (
        db.UniqueConstraint(
            'delegation_id', 'scheduled_for', name='uq_cde_dd_etl_instant'
        ),
        db.CheckConstraint(
            "state IN ('scheduled', 'claimed', 'executing', 'delivering', "
            "'delivered', 'failed', 'cancel_requested', 'cancelled', "
            "'outcome_unknown')",
            name='ck_cde_dd_etl_occurrence_state'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    delegation_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_dd_etl_delegation.id', ondelete='CASCADE'),
        nullable=False
    )
    scheduled_for = db.Column(db.DateTime(), nullable=False)
    state = db.Column(db.String(32), nullable=False)
    claim_token_digest = db.Column(db.String(64), nullable=True)
    claimed_by = db.Column(db.String(128), nullable=True)
    lease_expires_at = db.Column(db.DateTime(), nullable=True)
    phase = db.Column(db.String(32), nullable=False)
    progress = db.Column(db.Text(), nullable=False)
    run_id = db.Column(db.String(36), nullable=True)
    error_type = db.Column(db.String(128), nullable=True)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    completed_at = db.Column(db.DateTime(), nullable=True)
    delegation = db.relationship(
        'DDEtlDelegation', back_populates='occurrences'
    )


class BINotification(db.Model):
    """In-app notification for one recipient (alert or subscription)."""
    __tablename__ = 'cde_bi_notification'
    __table_args__ = (
        db.Index(
            'ix_cde_bi_notification_user',
            'user_id', 'endpoint_id', 'read_at'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    alert_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_alert.id', ondelete='SET NULL'),
        nullable=True
    )
    kind = db.Column(db.String(16), nullable=False)
    resource_type = db.Column(db.String(16), nullable=False)
    resource_id = db.Column(db.String(36), nullable=False)
    title = db.Column(db.String(256), nullable=False)
    body = db.Column(db.Text(), nullable=False)
    data = db.Column(db.Text(), nullable=False, default='{}')
    created_at = db.Column(db.DateTime(), nullable=False)
    read_at = db.Column(db.DateTime(), nullable=True)


class BIEmbed(db.Model):
    """Signed-embedding definition of one dashboard or question.

    ``definition`` is the validated JSON (parameter modes, claim names,
    allowed origins, display options, token lifetime cap).  Signing secrets
    live encrypted in ``BIEmbedKey``; run-as authority in ``BIEmbedDelegation``.
    """
    __tablename__ = 'cde_bi_embed'
    __table_args__ = (
        db.UniqueConstraint(
            'user_id', 'endpoint_id', 'name', name='uq_cde_bi_embed_name'
        ),
        db.CheckConstraint(
            "resource_type IN ('question', 'dashboard')",
            name='ck_cde_bi_embed_resource'
        ),
        db.CheckConstraint(
            "status IN ('enabled', 'disabled', 'revoked')",
            name='ck_cde_bi_embed_status'
        ),
        db.Index(
            'ix_cde_bi_embed_resource',
            'endpoint_id', 'resource_type', 'resource_id'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    name = db.Column(db.String(256), nullable=False)
    resource_type = db.Column(db.String(16), nullable=False)
    resource_id = db.Column(db.String(36), nullable=False)
    resource_revision = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(16), nullable=False)
    disabled_reason = db.Column(db.String(48), nullable=True)
    expires_at = db.Column(db.DateTime(), nullable=True)
    revision = db.Column(db.Integer, nullable=False, default=1)
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    keys = db.relationship(
        'BIEmbedKey', back_populates='embed', cascade=CASCADE_STR
    )
    delegation = db.relationship(
        'BIEmbedDelegation', back_populates='embed', uselist=False,
        cascade=CASCADE_STR
    )


class BIEmbedKey(db.Model):
    """One signing secret of an embed, encrypted with the worker key ring.

    At most two rows per embed: the ``current`` key (used to mint server
    side) and the ``previous`` key (still verifies during a rotation).
    """
    __tablename__ = 'cde_bi_embed_key'
    __table_args__ = (
        db.UniqueConstraint('embed_id', 'kid', name='uq_cde_bi_embed_kid'),
        db.UniqueConstraint('embed_id', 'slot', name='uq_cde_bi_embed_slot'),
        db.CheckConstraint(
            "slot IN ('current', 'previous')", name='ck_cde_bi_embed_slot'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    embed_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_embed.id', ondelete='CASCADE'),
        nullable=False
    )
    kid = db.Column(db.String(32), nullable=False)
    slot = db.Column(db.String(16), nullable=False)
    key_id = db.Column(db.String(64), nullable=False)
    encrypted_value = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    embed = db.relationship('BIEmbed', back_populates='keys')


class BIEmbedDelegation(db.Model):
    """Revocable run-as authority of one embed (the owner's credentials).

    Shaped like ``BIAlertDelegation`` so the report scheduler's credential
    capture and workspace reconstruction serve it unchanged.
    """
    __tablename__ = 'cde_bi_embed_delegation'
    __table_args__ = (
        db.UniqueConstraint('embed_id', name='uq_cde_bi_embed_delegation'),
        db.CheckConstraint(
            "state IN ('active', 'revoked', 'expired')",
            name='ck_cde_bi_embed_delegation_state'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    embed_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_embed.id', ondelete='CASCADE'),
        nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False
    )
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    route_id = db.Column(db.String(128), nullable=False)
    primary_secret_kind = db.Column(db.String(128), nullable=True)
    endpoint_generation = db.Column(db.String(64), nullable=False)
    state = db.Column(db.String(16), nullable=False)
    credential_generation = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    expires_at = db.Column(db.DateTime(), nullable=False)
    revoked_at = db.Column(db.DateTime(), nullable=True)
    embed = db.relationship('BIEmbed', back_populates='delegation')
    endpoint = db.relationship('EndpointProfile')
    credentials = db.relationship(
        'BIEmbedCredential', back_populates='delegation',
        cascade=CASCADE_STR
    )


class BIEmbedCredential(db.Model):
    """One authenticated-encryption envelope scoped to an embed delegation."""
    __tablename__ = 'cde_bi_embed_credential'
    __table_args__ = (
        db.UniqueConstraint(
            'delegation_id', 'secret_kind',
            name='uq_cde_bi_embed_secret_kind'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    delegation_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_bi_embed_delegation.id', ondelete='CASCADE'),
        nullable=False
    )
    secret_kind = db.Column(db.String(128), nullable=False)
    key_id = db.Column(db.String(64), nullable=False)
    encrypted_value = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    delegation = db.relationship(
        'BIEmbedDelegation', back_populates='credentials'
    )


class BIEmbedJti(db.Model):
    """Consumed one-time token identifiers (replay protection)."""
    __tablename__ = 'cde_bi_embed_jti'
    __table_args__ = (
        db.Index('ix_cde_bi_embed_jti_expiry', 'expires_at'),
    )
    embed_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_embed.id', ondelete='CASCADE'),
        primary_key=True
    )
    jti = db.Column(db.String(128), primary_key=True)
    expires_at = db.Column(db.DateTime(), nullable=False)


class BIEmbedStat(db.Model):
    """Daily view counters of one embed: counts only, no viewer data."""
    __tablename__ = 'cde_bi_embed_stat'
    embed_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_embed.id', ondelete='CASCADE'),
        primary_key=True
    )
    day = db.Column(db.String(10), primary_key=True)
    views = db.Column(db.Integer, nullable=False, default=0)
    card_runs = db.Column(db.Integer, nullable=False, default=0)
    errors = db.Column(db.Integer, nullable=False, default=0)


class EndpointRuntimeIdentity(db.Model):
    """Declared target and separately verified runtime identity."""
    __tablename__ = 'cde_endpoint_runtime_identity'
    endpoint_id = db.Column(
        db.String(36),
        db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        primary_key=True
    )
    declared_runtime_family = db.Column(db.String(128), nullable=False)
    declared_runtime_version = db.Column(db.String(64), nullable=True)
    verified_runtime_family = db.Column(db.String(128), nullable=True)
    verified_runtime_version = db.Column(db.String(64), nullable=True)
    verification_state = db.Column(db.String(32), nullable=False)
    verified_at = db.Column(db.DateTime(), nullable=True)
    verification_evidence_reference = db.Column(
        db.String(256), nullable=True
    )
    endpoint = db.relationship(
        'EndpointProfile', back_populates='runtime_identity'
    )


class EndpointRoute(db.Model):
    """Provider-owned route reference without embedded credentials."""
    __tablename__ = 'cde_endpoint_route'
    __table_args__ = (
        db.UniqueConstraint(
            'endpoint_id', 'priority', name='uq_cde_endpoint_route_priority'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    endpoint_id = db.Column(
        db.String(36),
        db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    route_kind = db.Column(db.String(64), nullable=False)
    route_reference = db.Column(db.String(256), nullable=False)
    priority = db.Column(db.Integer(), nullable=False)
    configuration = db.Column(db.Text(), nullable=False, default='{}')
    endpoint = db.relationship('EndpointProfile', back_populates='routes')


class EndpointDatabaseTarget(db.Model):
    """A database attachment owned by a server/instance endpoint.

    Routes describe how to reach a server and remain available for failover.
    Database targets are deliberately separate: two databases on one server
    are not alternate network routes and must never participate in retry or
    failover selection.
    """
    __tablename__ = 'cde_endpoint_database_target'
    __table_args__ = (
        db.CheckConstraint(
            'active >= 0 AND active <= 1',
            name='ck_cde_endpoint_database_target_active'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    endpoint_id = db.Column(
        db.String(36),
        db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    display_name = db.Column(db.String(256), nullable=False)
    database = db.Column(db.Text(), nullable=False)
    configuration = db.Column(db.Text(), nullable=False, default='{}')
    # Registration aliases can share a physical filename. Credentials remain
    # protected columns, never part of configuration JSON or catalog DTOs.
    registration_user = db.Column(db.String(255), nullable=True)
    registration_password = db.Column(db.String(), nullable=True)
    registration_credentials = db.Column(
        db.Boolean(), nullable=False, default=False, server_default=db.false())
    active = db.Column(db.Boolean(), nullable=False, default=False)
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    updated_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now(),
        onupdate=db.func.now()
    )
    endpoint = db.relationship(
        'EndpointProfile', back_populates='database_targets'
    )


class EndpointSecretReference(db.Model):
    """Opaque reference to a protected secret owned outside endpoint JSON."""
    __tablename__ = 'cde_endpoint_secret_reference'
    __table_args__ = (
        db.UniqueConstraint(
            'endpoint_id', 'secret_kind',
            name='uq_cde_endpoint_secret_kind'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    endpoint_id = db.Column(
        db.String(36),
        db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    secret_kind = db.Column(db.String(64), nullable=False)
    storage_kind = db.Column(db.String(64), nullable=False)
    secret_reference = db.Column(db.String(256), nullable=False)
    endpoint = db.relationship(
        'EndpointProfile', back_populates='secret_references'
    )


class EndpointTLSProfile(db.Model):
    """TLS configuration reference with no copied paths or secret material."""
    __tablename__ = 'cde_endpoint_tls_profile'
    endpoint_id = db.Column(
        db.String(36),
        db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        primary_key=True
    )
    tls_mode = db.Column(db.String(64), nullable=False)
    configuration_reference = db.Column(db.String(256), nullable=False)
    endpoint = db.relationship(
        'EndpointProfile', back_populates='tls_profile'
    )


class EndpointEvidenceSnapshot(db.Model):
    """Evidence reference and redacted migration state for an endpoint."""
    __tablename__ = 'cde_endpoint_evidence_snapshot'
    id = db.Column(db.String(36), primary_key=True)
    endpoint_id = db.Column(
        db.String(36),
        db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        nullable=False
    )
    evidence_kind = db.Column(db.String(64), nullable=False)
    evidence_reference = db.Column(db.String(256), nullable=False)
    snapshot_data = db.Column(db.Text(), nullable=False)
    expires_at = db.Column(db.DateTime(), nullable=True)
    endpoint = db.relationship(
        'EndpointProfile', back_populates='evidence_snapshots'
    )


class EndpointExtensionProfile(db.Model):
    """Namespaced provider extension data governed by a schema reference."""
    __tablename__ = 'cde_endpoint_extension_profile'
    endpoint_id = db.Column(
        db.String(36),
        db.ForeignKey(ENDPOINT_ID, ondelete='CASCADE'),
        primary_key=True
    )
    schema_reference = db.Column(db.String(256), nullable=False)
    profile_data = db.Column(db.Text(), nullable=False, default='{}')
    redaction_state = db.Column(db.String(64), nullable=False)
    endpoint = db.relationship(
        'EndpointProfile', back_populates='extension_profile'
    )


class ProfileMigrationRun(db.Model, UserScopedMixin):
    """Consent receipt and rollback marker for a profile import."""
    __tablename__ = 'cde_profile_migration_run'
    __table_args__ = (
        db.UniqueConstraint(
            'user_id', 'source_profile_id', 'migration_version',
            name='uq_cde_profile_migration_source'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID), nullable=False
    )
    source_profile_id = db.Column(db.String(64), nullable=False)
    source_snapshot_sha256 = db.Column(db.String(64), nullable=False)
    source_schema_version = db.Column(db.Integer(), nullable=True)
    migration_version = db.Column(db.String(32), nullable=False)
    selected_categories = db.Column(db.Text(), nullable=False)
    status = db.Column(db.String(32), nullable=False)
    consent_reference = db.Column(db.String(256), nullable=False)
    summary = db.Column(db.Text(), nullable=False, default='{}')
    incompatibility_report = db.Column(
        db.Text(), nullable=False, default='{}'
    )
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    completed_at = db.Column(db.DateTime(), nullable=True)
    rolled_back_at = db.Column(db.DateTime(), nullable=True)
    items = db.relationship(
        'ProfileMigrationItem', back_populates='run', cascade=CASCADE_STR
    )


class ProfileMigrationItem(db.Model, UserScopedMixin):
    """Idempotency and target-ownership marker for one imported item."""
    __tablename__ = 'cde_profile_migration_item'
    __table_args__ = (
        db.UniqueConstraint(
            'user_id', 'source_profile_id', 'item_kind', 'source_key',
            name='uq_cde_profile_migration_item_source'
        ),
    )
    id = db.Column(db.String(36), primary_key=True)
    run_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_profile_migration_run.id', ondelete='CASCADE'),
        nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID), nullable=False
    )
    source_profile_id = db.Column(db.String(64), nullable=False)
    item_kind = db.Column(db.String(64), nullable=False)
    source_key = db.Column(db.String(256), nullable=False)
    item_fingerprint = db.Column(db.String(64), nullable=False)
    target_reference = db.Column(db.String(256), nullable=False)
    created_target = db.Column(db.Boolean(), nullable=False, default=False)
    status = db.Column(db.String(32), nullable=False)
    created_at = db.Column(
        db.DateTime(), nullable=False, server_default=db.func.now()
    )
    rolled_back_at = db.Column(db.DateTime(), nullable=True)
    run = db.relationship('ProfileMigrationRun', back_populates='items')


def _create_legacy_endpoint(connection, source_kind, source):
    """Create additive endpoint records for a new legacy registration."""
    endpoint_id = str(uuid.uuid4())
    endpoint_uuid = uuid.UUID(endpoint_id)
    endpoint_mode = 'legacy_native'

    def child_id(kind):
        return str(uuid.uuid5(endpoint_uuid, kind))

    def namespace_id(purpose):
        return child_id(f'namespace:{endpoint_mode}:{purpose}')

    source_reference = f'{source_kind}:{source.id}'
    registration = getattr(source, '_cde_endpoint_registration', None)
    provider_managed = registration is not None
    route_configuration = getattr(
        source, '_cde_endpoint_route_configuration', {}
    )
    if registration is None:
        registration = {
            'experience_family': 'postgresql',
            'provider_id': 'org.pgadmin.postgresql',
            'provider_version': None,
            'profile_id': 'postgresql-unverified-registration',
            'profile_version': None,
            'target_adapter_id': 'legacy-pgadmin-server',
            'target_adapter_version': None,
        }
        created_from = f'legacy_{source_kind}_create'
    else:
        created_from = f'cde_{source_kind}_create'
    legacy_ids = {
        'legacy_server_id': None,
        'legacy_shared_server_id': None,
    }
    legacy_ids[
        'legacy_server_id'
        if source_kind == 'server' else 'legacy_shared_server_id'
    ] = source.id
    connection.execute(EndpointProfile.__table__.insert().values(
        id=endpoint_id,
        user_id=source.user_id,
        experience_family=registration['experience_family'],
        endpoint_mode=endpoint_mode,
        provider_id=registration['provider_id'],
        provider_version=registration['provider_version'],
        profile_id=registration['profile_id'],
        profile_version=registration['profile_version'],
        profile_generation=child_id('profile-generation:initial'),
        target_adapter_id=registration['target_adapter_id'],
        target_adapter_version=registration['target_adapter_version'],
        pool_namespace=namespace_id('pool'),
        session_namespace=namespace_id('session'),
        cache_namespace=namespace_id('cache'),
        diagnostic_namespace=namespace_id('diagnostic'),
        created_from=created_from,
        **legacy_ids
    ))
    connection.execute(EndpointRuntimeIdentity.__table__.insert().values(
        endpoint_id=endpoint_id,
        declared_runtime_family=registration['experience_family'],
        declared_runtime_version=registration['profile_version'],
        verified_runtime_family=None,
        verified_runtime_version=None,
        verification_state='unverified',
        verified_at=None,
        verification_evidence_reference=None,
    ))
    connection.execute(EndpointRoute.__table__.insert().values(
        id=child_id('route:0'),
        endpoint_id=endpoint_id,
        route_kind=registration.get('route_kind', 'legacy_registration'),
        route_reference=source_reference,
        priority=0,
        configuration=json.dumps(
            route_configuration, sort_keys=True, separators=(',', ':')
        ),
    ))
    primary_secret_kind = (
        'api_token'
        if route_configuration.get('auth_kind') == 'bearer'
        else 'database_password'
    )
    declared_secret_fields = registration.get('secret_fields', [])
    if declared_secret_fields:
        secret_columns = tuple(
            (
                field['secret_kind'], 'password',
                f":{field['secret_kind']}",
            )
            for field in declared_secret_fields
        ) + (('tunnel_password', 'tunnel_password', ''),)
    else:
        secret_columns = (
            (primary_secret_kind, 'password', ''),
            ('tunnel_password', 'tunnel_password', ''),
        )
    if declared_secret_fields or registration.get(
        'supports_secret', registration.get('requires_secret', True)
    ):
        connection.execute(EndpointSecretReference.__table__.insert(), [
            {
                'id': child_id(f'secret-reference:{secret_kind}'),
                'endpoint_id': endpoint_id,
                'secret_kind': secret_kind,
                'storage_kind': 'legacy_protected_column',
                'secret_reference': (
                    f'{source_reference}:{column}{kind_suffix}'
                ),
            }
            for secret_kind, column, kind_suffix in secret_columns
        ])
    connection.execute(EndpointTLSProfile.__table__.insert().values(
        endpoint_id=endpoint_id,
        tls_mode=(
            'per_route'
            if provider_managed else 'legacy_inherited'
        ),
        configuration_reference=(
            f'cde-endpoint-routes:{endpoint_id}'
            if provider_managed
            else f'{source_reference}:connection_params'
        ),
    ))
    connection.execute(EndpointEvidenceSnapshot.__table__.insert().values(
        id=child_id('evidence:registration'),
        endpoint_id=endpoint_id,
        evidence_kind='registration_snapshot',
        evidence_reference='cdeadmin:endpoint-registration:v1',
        snapshot_data=json.dumps({
            'legacy_id': source.id,
            'legacy_kind': source_kind,
            'profile_id': registration['profile_id'],
            'runtime_verification': 'unverified',
        }, sort_keys=True, separators=(',', ':')),
        expires_at=None,
    ))
    connection.execute(EndpointExtensionProfile.__table__.insert().values(
        endpoint_id=endpoint_id,
        schema_reference='cdeadmin.endpoint.extensions.v1',
        profile_data='{}',
        redaction_state='no_legacy_payload_copied',
    ))


@event.listens_for(Server, 'after_insert')
def _create_server_endpoint(mapper, connection, source):
    """Ensure every newly registered Server receives endpoint identity."""
    _create_legacy_endpoint(connection, 'server', source)


@event.listens_for(SharedServer, 'after_insert')
def _create_shared_server_endpoint(mapper, connection, source):
    """Ensure every per-user SharedServer receives endpoint identity."""
    _create_legacy_endpoint(connection, 'sharedserver', source)


class Macros(db.Model):
    """Define a particular macro."""
    __tablename__ = 'macros'
    id = db.Column(db.Integer, primary_key=True)
    alt = db.Column(db.Boolean(), nullable=False)
    control = db.Column(db.Boolean(), nullable=False)
    key = db.Column(db.String(32), nullable=False)
    key_code = db.Column(db.Integer, nullable=False)


class UserMacros(db.Model, UserScopedMixin):
    """Define the macro for a particular user."""
    __tablename__ = 'user_macros'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    mid = db.Column(
        db.Integer, db.ForeignKey('macros.id'), nullable=True
    )
    uid = db.Column(
        db.Integer, db.ForeignKey(USER_ID)
    )
    name = db.Column(db.String(1024), nullable=False)
    sql = db.Column(db.Text(), nullable=False)


class UserMFA(db.Model, UserScopedMixin):
    """Stores the options for the MFA for a particular user."""
    __tablename__ = 'user_mfa'
    user_id = db.Column(db.Integer, db.ForeignKey(USER_ID), primary_key=True)
    mfa_auth = db.Column(db.String(64), primary_key=True)
    options = db.Column(db.Text(), nullable=True)
    user = db.relationship(
        'User',
        backref=db.backref('user', cascade=CASCADE_STR)
    )


class BIJob(db.Model):
    """A BI job: the user's questions, datasources and displays (docs/ANALYTICS_JOB_MODEL.md).

    ``model_json`` holds the normalised job (datasources, displays, parameters).  It never holds a credential or a
    connection detail: connections are rows of ``cde_bi_job_connection`` and credentials stay in the vault.
    """
    __tablename__ = 'cde_bi_job'
    __table_args__ = (
        db.CheckConstraint(
            "type IN ('private_local', 'private_common', 'private_shared', "
            "'public_common')", name='ck_cde_bi_job_type'),
        db.CheckConstraint(
            "status IN ('WIP', 'DRAFT', 'PENDING', 'APPROVED')",
            name='ck_cde_bi_job_status'),
        db.Index('ix_cde_bi_job_owner', 'user_id', 'type'),
        db.Index('ix_cde_bi_job_project', 'project_ref'),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False)
    type = db.Column(db.String(16), nullable=False, default='private_local')
    name = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text(), nullable=False, default='')
    status = db.Column(db.String(10), nullable=False, default='WIP')
    revision = db.Column(db.Integer, nullable=False, default=1)
    revision_of_job_id = db.Column(db.String(36), nullable=True)
    revision_of_revision = db.Column(db.Integer, nullable=True)
    project_ref = db.Column(db.String(80), nullable=True)
    collection = db.Column(db.String(512), nullable=False, default='')
    language = db.Column(db.String(16), nullable=False, default='en')
    run_as_mode = db.Column(db.String(16), nullable=False,
                            default='current_user')
    run_as_account_ref = db.Column(db.String(80), nullable=True)
    model_json = db.Column(db.Text(), nullable=False, default='{}')
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
    version = db.Column(db.Integer, nullable=False, default=1)
    __mapper_args__ = {
        'version_id_col': version,
        'version_id_generator': False,
    }


class BIJobConnection(db.Model):
    """A connection a job uses, chosen from the connections open in the Data Navigator."""
    __tablename__ = 'cde_bi_job_connection'
    __table_args__ = (
        db.UniqueConstraint('job_id', 'connection_ref',
                            name='uq_cde_bi_job_connection'),
    )
    id = db.Column(db.String(36), primary_key=True)
    job_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job.id', ondelete='CASCADE'),
        nullable=False)
    connection_ref = db.Column(db.String(120), nullable=False)
    server_id = db.Column(db.Integer, nullable=True)
    database_target_id = db.Column(db.String(36), nullable=True)
    label = db.Column(db.String(256), nullable=False, default='')
    engine = db.Column(db.String(64), nullable=False, default='')
    account_name = db.Column(db.String(128), nullable=False, default='')
    database_name = db.Column(db.String(256), nullable=False, default='')


class BIJobCollection(db.Model):
    """A folder for jobs (docs/ANALYTICS_MODULE.md AN-LIB-01, AD-2): owner-scoped, nested, grantable."""
    __tablename__ = 'cde_bi_job_collection'
    __table_args__ = (
        db.Index('ix_cde_bi_job_collection_parent', 'user_id', 'parent_id'),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False)
    parent_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_bi_job_collection.id', ondelete='CASCADE'),
        nullable=True)
    name = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text(), nullable=False, default='')
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)


class BIJobPlacement(db.Model):
    """Which collection holds a job.  Kept off the job row: filing a job never changes its revision or version (AN-LIB-21)."""
    __tablename__ = 'cde_bi_job_placement'
    job_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job.id', ondelete='CASCADE'),
        primary_key=True)
    collection_id = db.Column(
        db.String(36),
        db.ForeignKey('cde_bi_job_collection.id', ondelete='SET NULL'),
        nullable=True)


class BIJobTag(db.Model):
    """A tag on a job; organisation only, never part of the job's revision."""
    __tablename__ = 'cde_bi_job_tag'
    job_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job.id', ondelete='CASCADE'),
        primary_key=True)
    tag = db.Column(db.String(64), primary_key=True)


class BIJobUserState(db.Model):
    """One user's pin, bookmark and last opening of a job (a viewer may bookmark, AN-LIB-15)."""
    __tablename__ = 'cde_bi_job_user_state'
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'),
        primary_key=True)
    job_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job.id', ondelete='CASCADE'),
        primary_key=True)
    pinned = db.Column(db.Boolean(), nullable=False, default=False)
    bookmarked = db.Column(db.Boolean(), nullable=False, default=False)
    last_opened_at = db.Column(db.DateTime(), nullable=True)


class BIJobTrash(db.Model):
    """A job in the owner's trash.  An approved job is never trashed: it is archived (AN-LIB-18)."""
    __tablename__ = 'cde_bi_job_trash'
    job_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job.id', ondelete='CASCADE'),
        primary_key=True)
    trashed_by = db.Column(db.Integer, nullable=True)
    trashed_at = db.Column(db.DateTime(), nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False, default=0)


class BIJobLimit(db.Model):
    """A per-user allowance (AN-LIB-19); no row means the default."""
    __tablename__ = 'cde_bi_job_limit'
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'),
        primary_key=True)
    trash_bytes = db.Column(db.BigInteger, nullable=False)


class BIJobGrant(db.Model):
    """A level (view, edit, manage) on a job or a job collection for one user or one role (AD-3)."""
    __tablename__ = 'cde_bi_job_grant'
    __table_args__ = (
        db.CheckConstraint(
            "resource_type IN ('job', 'collection')",
            name='ck_cde_bi_job_grant_resource'),
        db.CheckConstraint(
            "level IN ('view', 'edit', 'manage')",
            name='ck_cde_bi_job_grant_level'),
        db.CheckConstraint(
            '(principal_user_id IS NOT NULL AND principal_role_id IS NULL)'
            ' OR (principal_user_id IS NULL AND principal_role_id IS NOT NULL)',
            name='ck_cde_bi_job_grant_principal'),
        db.Index('ix_cde_bi_job_grant_resource', 'resource_type', 'resource_id'),
        db.Index('ix_cde_bi_job_grant_user', 'principal_user_id'),
        db.Index('ix_cde_bi_job_grant_role', 'principal_role_id'),
    )
    id = db.Column(db.String(36), primary_key=True)
    resource_type = db.Column(db.String(16), nullable=False)
    resource_id = db.Column(db.String(36), nullable=False)
    principal_user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=True)
    principal_role_id = db.Column(
        db.Integer, db.ForeignKey('role.id', ondelete='CASCADE'),
        nullable=True)
    level = db.Column(db.String(8), nullable=False)
    created_by = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='SET NULL'),
        nullable=True)
    created_at = db.Column(db.DateTime(), nullable=False)


class BIJobAccessOverride(db.Model):
    """The resource does not inherit collection grants."""
    __tablename__ = 'cde_bi_job_access_override'
    __table_args__ = (
        db.CheckConstraint(
            "resource_type IN ('job', 'collection')",
            name='ck_cde_bi_job_override_resource'),
        db.UniqueConstraint('resource_type', 'resource_id',
                            name='uq_cde_bi_job_override'),
    )
    id = db.Column(db.String(36), primary_key=True)
    resource_type = db.Column(db.String(16), nullable=False)
    resource_id = db.Column(db.String(36), nullable=False)
    created_by = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='SET NULL'),
        nullable=True)
    created_at = db.Column(db.DateTime(), nullable=False)


class BIJobDelivery(db.Model):
    """A threshold alert or a scheduled snapshot subscription on one display or dashboard of a job (AN-DLV-01, AN-DLV-02).

    ``definition`` is the validated JSON (schedule, condition, channels, filters).  ``switch_state`` is the reviewed
    outward-effect switch (AN-DLV-13): nothing is evaluated for delivery or sent while it is ``off``, and approving a job
    never turns it on.  Runs happen as the owner (``user_id``) while the application is open, like the cache refresh.
    """
    __tablename__ = 'cde_bi_job_delivery'
    __table_args__ = (
        db.UniqueConstraint('job_id', 'kind', 'name', name='uq_cde_bi_job_delivery_name'),
        db.CheckConstraint("kind IN ('alert', 'subscription')", name='ck_cde_bi_job_delivery_kind'),
        db.CheckConstraint("target_kind IN ('display', 'dashboard')", name='ck_cde_bi_job_delivery_target'),
        db.CheckConstraint("status IN ('active', 'paused')", name='ck_cde_bi_job_delivery_status'),
        db.CheckConstraint("breach_state IN ('unknown', 'ok', 'breach')", name='ck_cde_bi_job_delivery_breach'),
        db.CheckConstraint("switch_state IN ('off', 'on')", name='ck_cde_bi_job_delivery_switch'),
        db.Index('ix_cde_bi_job_delivery_job', 'job_id'),
        db.Index('ix_cde_bi_job_delivery_due', 'switch_state', 'status', 'next_run_at'),
    )
    id = db.Column(db.String(36), primary_key=True)
    job_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False)
    endpoint_id = db.Column(
        db.String(36), db.ForeignKey(ENDPOINT_ID, ondelete='SET NULL'), nullable=True)
    kind = db.Column(db.String(16), nullable=False)
    name = db.Column(db.String(256), nullable=False)
    target_kind = db.Column(db.String(16), nullable=False)
    target_name = db.Column(db.String(256), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='active')
    pause_reason = db.Column(db.String(48), nullable=True)
    paused_at = db.Column(db.DateTime(), nullable=True)
    muted_until = db.Column(db.DateTime(), nullable=True)
    breach_state = db.Column(db.String(16), nullable=False, default='unknown')
    pending_notify = db.Column(db.Boolean(), nullable=False, default=False)
    last_value = db.Column(db.Text(), nullable=True)
    last_evaluated_at = db.Column(db.DateTime(), nullable=True)
    last_fired_at = db.Column(db.DateTime(), nullable=True)
    consecutive_failures = db.Column(db.Integer, nullable=False, default=0)
    schedule_anchor = db.Column(db.DateTime(), nullable=False)
    next_run_at = db.Column(db.DateTime(), nullable=True)
    switch_state = db.Column(db.String(8), nullable=False, default='off')
    switched_by = db.Column(db.Integer, nullable=True)
    switched_at = db.Column(db.DateTime(), nullable=True)
    revision = db.Column(db.Integer, nullable=False, default=1)
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)


class BIJobDeliveryEvent(db.Model):
    """One evaluation or send of a delivery: what happened, and the state of each channel."""
    __tablename__ = 'cde_bi_job_delivery_event'
    __table_args__ = (db.Index('ix_cde_bi_job_delivery_event', 'delivery_id', 'created_at'),)
    id = db.Column(db.String(36), primary_key=True)
    delivery_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job_delivery.id', ondelete='CASCADE'), nullable=False)
    trigger = db.Column(db.String(16), nullable=False)
    outcome = db.Column(db.String(24), nullable=False)
    fired = db.Column(db.Boolean(), nullable=False, default=False)
    suppressed = db.Column(db.String(24), nullable=True)
    job_version = db.Column(db.Integer, nullable=True)
    value = db.Column(db.Text(), nullable=True)
    deliveries = db.Column(db.Text(), nullable=False, default='[]')
    error_class = db.Column(db.String(64), nullable=True)
    error_message = db.Column(db.String(300), nullable=True)
    created_at = db.Column(db.DateTime(), nullable=False)


class BIJobNotification(db.Model):
    """An in-app notification of one user from a delivery (AN-DLV-07); the shell badge counts the unread ones."""
    __tablename__ = 'cde_bi_job_notification'
    __table_args__ = (db.Index('ix_cde_bi_job_notification_user', 'user_id', 'read_at'),)
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False)
    job_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job.id', ondelete='CASCADE'), nullable=False)
    delivery_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job_delivery.id', ondelete='CASCADE'), nullable=False)
    kind = db.Column(db.String(16), nullable=False)
    title = db.Column(db.String(256), nullable=False)
    body = db.Column(db.Text(), nullable=False)
    data = db.Column(db.Text(), nullable=False, default='{}')
    created_at = db.Column(db.DateTime(), nullable=False)
    read_at = db.Column(db.DateTime(), nullable=True)


class BIJobEmbed(db.Model):
    """A signed embed of one display or dashboard of a job (AN-DLV-08 to AN-DLV-10, AD-5: no public links).

    ``status`` is the reviewed outward-effect switch: ``disabled`` until a person with manage access enables it, ``revoked`` for good once its keys are
    destroyed.  Runs happen as the owner (``user_id``) while the application is open.
    """
    __tablename__ = 'cde_bi_job_embed'
    __table_args__ = (
        db.UniqueConstraint('job_id', 'name', name='uq_cde_bi_job_embed_name'),
        db.CheckConstraint("target_kind IN ('display', 'dashboard')", name='ck_cde_bi_job_embed_target'),
        db.CheckConstraint("status IN ('disabled', 'enabled', 'revoked')", name='ck_cde_bi_job_embed_status'),
        db.Index('ix_cde_bi_job_embed_job', 'job_id'),
    )
    id = db.Column(db.String(36), primary_key=True)
    job_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False)
    name = db.Column(db.String(256), nullable=False)
    target_kind = db.Column(db.String(16), nullable=False)
    target_name = db.Column(db.String(256), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='disabled')
    disabled_reason = db.Column(db.String(48), nullable=True)
    switched_by = db.Column(db.Integer, nullable=True)
    switched_at = db.Column(db.DateTime(), nullable=True)
    expires_at = db.Column(db.DateTime(), nullable=True)
    revision = db.Column(db.Integer, nullable=False, default=1)
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)


class BIJobEmbedKey(db.Model):
    """A signing secret of an embed, encrypted under the worker key ring; one ``current`` and at most one ``previous`` (key rotation)."""
    __tablename__ = 'cde_bi_job_embed_key'
    __table_args__ = (
        db.UniqueConstraint('embed_id', 'kid', name='uq_cde_bi_job_embed_key'),
        db.CheckConstraint("slot IN ('current', 'previous')", name='ck_cde_bi_job_embed_key_slot'),
    )
    id = db.Column(db.String(36), primary_key=True)
    embed_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job_embed.id', ondelete='CASCADE'), nullable=False)
    kid = db.Column(db.String(32), nullable=False)
    slot = db.Column(db.String(16), nullable=False)
    key_id = db.Column(db.String(64), nullable=False)
    encrypted_value = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)


class BIJobEmbedJti(db.Model):
    """A one-time token id that has been opened (replay protection)."""
    __tablename__ = 'cde_bi_job_embed_jti'
    embed_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job_embed.id', ondelete='CASCADE'), primary_key=True)
    jti = db.Column(db.String(64), primary_key=True)
    expires_at = db.Column(db.DateTime(), nullable=False)


class BIJobEmbedDay(db.Model):
    """Daily counts of an embed (never the viewer, never a row)."""
    __tablename__ = 'cde_bi_job_embed_day'
    embed_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job_embed.id', ondelete='CASCADE'), primary_key=True)
    day = db.Column(db.String(10), primary_key=True)
    views = db.Column(db.Integer, nullable=False, default=0)
    runs = db.Column(db.Integer, nullable=False, default=0)
    errors = db.Column(db.Integer, nullable=False, default=0)


class BIJobPublication(db.Model):
    """A dashboard of a job published to the dashboard server: a display-only viewer for devices (AN-DASH-10, AN-DLV-12).

    ``status`` is the reviewed outward-effect switch.  It runs under the publishing identity ``publisher_id``, chosen at publication: a person (the one who
    published), through their open connections.  Row, column and domain security are not applied here; they wait for SBsql.
    """
    __tablename__ = 'cde_bi_job_publication'
    __table_args__ = (
        db.UniqueConstraint('job_id', 'name', name='uq_cde_bi_job_publication_name'),
        db.CheckConstraint("status IN ('disabled', 'enabled')", name='ck_cde_bi_job_publication_status'),
        db.Index('ix_cde_bi_job_publication_job', 'job_id'),
    )
    id = db.Column(db.String(36), primary_key=True)
    job_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job.id', ondelete='CASCADE'), nullable=False)
    publisher_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False)
    name = db.Column(db.String(256), nullable=False)
    dashboard_name = db.Column(db.String(256), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='disabled')
    disabled_reason = db.Column(db.String(48), nullable=True)
    switched_by = db.Column(db.Integer, nullable=True)
    switched_at = db.Column(db.DateTime(), nullable=True)
    revision = db.Column(db.Integer, nullable=False, default=1)
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)


class BIJobDevice(db.Model):
    """A device of a publication.  Only the SHA-256 of its token is kept; the token is shown once, when it is made."""
    __tablename__ = 'cde_bi_job_device'
    __table_args__ = (
        db.UniqueConstraint('token_hash', name='uq_cde_bi_job_device_token'),
        db.Index('ix_cde_bi_job_device_publication', 'publication_id'),
    )
    id = db.Column(db.String(36), primary_key=True)
    publication_id = db.Column(
        db.String(36), db.ForeignKey('cde_bi_job_publication.id', ondelete='CASCADE'), nullable=False)
    label = db.Column(db.String(128), nullable=False)
    token_hash = db.Column(db.String(64), nullable=False)
    token_prefix = db.Column(db.String(12), nullable=False)
    filters = db.Column(db.Text(), nullable=False, default='{}')
    expires_at = db.Column(db.DateTime(), nullable=False)
    created_by = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime(), nullable=False)
    last_seen_at = db.Column(db.DateTime(), nullable=True)
    views = db.Column(db.Integer, nullable=False, default=0)
    revoked_at = db.Column(db.DateTime(), nullable=True)


class BIAiProvider(db.Model):
    """A user's own AI provider record for Analytics drafting (AN-AI-01): family, base address, models.  It never holds a key; a key is given with each request and never stored."""
    __tablename__ = 'cde_bi_ai_provider'
    __table_args__ = (db.UniqueConstraint('user_id', 'slug', name='uq_cde_bi_ai_provider'),)
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey(USER_ID, ondelete='CASCADE'), nullable=False)
    slug = db.Column(db.String(40), nullable=False)
    definition = db.Column(db.Text(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)


class BIJobDeprecation(db.Model):
    """The project's record that an approved job is retired (never part of the job's DDN)."""
    __tablename__ = 'cde_bi_job_deprecation'
    __table_args__ = (
        db.CheckConstraint(
            "target_kind IN ('replacement', 'archive')",
            name='ck_cde_bi_job_deprecation_kind'),
    )
    job_id = db.Column(db.String(36), primary_key=True)
    job_revision = db.Column(db.Integer, nullable=False, default=1)
    target_kind = db.Column(db.String(16), nullable=False)
    replacement_job_id = db.Column(db.String(36), nullable=True)
    replacement_revision = db.Column(db.Integer, nullable=True)
    reason = db.Column(db.String(500), nullable=False, default='')
    confirmed_by = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime(), nullable=False)


class BIGitSetting(db.Model):
    """Git settings of BI jobs at one scope: the application default, a project's setting, or a project's override.

    The most specific scope wins per key (docs/ANALYTICS_JOB_MODEL.md, section 8).  There is no per-job scope.  The settings name a repository
    and a branch; they never hold a credential.
    """
    __tablename__ = 'cde_bi_git_setting'
    __table_args__ = (
        db.UniqueConstraint('scope', 'scope_ref', name='uq_cde_bi_git_setting'),
        db.CheckConstraint(
            "scope IN ('application', 'project', 'project_override')",
            name='ck_cde_bi_git_setting_scope'),
    )
    id = db.Column(db.String(36), primary_key=True)
    scope = db.Column(db.String(16), nullable=False)
    scope_ref = db.Column(db.String(80), nullable=False, default='')
    settings_json = db.Column(db.Text(), nullable=False, default='{}')
    updated_at = db.Column(db.DateTime(), nullable=False)


class BIGitCredential(db.Model):
    """A user's credential for one Git host, used only when that user asks for a clone, pull or push.

    It belongs to the user, not to a job or a project: it is never part of a job file, a repository or a shared store.  The secret is
    encrypted with the key derived from the user's unlocked configuration vault, and no API returns it.
    """
    __tablename__ = 'cde_bi_git_credential'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'host', name='uq_cde_bi_git_credential'),
        db.CheckConstraint("kind IN ('token', 'password')", name='ck_cde_bi_git_credential_kind'),
    )
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    host = db.Column(db.String(255), nullable=False)
    username = db.Column(db.String(256), nullable=False, default='')
    kind = db.Column(db.String(16), nullable=False, default='token')
    secret = db.Column(PgAdminDbBinaryString(), nullable=False)
    created_at = db.Column(db.DateTime(), nullable=False)
    updated_at = db.Column(db.DateTime(), nullable=False)
