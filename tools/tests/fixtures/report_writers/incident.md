> **Classification: Internal**

# Incident report INC-14

*Template: Incident report v4 · Generated: 2026-12-03 09:40 · Data as of: 2026-12-03 09:30 · Author: J. Okafor*

- [Summary](#summary)
  - [Timeline](#timeline)
- [Impact](#impact)
- [Root cause](#root-cause)
- [Evidence](#evidence)
- [Sign-off](#sign-off)

## Summary

On **2 Dec** the `nightly-backup` service on db-host-3 failed; it was *resolved* after 4 h.

### Timeline

*What Studio saw*

| Time | Event | Source |
| ---: | --- | --- |
| 02:00 | Backup started | Job run |
| 02:41 | Backup failed \| disk full | Alert |

## Impact

> **To be written:** Who or what was affected, and for how long?

## Root cause

The /data volume filled.

> *No access to this data*

## Evidence

![Rack R12 front](image-1.png)

*Rack R12*

> **Chart unavailable:** The display is not available  
> *Backup duration*

<!-- page break -->

## Sign-off

| Order | Approver | Role | Decision | When | Version | Note |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | A. Chen | DBA lead | Approved | 2026-12-03 10:02 | 4 |  |
| 2 | M. Diaz | Head of IT | Waiting |  |  |  |

---

*Template: Incident report v4 · Generated: 2026-12-03 09:40 · Data as of: 2026-12-03 09:30 · Author: J. Okafor*  
**Classification: Internal**
