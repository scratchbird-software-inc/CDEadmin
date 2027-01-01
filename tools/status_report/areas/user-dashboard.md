# User Dashboard: work areas added by hand

## <a id="user-dashboard-colours-fonts-and-layout"></a>Colours, fonts and layout

How the program looks for one person: themes, fonts, sizes and accessibility.

List from: the appearance pages of the Settings window and the written appearance settings (docs/en_US/appearance_settings.rst).

### Dialogs opened from here

* **Colour themes** (Settings page; existing; -.). Fields: Choose a built-in theme; Make a theme of your own; Change or delete your own theme; Choose which themes the top bar offers. Buttons: Cancel.
* **Fonts and text size** (Settings page; existing; -.). Fields: Interface font; Code and grid font; Diagram font; Text sizes; Joined code characters; Preview of the choice. Buttons: Cancel, Reset.
* **Window layout** (Settings page; existing; -.). Fields: Size of each part of the window; Space between panels; Which drawers start open and how wide; Tabbed icon bar on or off; Tree lines and spacing; Form reference numbers. Buttons: Cancel, Reset drawer sizes.
* **Accessibility and presets** (Settings page; existing; -.). Fields: Open it from the menu or the command palette; Ready-made profiles; Named presets of your own; Share presets as a file; Compact or roomy spacing; Less movement; Emergency high-contrast mode. Buttons: Cancel.

## <a id="user-dashboard-menus-icon-bars-and-actions"></a>Menus, icon bars and actions

Changing the menus, the tabbed icon bars, the icons and the keys.

List from: the Menus and Toolbars and Keyboard Shortcuts pages of the Settings window and the written interface designer (docs/en_US/interface_designer.rst).

### Dialogs opened from here

* **Main menus** (Settings page; existing; -.). Fields: Rename, move or hide a menu; Add a menu of your own; Place and remove actions. Buttons: Cancel.
* **Application menus** (Settings page; existing; -.). Fields: Title and position; Place and remove actions. Buttons: Cancel.
* **Icon bars** (Settings page; existing; -.). Fields: Quick-access strip; Names and icons of the shared sections; Buttons on the bar of a module; Tabs and groups on the bar of a module. Buttons: Cancel, Reset to the standard bar.
* **Look of the icon bars** (Settings page; existing; -.). Fields: Sizes and spacing; Which parts are shown; Colours of the bars. Buttons: Cancel, Reset.
* **Actions and icons** (Settings page; existing; -.). Fields: Find an action; Change its words and hint; Change its icon; Switch it off or hide it; Change what it runs; Put one action back. Buttons: Cancel.
* **Keyboard shortcuts** (Settings page; existing; -.). Fields: Change a key; Remove a key; Give a key to any command; Refuse a key already in use; Keep the keys with the account. Buttons: Cancel, Reset all.
* **Interface profiles** (Settings page; planned; -.). Fields: Save the whole arrangement as a profile; Export a profile; Import a profile. Buttons: Cancel.

## <a id="user-dashboard-preferences-and-access"></a>Preferences and access

Settings for engines, queries and designers, and who may use which module.

List from: the remaining pages of the Settings window.

### Dialogs opened from here

* **Database engines** (Settings page; existing; -.). Fields: Switch an engine on or off; Quick choices for several engines; Find an engine; Folders of client programs. Buttons: Cancel.
* **Queries** (Settings page; existing; -.). Fields: How many rows to fetch; Commit automatically in new editors; Separator for copying and CSV; Ask before a destructive change; Starting text of a new SQL script. Buttons: Cancel.
* **Designers** (Settings page; existing; -.). Fields: Notation version; Require a Git review before a design is accepted. Buttons: Cancel.
* **Modules for everyone** (Settings page; existing; -.). Fields: Switch a module on or off for the installation; Lock the session after a time without use. Buttons: Cancel.
* **People** (Settings page; existing; -.). Fields: Add or change a person; Groups of a person; Modules a person may use; Switch off or lock an account; Remove a person. Buttons: Cancel.
* **Groups** (Settings page; existing; -.). Fields: Add or remove a group; Modules a group may use; Permissions of a group. Buttons: Cancel.
* **Settings window** (Settings page; existing; -.). Fields: Search the settings; Apply without closing; Cancel leaves everything as it was. Buttons: Cancel.

## <a id="user-dashboard-ai-assistant"></a>AI assistant

Asking an AI model for help, and reviewing what it proposes before anything runs.

List from: the written AI interface specification kept with the code (28 screens and 25 forms) and the design for AI in the SQL Editor (docs/AI_SQL_EDITOR_HANDOFF_DESIGN.md).

### Tabbed icon bar

**Work**

* Session: New session, Ask, Stop
* Context: Add context, Remove context, Set what the model may see
* Plan: Create a plan, Check the plan, Approve, Reject, Run the plan
* Query: Explain the query, Run a reading query, Run a changing query, Ask for a revision
* Runs: Start a bounded run, Follow runs, Cancel a run

**History**

* Sessions: Reopen a session, Archive a session
* Records: Search the audit log, Export the audit log, Usage and cost

### Dialogs opened from here

* **Ask AI in the SQL Editor** (Panel; existing; -.). Fields: Choose what is shared; Ask and read the answer; Ask a further question; Put the answer in the editor; Stop an answer; Choose the model. Buttons: Close.
* **Confirm a high-risk action** (Confirmation; planned; -.). Fields: What will be changed and by whom; Confirm by typing. Buttons: Cancel, Confirm.

## <a id="user-dashboard-ai-administration"></a>AI administration

Setting up models, connections and the rules an AI must follow.

List from: the written AI interface specification kept with the code. Outside tool servers (MCP) are deferred by the owner and access to the ScratchBird Engine waits for the ScratchBird Engine, so neither is counted.

### Tabbed icon bar

**Profiles**

* Models: Add a model, Test a model, Change a model, Switch off a model
* Agents: Add an agent profile, Change an agent profile, Copy an agent profile, Switch off an agent profile
* Limits of an agent: Instructions, Identity, What it may reach

**Connections**

* Databases: Add an AI connection, Test the connection, Refresh what it can do, Switch off the connection, Query rules
* Studio tools: See the tools an AI may use, Propose a command, Connection health

**Rules**

* Policies: Tool policy, Data exposure, Approval rules, Budgets, How long records are kept
* Sensitive data: Mark a sensitive column, Remove a mark
* Search index: Refresh the index
* Emergency: Stop AI changes, Stop AI, Withdraw approvals

### Dialogs opened from here

* **AI settings** (Settings page; existing; -.). Fields: Switch AI on or off; Model address. Buttons: Cancel.

## <a id="user-dashboard-window-search-and-help"></a>Window, search and help

The window every module shares: opening modules, tabs, panels, search, language and help.

List from: the written behaviour of the main window (docs/en_US/project_shell_behaviour.rst), the program's own menus and the shared table of keys.

### Tabbed icon bar

**Window**

* Open: A module from the side bar, A module from the menu, The tools of a module from the menu, The data sources
* Tabs: Go to an open tab, Change the order of the tabs, Rename a tab, Give a tab its own window, Bring a window back as a tab, Close a tab
* Panels: Show or hide the left drawer, Show or hide the right drawer, Change the width of a drawer, Show or hide the icon bar, Show or hide the status line
* Status: Say when work in another tab has finished, Go to the tab that finished
* Language: Choose the language

**Find**

* Command palette: Find and run a command, Find an open tab, Find a settings page, Find project items and recent work
* Quick search: Find a menu command, Find a help article
* Keys: Open a menu with a key, Move between tabs with a key, Go to the object tree with a key

### Dialogs opened from here

* **SQL reference** (Information; existing; -.). Fields: Names of the statements; Syntax and notes. Buttons: Close.
* **Database engine reference** (Information; existing; -.). Fields: What each engine supports. Buttons: Close.
* **Glossary of terms** (Information; existing; -.). Fields: The terms; Their meaning. Buttons: Close.
* **Help** (Information; existing; -.). Fields: Open the documentation. Buttons: Close.
* **About** (Information; existing; -.). Fields: Version and build. Buttons: Close.

## <a id="user-dashboard-sign-in-and-accounts"></a>Sign-in and accounts

Signing in and out, locking the window, passwords, two-step sign-in and accounts.

List from: the written pages on signing in, two-step sign-in, the master password and user management (docs/en_US/login.rst, mfa.rst, master_password.rst, user_management.rst) and the sign-in pages of the program.

### Dialogs opened from here

* **Sign in** (Page; existing; -.). Fields: Name, password and database key; Set up the first account; Show what was typed; Choose the language. Buttons: Sign in.
* **Sign in on the desktop** (Page; existing; -.). Fields: Name, password and database key. Buttons: Quit.
* **Outside sign-in services** (Page; existing; -.). Fields: A web identity service (OAuth 2); A company directory (LDAP); Kerberos; The sign-in of the web server. Buttons: Cancel.
* **Two-step check** (Page; existing; -.). Fields: A code from an authenticator app; A code by email; Send the code again. Buttons: Cancel.
* **Two-step setup** (Page; existing; -.). Fields: Add an authenticator app; Add an email address; Remove a method. Buttons: Cancel.
* **Forgotten password** (Page; existing; -.). Fields: Ask for a reset by email; Choose a new password. Buttons: Cancel.
* **Change password** (Simple input; existing; -.). Fields: Old and new password. Buttons: Cancel, Save.
* **Session** (Confirmation; existing; -.). Fields: Rest on the dashboard; Lock the window; Sign out. Buttons: Cancel.
* **Unlock** (Simple input; existing; -.). Fields: Unlock with the password; Sign out instead. Buttons: Cancel.
* **Saved passwords** (Simple input; existing; -.). Fields: Protect saved server passwords; Set a master password; Reset it and forget saved passwords. Buttons: Cancel.
* **User management** (Panel; existing; -.). Fields: Choose how a person signs in; Let a locked person in again; Make a role with its own permissions; Give shared servers a new owner. Buttons: Close.

## <a id="user-dashboard-background-jobs-and-files"></a>Background jobs and files

Long jobs that run beside the work, files kept on the server, server lists, cloud databases and the desktop program.

List from: the written pages on processes, the storage manager, import and export of servers, cloud deployment and the desktop program (docs/en_US), and the program's own commands.

### Tabbed icon bar

**Desktop program**

* Window: Start the program with its own server, Keep the size and place of the window, Bring the running program forward, Reload the window

### Dialogs opened from here

* **Job notice** (Notice; existing; -.). Fields: Say when a job starts and ends. Buttons: Close.
* **Processes** (Panel; existing; -.). Fields: See running and finished jobs; Open the list at any time; Remove finished jobs. Buttons: Close.
* **Job details** (Panel; existing; -.). Fields: Follow the output; Stop a job; Open the folder of the file it made. Buttons: Close.
* **Storage manager** (Panel; existing; -.). Fields: Open it at any time; Find a file or folder; Upload; Download; Make a folder; Rename; Delete; Use shared storage. Buttons: Close.
* **Choose a file** (Simple input; existing; -.). Fields: Pick a file for a form; Name a file to save. Buttons: Cancel.
* **Import or export servers** (Wizard; existing; -.). Fields: Export chosen servers to a file; Import chosen servers from a file; Replace the servers that are there. Buttons: Cancel.
* **Deploy a cloud database** (Wizard; existing; -.). Fields: On Amazon RDS; On Azure; On Google Cloud; Follow it and add the new server. Buttons: Cancel.
* **Desktop settings** (Simple input; existing; -.). Fields: Port and waiting time; Open the documentation in the browser. Buttons: Cancel, Save.
* **Program log** (Information; existing; -.). Fields: Read the log of the desktop program. Buttons: Close.
* **Program update** (Simple input; existing; -.). Fields: Look for a new version; Download and install it. Buttons: Cancel.
