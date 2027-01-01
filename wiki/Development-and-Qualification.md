# Development and qualification

This page is for people who work on ScratchBird Studio (Studio for short). Start
with the [development and demo guide](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/tools/development/README.md)
and the [contribution guide](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/CONTRIBUTING.md).
Studio is a Python/Flask application with a React client and an Electron desktop
runtime. The code of each database adapter owns that database's exact dialect
and capabilities; shared controls must not flatten the differences.

## What counts as proof

[How the status is counted](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/STATUS_REPORT.md)
defines the stages used in the README and these pages. The [implementation status](https://scratchbird-software-inc.github.io/ScratchBird-Studio/status/)
separates source that is present, local tests and release approval. A passing
unit test, or an activation gate in an adapter's manifest, proves only what it
covers. It does not replace trying the feature in a browser, with a real driver,
with failures, and on each platform. Record the exact revisions of the source,
the notation and the native runtime with the test logs, outside this
repository.

Faults go in [the list of findings](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/ALPHA400_FINDINGS.md),
except security faults: read [SECURITY.md](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/SECURITY.md) for those.

## The notation snapshot

Diagrams use **ScratchBird Notation (SBN, formerly DDN)**, a separate project.
The notation's files now end in `.sbnd` (diagrams), `.sbna` (animation) and `.sbnn` (notes).
Studio writes these, and still opens designs saved in the earlier form, `.ddn`. The format is described on
[the notation's website](https://scratchbird-software-inc.github.io/ScratchBird-Notation/), and its source is in
[the notation project](https://github.com/scratchbird-software-inc/ScratchBird-Notation). The commands keep the old name. Before a build
or test that is meant to validate a commit, follow `AGENTS.md`: look at the
notation project's revision and public API, refresh the copy that Studio uses,
then test that same copy.

- On Linux, run `bash tools/development/dev.sh ddn`. The `frontend` stage runs it
  first.
- On Windows and macOS, the stages of `native.py` refresh it.
- If you call webpack, pytest or Jest directly, run
  `bash tools/development/dev.sh ddn` (or `tools/refresh_ddn.py`) first.

Do not edit the notation project's own checkout. Keep generated builds, raw logs
and test fixtures out of source control.

## Documentation, website and wiki

The website is built from the files in `website/`, detailed documents are in
`docs/`, and the wiki pages are in `wiki/`. The GitHub wiki has a separate
repository. `tools/publish_website.sh` publishes `website/` to the root of the
`gh-pages` branch, which GitHub Pages serves. Documentation must not describe
unfinished or uncommitted features as working.

---
*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
