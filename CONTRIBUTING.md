# Contributing to ScratchRobin CDE Admin

Thank you for your interest in contributing to CDEadmin.

ScratchRobin is developed in the open, and it is early: it is an alpha, it changes
every day, and it promises nothing yet.

**How it is made.** ScratchRobin is built with heavy AI assistance under human
direction and review. We are moving to a process in which several AI models write
changes and independently review each other's work, and a person reviews and merges
every change. We say so plainly because you should know how software you are
adopting is made.

**Outside contributions are welcome,** under the PostgreSQL Licence. They go through
the same review as everything else: independent review, then a human merge. When you
contribute you confirm that the work is yours to give under that licence, and you say
where any part of it came from, including any AI assistance and anything derived from
another project. We do not accept code or text copied from projects whose licences are
not compatible, or from private or confidential specifications.

Defects and security reports must be sent to CDEadmin's own project channels, not to
the pgAdmin Development Team (security reports: see SECURITY.md).

Current work must follow these rules:

- Provider code describes only behavior supported by the exact engine.
- The target is full replacement of each engine's management console. An
  engine's unique features are required coverage, not optional exceptions to
  a common feature set. Catalog completeness alone does not prove this.
- Shared UI components may provide layout but may not invent shared engine
  semantics or silently substitute PostgreSQL behavior.
- Reuse functional forms when their provider contracts allow it. Hide fields
  and actions that do not apply to the selected engine, version, edition or
  attachment mode. A missing implementation is an open coverage obligation,
  not evidence that the native engine lacks the feature.
- Backend contributors own functional forms and native workflows, including
  validation, permissions, execution and outcome handling. The human-interface
  team owns visual refinement; that handoff must not leave functionality
  unimplemented.
- A supported mutation needs a provider-owned form, validation, preview,
  execution path, live evidence and browser review.
- Secrets must not appear in routes, logs, screenshots or retained evidence.
- Native transaction completion belongs to the provider session; common code
  must not replay mutations or infer commit success.
- Existing upstream copyright headers and the PostgreSQL Licence must remain.
- New project-owned names use ScratchRobin/CDEadmin naming unless an inherited
  compatibility interface requires otherwise.

Development reports, workplans and QA evidence belong under the external
``~/Sandbox/pgadmin4_work_area/`` workspace. Product code and documentation
belong in this repository. ScratchBird source/specifications and donor-engine
source trees are read-only research inputs.

---
*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). The contribution and AI-disclosure policy was set by the owner that day; the rules list below was checked for release-status wording only.*
