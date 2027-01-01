# Outward-effect register (foundation F13)

**Status: working register, 3 December 2026. Compiled from the specifications; the defaults in the last column are what each specification already says, and rows marked *not stated* need a decision.**

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). New document, written that day from the specifications named in each row.*

**The rule** (`docs/ALPHA04_WORK_ORDER.md` F13 and risk 10, and `AGENTS.md`): every feature that **sends something out of Studio or listens for something coming in** is **off until an administrator or the owner of the feature switches it on, and every switch is logged**. Generating is not sending. An agent (an AI helper) can never approve an outward effect. Approving a design, a job or a report switches on nothing outward by itself.

**What this register is for.** One list for the security review in Wave 5, and one place to check that no feature was left out. Each row names the feature, what leaves or arrives, the stated default, who may enable it, and what must be logged.

## Rows

| ID | Module | Feature | What leaves or arrives | Default (as specified) | Who enables | Logged | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OE-01 | Health Reporter | **Command execution** (plugins, notification commands, event handlers) | Studio runs a program on the machine | **Off** until an administrator enables it; runs only from configured plugin folders, as the Studio user, macro values escaped | Administrator | Every run | HR-D9 |
| OE-02 | Health Reporter | **Event handlers** | A command run on a state change | **Off**; needs execution on, the handler switch on, and an administrator-approved command version | Administrator | Every run and every approval | HR-NAG-EVT-01, HR-D18 |
| OE-03 | Health Reporter | **Notifications that leave the machine** (e-mail, command delivery) | Messages to people or systems | Follows the reviewed, switched-on rule; the built-in tray and in-app notification are local | Administrator | Each notice sent | HR principle 8 |
| OE-04 | Health Reporter | **Passive results listener** | A network port on the Studio machine accepts results from other systems | **Off by default**; a token per sender; encryption required | Administrator | Each result and refusal | HR-D14, HR-D23 |
| OE-05 | Health Reporter | **Obsessive-compulsive processing** | Hands every result to a command | **Off by default** | Administrator | Each hand-off | HR-NAG-CHK-09 |
| OE-06 | Health Reporter | **Export to Nagios format** | A file leaves Studio | A person action, not automatic; Studio-only items are not exported | The person exporting | The export | HR-D22 |
| OE-07 | Reporting | **Sending a report** (e-mail, folder) | The report content to recipients | **Off**; sending is a separate reviewed act with its own permission; only approved recipients | Administrator enables delivery; a person with `report.send` sends | Each send, blocked send and outcome | RP-D6, RP-D7, RP-D8 |
| OE-08 | Reporting | **Automatic sending** (schedules, triggers, send after sign-off) | Reports sent without a person pressing Send | **Off**; scheduled and event runs make drafts only; needs the template marked, an administrator's switch and the sign-off | Administrator | Each automatic send | RP-D14, REPORTING section 9 |
| OE-09 | Reporting | **Folder delivery** | A file written to a folder | Off with delivery; path owner, naming and overwrite rule **not stated** | Administrator | Each file written | RP-D6 |
| OE-10 | Analytics | **Alerts and subscriptions** | Messages from jobs and dashboards | **Off** until switched on and reviewed; approving a job switches on none | A human reviewer (never an agent) | Each switch and delivery | AN-DLV-13 |
| OE-11 | Analytics | **Signed embeds** | A page served to other sites | **Off by default**; token-signed, origin allow-list | A human reviewer | Each embed and use | AN-DLV-08, AN-DLV-13 |
| OE-12 | Analytics | **Publication and the dashboard server** | A display-only dashboard served to remote devices | **Off**; runs under an explicit publishing identity; device tokens | A human reviewer | Each publication | AN-DLV-13 |
| OE-13 | Analytics | **Public link** | An open link to a dashboard | **Not offered in the alpha** (AD-5) | Not applicable | Not applicable | AN-DLV-11 |
| OE-14 | Analytics | **AI drafting** (bring your own key) | Text sent to an outside AI service | Optional; produces only a draft for a person to review; agents never accept or publish | The user, with their own key | Each request (**not stated**) | `AGENTS.md` (BI decisions, 2026-11-10) |
| OE-15 | Cubes | **Query endpoint** (REST and XMLA) | Other tools query Studio over the network | **Switched off by default**, enabled by an administrator; same compiler and security as the app | Administrator | Each query and refusal | CB-END, CB-D7 |
| OE-16 | Cubes | **Read a definition from a running Analysis Services server** | Studio connects out over XMLA (read only) | Not stated; a person action | The person | The connection | CB-IMP-06 |
| OE-17 | Project Manager | **Tracker connections** (Jira first) | Studio reads from the tracker; no write back in 0.4 | A person connects with a token or OAuth, stored encrypted; read and link only | The person with the tracker credential permission | Each connection | PM-D3, PM section 6 (tracker provider model) |
| OE-18 | Project Manager | **Sending an incident report** | As OE-07 | As OE-07 | As OE-07 | As OE-07 | PM-REP |
| OE-19 | Data Developer | **Git push and pull to a remote** | Project files leave Studio | A person action; credentials in the encrypted store, never in the repository; hosting-service integrations are not offered | The person with the remote credential | Each push and pull | DD-GIT-07, DD-D6 |
| OE-20 | Data Developer | **Scheduled ETL runs** | Data moves between databases while Studio is locked or minimised | Runs on its schedule using delegated credentials, never an interactive session; the schedule itself is a person's choice (**off until scheduled**) | The person who owns the pipeline | Each run | DD-ETL |
| OE-21 | Data Developer | **Change capture flows and replication** | Data written to another database or sink | A person starts them; sink choice and credentials **not stated** | The person | Each flow state change | DD-CDC, DD-REP |
| OE-22 | Data Developer | **Production deploy** | Changes applied to a production database | Never automatic: the target's name typed, destructive steps acknowledged, an outside-window reason recorded | The person deploying | The receipt | DD-D13, DD-D14 |
| OE-23 | Data & Engine Manager | **Background collection** (database dashboards) | Dedicated collector connections to databases while the viewer is closed | Runs under policy, independent of a viewer; viewers are display-only | The policy owner | Collector runs | `AGENTS.md` dashboard direction |
| OE-24 | User dashboard | **Desktop and tray notifications** | Local notices on the user's desktop | Local to the machine; **quiet hours off by default**; a critical item always notifies; text follows the locked setting | The user | Not outward | UD section 6 |
| OE-25 | User dashboard | **Master registration** | This Studio reports status to an organisation master | **Off**: an administrator registers explicitly; until then the Organisation tile says "No master registered" | Administrator | Registration and each upload | UD section 7 |
| OE-26 | Attachments | **Sending, exporting or reporting with an attachment** | A file leaves Studio | **Never automatic**; a separate, chosen step; sensitive attachments left out unless chosen | The person | The send or export | AT-D3, AT-10 |
| OE-27 | Attachments | **Link checking** | Studio fetches a web address | Only on request; a link is shown as *not checked* | The person | The check | AT-05 |
| OE-28 | ScratchBird Engine | **Every ScratchBird server option** | Studio talks to a ScratchBird server | **Off by default**; Studio works with no ScratchBird present | The person | Each connection | SB-REQ-16 |

## Gaps found while compiling

1. **No common switch store.** The specifications say "off until enabled and logged" but name no single place where an administrator sees every switch and its state. Proposed: one **Outward effects** page in Settings listing OE-01 to OE-28 with state, who enabled it, and when.
2. **No common log format.** Each module says "logged" but the entry (who, what, when, result, no content) is not defined; the activity journal (F4) is the natural home.
3. **Not stated for six rows:** OE-09 (folder delivery details), OE-14 (AI request logging), OE-16, OE-17's permission name, OE-21 (sinks and credentials), OE-20's off-until-scheduled wording.
4. **Local versus outward.** Tray notifications (OE-24) and background collection (OE-23) are local; they are listed so the review sees them and can confirm.
5. **Who may enable** uses "administrator" throughout, but the product is single-user in 0.4 (PM-D6): the single user is the administrator, and a second person's approval cannot be required until shared use arrives. The wording of OE-02 ("an administrator approves") needs the same reading.
