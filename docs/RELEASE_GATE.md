# The release gate for Alpha 0.4

*Documentation last reviewed: 1 January 2027. The list below is a draft, and the proposal in section 3 waits for the owner.*

Alpha 0.4 is released when it passes the gate: a list of conditions. This document says how the list is kept and what we propose to change. The conditions themselves, and how far each one is, are on [the release gate page](https://scratchbird-software-inc.github.io/ScratchBird-Studio/status/release-gate.html) of the status report.

## 1. Where it is kept

* `tools/status_report/release_gate.json` holds the conditions in plain words, their state, what is known now, who acts, and the files that show it. Numbers such as the count of serious faults are not typed there. The report counts them.
* The conditions come from section 7 of `docs/ALPHA04_WORK_ORDER.md`, with the same numbers.
* Only the owner changes what a condition requires. A state goes to `met` only with evidence that another person can look at.

## 2. What makes the present list hard to pass

Condition 1 asks every module to pass its whole list. The status report shows that the modules are far from that, and the same list asks for seven days of running, every platform and every language. Taken as written, the gate describes a finished product. An alpha is meant to be tried while it is unfinished, if it is safe to try and says what does not work.

## 3. Proposal (waits for the owner)

Split the list. The first part must be true before anyone is invited to try Studio. The second part moves to the beta.

### Before the first alpha

| No. | Condition | Change proposed |
| ---: | --- | --- |
| 1, 2 | Modules | Replace "every module passes its list" with a short list of whole tasks that work on all six databases and that a person has tried: connect, browse, edit a row, run a query, export, back up, restore. Parts that are not ready are marked in the program or hidden. |
| new | No silent damage | No open fault that loses or changes data without saying so, or that reports success when something failed. |
| 5 | Security | The known faults are repaired or the part that has them is switched off. There is a private way to report a fault. |
| 7 | Studio's own data | An upgrade, a backup and a restore of Studio's own data are tried on a whole installation. |
| 8 | Licences | The five programs that use the notation project's GPL library are replaced, and the copy of it is left out of the release. |
| 12, 14 | Installing | One installer for Linux that brings everything the six databases need. |
| 3, 9, 11, 13, 15 | Honesty | As they are. |

### Moved to the beta

| No. | Condition | Why it can wait |
| ---: | --- | --- |
| 1 | Every module complete | The status report says how far each one is. |
| 4 | Seven days without stopping | It matters when people leave Studio running to watch their systems. A run of one day is enough for an alpha. |
| 6 | Every text translated and checked | New text appears in English until it is translated. The program says that AI made the translations. |
| 10, 14 | Windows and macOS | Each follows when the people who work on it have tested it. |

### Decisions needed

1. Is the split accepted, and is anything in the wrong half?
2. Which whole tasks must work on all six databases?
3. May a release leave out the modules that are least finished, or must it show them marked as unfinished?
