"""Bounded engine-independent SBN source conversion; never executes native SQL."""
from . import ddn_source as ddn
from . import sbn_facts
from .sbn_format import upgrade_workspace
import threading

_SLOTS = threading.BoundedSemaphore(2)


def merge_design(request):
    if not isinstance(request, dict) or set(request) != {'baseline', 'draft', 'incoming'}:
        raise ValueError('Original, authored and incoming SBN workspaces are required')
    try:
        request = {name: upgrade_workspace(value) for name, value in request.items()}
        for value in request.values():
            ddn.validate_workspace(value)
    except (UnicodeError, TypeError, RecursionError) as error:
        raise ValueError('Invalid SBN source encoding') from error
    if not _SLOTS.acquire(timeout=1):
        raise ValueError('Design conversion is busy; retry shortly')
    try:
        snapshot = sbn_facts.merge(request['baseline'], request['draft'], request['incoming'])
        ddn.validate_workspace(snapshot)
        return snapshot
    except sbn_facts.TooLong as error:
        raise ValueError('Design conversion unavailable: reading it takes too long; the authored draft is unchanged') from error
    except sbn_facts.Refused as error:
        raise ValueError(str(error)[:2048]) from None
    except (UnicodeError, TypeError, KeyError, RecursionError) as error:
        raise ValueError('Design conversion failed; the authored draft is unchanged') from error
    finally:
        _SLOTS.release()
