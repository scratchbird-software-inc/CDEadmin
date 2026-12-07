##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Analytics Settings (docs/ANALYTICS_MODULE.md AN-ADM-01, AN-ADM-02): what the administrator has configured for Analytics and what that allows.

The ``CDEADMIN_BI_*`` keys are the administrator's, set in the server configuration or the environment; this lists them with what each
does and what it is now, so a person can see why a control is off. It changes nothing, and it **never shows a secret or a list of
hosts and recipients**: a secret is "set" or "not set", a list or a map is a count.
"""

from __future__ import annotations

import os
from typing import Any, Mapping

from .monitor import DEFAULT_RESULT_BYTES

RESULT_ALLOWANCE_KEY = 'CDEADMIN_BI_RESULT_ALLOWANCE_BYTES'

# (group, key, default shown when unset, what it does, kind) - kind: flag, number, list, secret, text
KEYS = (
    ('Storage and refresh', 'CDEADMIN_BI_LOCAL_PATH', 'beside the configuration store', 'Where the local Analytics database (caches and local tables) is kept.', 'text'),
    ('Storage and refresh', 'CDEADMIN_BI_REFRESH_SCHEDULER', 'on', 'Whether cached datasources refresh on their interval and schedule while the application is open.', 'flag'),
    ('Storage and refresh', 'CDEADMIN_BI_NO_SCHEDULER', 'not set', 'When set in the environment, the refresh scheduler is not started.', 'flag'),
    ('Storage and refresh', RESULT_ALLOWANCE_KEY, '268435456 (256 MiB)', 'The result allowance each person is shown the use of; it is not enforced yet.', 'number'),
    ('Delivery', 'CDEADMIN_BI_ALERT_MIN_INTERVAL_SECONDS', 'built-in minimum', 'The shortest time between two runs of one alert or subscription.', 'number'),
    ('Delivery', 'CDEADMIN_BI_ALERT_MAX_PER_USER', 'built-in limit', 'How many alerts and subscriptions one person may keep.', 'number'),
    ('Delivery', 'CDEADMIN_BI_ALERT_MESSAGE_ROWS', 'built-in limit', 'How many rows an alert message may carry.', 'number'),
    ('Delivery', 'CDEADMIN_BI_EXTERNAL_RECIPIENTS', 'none', 'The external recipients an alert or subscription may send to.', 'list'),
    ('Delivery', 'CDEADMIN_BI_WEBHOOK_HOSTS', 'none', 'The hosts a webhook channel may call.', 'list'),
    ('Delivery', 'CDEADMIN_BI_WEBHOOK_TIMEOUT', '5', 'Seconds a webhook call may take.', 'number'),
    ('Embeds', 'CDEADMIN_BI_EMBED_ENABLED', 'off', 'Whether signed embeds can be switched on at all.', 'flag'),
    ('Embeds', 'CDEADMIN_BI_EMBED_ALLOW_DOWNLOADS', 'off', 'Whether an embed may offer a download.', 'flag'),
    ('Embeds', 'CDEADMIN_BI_EMBED_ALLOW_RAW_SQL', 'off', 'Whether an embed may carry raw SQL.', 'flag'),
    ('Embeds', 'CDEADMIN_BI_EMBED_MAX_TOKEN_LIFETIME', 'built-in limit', 'The longest life of an embed token.', 'number'),
    ('Embeds', 'CDEADMIN_BI_EMBED_CLOCK_SKEW', 'built-in limit', 'The clock difference an embed token tolerates.', 'number'),
    ('Embeds', 'CDEADMIN_BI_EMBED_MAX_ROWS', 'built-in limit', 'The most rows an embed returns.', 'number'),
    ('Embeds', 'CDEADMIN_BI_EMBED_MAX_PAGE_SIZE', 'built-in limit', 'The largest page an embed returns.', 'number'),
    ('Embeds', 'CDEADMIN_BI_EMBED_MAX_PER_USER', 'built-in limit', 'How many embeds one person may keep.', 'number'),
    ('Embeds', 'CDEADMIN_BI_EMBED_RATE', 'built-in limit', 'Requests per period for one embed.', 'text'),
    ('Embeds', 'CDEADMIN_BI_EMBED_IP_RATE', 'built-in limit', 'Requests per period from one address.', 'text'),
    ('Dashboard server', 'CDEADMIN_BI_DASHBOARD_SERVER_ENABLED', 'off', 'Whether dashboards can be published to remote devices.', 'flag'),
    ('Dashboard server', 'CDEADMIN_BI_DASHBOARD_SERVER_MAX_DEVICES', 'built-in limit', 'How many devices one publication may have.', 'number'),
    ('Dashboard server', 'CDEADMIN_BI_DASHBOARD_SERVER_MAX_DEVICE_DAYS', 'built-in limit', 'The longest life of a device token, in days.', 'number'),
    ('Dashboard server', 'CDEADMIN_BI_DASHBOARD_SERVER_IP_RATE', 'built-in limit', 'Requests per period from one address.', 'text'),
    ('Dashboard server', 'CDEADMIN_BI_DASHBOARD_SERVER_DEVICE_RATE', 'built-in limit', 'Requests per period from one device.', 'text'),
    ('Dashboard server', 'CDEADMIN_BI_DEVICE_SECRET', 'not set', 'The key that signs device tokens.', 'secret'),
    ('AI drafting', 'CDEADMIN_BI_AI_ENABLED', 'off', 'Whether AI drafting of displays is available.', 'flag'),
    ('AI drafting', 'CDEADMIN_BI_AI_HOSTS', 'none', 'The hosts an AI provider record may use besides the built-in ones.', 'list'),
    ('AI drafting', 'CDEADMIN_BI_AI_RATE', 'built-in limit', 'Drafts per period.', 'text'),
)


def _effective(config: Mapping[str, Any], key: str) -> Any:
    if key in config and config[key] is not None:
        return config[key]
    return os.environ.get(key)


def _show(value: Any, kind: str, default: str) -> tuple[str, str]:
    """The text shown for a value and where it came from: ``configured`` or ``default``."""
    if value is None or value == '' or value == {} or value == []:
        return default, 'default'
    if kind == 'secret':
        return 'set', 'configured'
    if kind == 'list':
        return '%d entr%s' % (len(value), 'y' if len(value) == 1 else 'ies') if hasattr(value, '__len__') and not isinstance(value, str) else 'set', 'configured'
    if kind == 'flag':
        return ('on' if str(value).strip().lower() in ('1', 'true', 'yes', 'on') or value is True else 'off'), 'configured'
    if isinstance(value, (tuple, list)):
        return ', '.join(str(v) for v in value), 'configured'
    return str(value)[:200], 'configured'


def describe(config: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every key with its group, meaning and effective value."""
    out = []
    for group, key, default, meaning, kind in KEYS:
        shown, source = _show(_effective(config, key), kind, default)
        out.append({'group': group, 'key': key, 'meaning': meaning, 'value': shown, 'source': source})
    return out


def result_allowance(config: Mapping[str, Any]) -> int:
    """The result allowance in bytes: the configured value when it is a positive whole number, else 256 MiB."""
    value = _effective(config, RESULT_ALLOWANCE_KEY)
    try:
        number = int(value)
    except (TypeError, ValueError):
        return DEFAULT_RESULT_BYTES
    return number if number > 0 else DEFAULT_RESULT_BYTES
