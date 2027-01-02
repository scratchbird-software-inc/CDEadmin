# Contributing to ScratchBird Studio

Thank you for your interest in contributing to ScratchBird Studio.

ScratchBird Studio is developed in the open, and it is early: it is an alpha, it changes
every day, and it promises nothing yet.

**How it is made.** ScratchBird Studio is built with heavy AI assistance under human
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

Send defects to this project's own issue list, not to the pgAdmin Development Team.
For a security problem, read SECURITY.md first.

## Testing and translations

You do not have to write code to help.

- **Try it.** Build the demo as [the getting started page](https://scratchbird-software-inc.github.io/ScratchBird-Studio/start.html)
  describes, do something you would do at work, and open an
  [issue](https://github.com/scratchbird-software-inc/ScratchBird-Studio/issues) for what confused you, broke or is missing. Say which
  database and which system you used.
- **Correct a translation.** All translations were made by AI, and no person has checked them. The easiest
  way is an issue that names the language and the page or screen, the sentence as it is, and the sentence as it should be.
- **Or change it yourself.** The website has one file for each language in `tools/website/languages/`. Each line
  there holds the English sentence and its translation; keep the tags such as `<a1>` and run
  `python3 tools/website/build.py` afterwards. [docs/LANGUAGES.md](docs/LANGUAGES.md) says where the texts of the program are.

## Rules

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
- Text that people read says ScratchBird Studio in full; `SBStudio` is for
  technical names. Existing identifiers that begin with
  `pgadmin`, `cdeadmin` or `scratchrobin` stay until they are renamed by plan.

Development reports, workplans and test evidence stay outside this repository.
Product code and documentation belong in it. ScratchBird source/specifications and donor-engine
source trees are read-only research inputs.

---
*Documentation last reviewed: 31 December 2026, for Alpha 0.4 (in preparation, not yet released). The contribution and AI-disclosure policy was set by the owner that day; the rules list below was checked for release-status wording only.*
