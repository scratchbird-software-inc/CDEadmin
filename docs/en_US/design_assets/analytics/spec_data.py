"""Data for the BI module specification: surfaces, TiB tabs/groups/controls, menus, drawers, status pills.

Icon values are tib slugs from the application's three-tone catalogue; a value starting 'NEW:' is a proposed icon
that is not in the catalogue and needs an approved, licensed addition before use (DN-24).
Control kinds: L large icon+label, S small icon button, SEG segmented, SPLIT split button, TOG toggle.
"""

def C(label, icon, kind='S', refs='', note=''):
    return dict(label=label, icon=icon, kind=kind, refs=refs, note=note)

SURFACES = {}

# ---------------------------------------------------------------- Library
SURFACES['library'] = dict(
    title='Library', code='LIB',
    purpose='Find, organise and open Analytics items: collections, questions, dashboards, models, metrics. The landing surface of the module.',
    areas='One display area: the item list (table or card presentation). A second stacked area may show the selected item\'s preview.',
    content=['Items (list)', 'Preview', 'Usage (where used)', 'Trash'],
    presentation=['Table', 'Cards'],
    tabs=[
        ('Library', [
            ('Create', [C('New', 'new', 'SPLIT', 'A03', 'Question, SQL query, Dashboard, Model, Metric, Collection'),
                        C('New collection', 'cat_create_object', 'S', 'B03')]),
            ('Open', [C('Open', 'open_sql', 'L', 'A06', 'opens the item in its surface'),
                      C('Open in new tab', 'new', 'S', 'A06')]),
            ('Organise', [C('Move to...', 'NEW:move_to', 'S', 'B06', 'FM03'),
                          C('Duplicate', 'record_duplicate', 'S', 'B06', 'FM04'),
                          C('Pin', 'NEW:pin', 'S', 'B05'),
                          C('Bookmark', 'bookmark', 'S', 'A05'),
                          C('Tags...', 'NEW:tag', 'S', 'B04', 'FM07')]),
            ('Trash', [C('Move to trash', 'record_delete', 'L', 'B07', 'FM05'),
                       C('Restore', 'record_revert', 'S', 'B07'),
                       C('Delete permanently', 'cat_drop_object', 'S', 'B07', 'typed confirmation')]),
            ('Exchange', [C('Import...', 'bi_import_bundle', 'L', 'B15', 'FM47: DDN, Superset ZIP, Metabase export'),
                          C('Export...', 'ddn_export', 'S', 'B15', 'FM48')]),
        ]),
        ('View', [
            ('Presentation', [C('Table', 'grid', 'SEG', 'B02'), C('Cards', 'mini_forms', 'SEG', 'B02')]),
            ('Find & Filter', [C('Search', 'quick_find', 'L', 'A02'),
                               C('Filters', 'filter_builder', 'S', 'A02', 'type, owner, tag, status, certified'),
                               C('Clear filters', 'clear_filters', 'S', 'A02'),
                               C('Sort', 'sort_local', 'S', 'B02')]),
            ('Show', [C('Properties', 'information', 'S', 'B12', 'toggles the inspector'),
                      C('Trash', 'record_delete', 'TOG', 'B07'),
                      C('Visible columns', 'visible_columns', 'S', 'B02')]),
        ]),
    ],
    status=['Analytics Library · Shared / Sales', '24 items · 3 selected', 'Sort: Last edited', 'Filter: Dashboards', 'Trash: 2'],
    forms=['FM01', 'FM02', 'FM03', 'FM04', 'FM05', 'FM06', 'FM07', 'FM08', 'FM47', 'FM48'],
)

# ---------------------------------------------------------------- Question
SURFACES['question'] = dict(
    title='Question', code='QST',
    purpose='Build, run, explore and save one question: a query shown as a chart or a table. Replaces the first-pass questions tool.',
    areas='One or two stacked display areas. Default: Visualization above, Query below when editing; one area when viewing.',
    content=['Visualization', 'Query (visual builder)', 'SQL', 'Data', 'Metadata', 'Messages'],
    presentation=['Chart', 'Grid', 'Mini-form', 'Full form', 'Hybrid'],
    tabs=[
        ('Question', [
            ('Workspace & Panels', [C('Visualization', 'bi_chart_profile', 'SEG', 'F01'), C('Query', 'builder', 'SEG', 'E01'),
                                    C('Data', 'data', 'SEG', 'E14'), C('SQL', 'sql', 'SEG', 'E07'),
                                    C('Metadata', 'metadata', 'SEG', 'C16'), C('Messages', 'messages', 'SEG', 'E11')]),
            ('Source', [C('Choose source', 'NEW:source_pick', 'L', 'E01', 'FM49: model, table, saved question'),
                        C('Join...', 'NEW:join', 'S', 'E04', 'FM16')]),
            ('Build', [C('Filter', 'filter_builder', 'L', 'E05', 'FM13'),
                       C('Summarize', 'NEW:summarize', 'L', 'E06', 'FM12'),
                       C('Custom column', 'NEW:custom_column', 'S', 'E03', 'FM15'),
                       C('Sort', 'sort_server', 'S', 'E01'),
                       C('Limit', 'fetch_limits', 'S', 'E01'),
                       C('Parameters', 'parameters', 'S', 'E08', 'FM23')]),
            ('Run', [C('Run', 'execute_statement', 'L', 'E11', 'F5 / Ctrl+Enter'),
                     C('Cancel', 'cancel', 'S', 'E11'),
                     C('Refresh (skip cache)', 'refresh', 'S', 'C13'),
                     C('Prepare', 'prepare_statement', 'S', 'E12', 'validate without running')]),
            ('Save', [C('Save', 'save_bi', 'L', 'E16', 'FM01'),
                      C('Save as...', 'save_as', 'S', 'E16'),
                      C('Add to dashboard', 'bi_add_card', 'S', 'E16')]),
        ]),
        ('Visualize', [
            ('Chart Type', [C('Gallery...', 'NEW:chart_gallery', 'SPLIT', 'F01', 'FM09'),
                            C('Table', 'grid', 'SEG', 'F02'), C('Bar', 'NEW:chart_bar', 'SEG', 'F05'),
                            C('Line', 'NEW:chart_line', 'SEG', 'F05'), C('Pie', 'NEW:chart_pie', 'SEG', 'F06'),
                            C('Number', 'NEW:chart_number', 'SEG', 'F04')]),
            ('Data Mapping', [C('Axes & series', 'fields', 'L', 'F05', 'FM11'),
                              C('Breakout', 'NEW:breakout', 'S', 'F05'),
                              C('Time grain', 'datetime_tz', 'S', 'E06')]),
            ('Display', [C('Stacking', 'NEW:stack', 'S', 'F05'), C('Labels', 'NEW:labels', 'S', 'F12'),
                         C('Legend', 'NEW:legend', 'S', 'F12'), C('Goal line', 'NEW:goal_line', 'S', 'F14')]),
            ('Analysis', [C('Compare to period', 'NEW:compare_period', 'S', 'E15'),
                          C('Rolling window', 'NEW:rolling', 'S', 'E15'),
                          C('Trend line', 'NEW:trend_line', 'S', 'F14'),
                          C('Forecast', 'NEW:forecast', 'S', 'E15')]),
            ('Colour & Format', [C('Colour scheme', 'font_colour_selector', 'S', 'F12'),
                                 C('Number format', 'numeric_format', 'S', 'F12'),
                                 C('Conditional formatting', 'NEW:cond_format', 'S', 'F13', 'FM17')]),
        ]),
        ('Format & Layout', [
            ('Display Areas', [C('First area', 'pane_primary', 'SEG', 'DN-09'), C('Second area', 'pane_secondary', 'SEG', 'DN-09'),
                               C('Layout', 'pane_primary_layout', 'S', 'DN-09', 'single / stacked')]),
            ('Data Presentation', [C('Grid', 'grid', 'SEG', 'F02'), C('Mini-forms', 'mini_forms', 'SEG', 'F11'),
                                   C('Hybrid', 'hybrid', 'SEG', 'F11'), C('Single form', 'single_form', 'SEG', 'F11')]),
            ('Alignment & Size', [C('Align left', 'align_left', 'S', 'F02'), C('Align centre', 'align_centre', 'S', 'F02'),
                                  C('Align right', 'align_right', 'S', 'F02'), C('Auto-fit', 'auto_fit', 'S', 'F02'),
                                  C('Wrap', 'wrap_full', 'S', 'F02')]),
            ('Layouts', [C('Layout template', 'layout_template', 'L', 'DN-15', 'shared with Data Navigator'),
                         C('Inherit layout', 'inherit_layout', 'S', 'DN-16'),
                         C('Reset layout', 'reset_layout', 'S', 'DN-15')]),
        ]),
        ('Share & Export', [
            ('Export', [C('Export...', 'export_data', 'SPLIT', 'H04', 'FM40: CSV, XLSX, JSON, PNG, PDF'),
                        C('Copy as CSV', 'copy_csv', 'S', 'H04'), C('Copy as JSON', 'copy_json', 'S', 'H04'),
                        C('Report (PDF)', 'pdf_report', 'S', 'H04')]),
            ('Share', [C('Copy link', 'NEW:share_link', 'L', 'H01', 'FM41'),
                       C('Publish...', 'bi_kiosk_embed', 'S', 'H02', 'FM42, reviewed switch')]),
            ('Notify', [C('Alert...', 'bi_alerts', 'L', 'I01', 'FM43'),
                        C('Subscribe...', 'section_reports_bi', 'S', 'I02', 'FM44')]),
            ('Open', [C('Open in SQL Editor', 'open_sql_editor', 'L', 'E10'),
                      C('View query', 'sql', 'S', 'E10', 'FM39')]),
        ]),
    ],
    status=['Model Sales · PostgreSQL 18.3 on pg-prod / sales', 'Draft v7 (active v6)', 'Rows 1,250 · 0.42 s', 'Cached 4 min ago',
            'Chart: Bar', 'Parameters 2', 'Unsaved changes'],
    forms=['FM01', 'FM09', 'FM10', 'FM11', 'FM12', 'FM13', 'FM14', 'FM15', 'FM16', 'FM17', 'FM18', 'FM23', 'FM24', 'FM25', 'FM35', 'FM36',
           'FM38', 'FM39', 'FM40', 'FM41', 'FM42', 'FM43', 'FM44', 'FM49', 'FM50'],
)

# ---------------------------------------------------------------- Dashboard viewer
SURFACES['viewer'] = dict(
    title='Dashboard Viewer', code='DBV',
    purpose='Display a dashboard: filter bar, tabs, cards, refresh. Display only: no layout or binding edits.',
    areas='A single display area holding the dashboard canvas. Individual cards open full screen or in a stacked second area.',
    content=['Dashboard', 'Card data', 'Card query', 'Info'],
    presentation=['Canvas', 'Full-screen card'],
    tabs=[
        ('Dashboard', [
            ('View', [C('Refresh', 'refresh', 'L', 'G11'), C('Auto-refresh', 'autorefresh', 'S', 'G11', 'FM34'),
                      C('Full screen', 'NEW:fullscreen', 'S', 'G12'), C('Edit dashboard', 'record_edit', 'S', 'G02', 'authorised; opens the designer')]),
            ('Filters', [C('Filter bar', 'filter_builder', 'TOG', 'G05'), C('Apply', 'record_accept', 'S', 'G10'),
                         C('Clear all', 'clear_filters', 'S', 'G10'), C('Pin my filters', 'NEW:pin_filters', 'S', 'G10')]),
            ('Interaction', [C('Cross-filter', 'bi_cross_filter', 'TOG', 'G09'), C('Highlight', 'NEW:highlight', 'TOG', 'G09'),
                             C('Drill to detail', 'NEW:drill_detail', 'S', 'F16', 'FM37')]),
            ('Dashboard Tabs', [C('Previous tab', 'nav_prev_page', 'S', 'G04'), C('Next tab', 'nav_next_page', 'S', 'G04')]),
        ]),
        ('Share & Export', [
            ('Export', [C('PDF', 'pdf_report', 'L', 'G12'), C('Image', 'NEW:export_image', 'S', 'G12'), C('Data', 'export_data', 'S', 'H04', 'FM40')]),
            ('Share', [C('Copy link', 'NEW:share_link', 'L', 'H01', 'FM41'), C('Publish...', 'bi_kiosk_embed', 'S', 'H06', 'FM42')]),
            ('Notify', [C('Subscribe...', 'section_reports_bi', 'L', 'I02', 'FM44'), C('Alert on a card', 'bi_alerts', 'S', 'I01', 'FM43')]),
            ('About', [C('History', 'history', 'S', 'B08'), C('Properties', 'information', 'S', 'B12', 'FM33 read only here')]),
        ]),
    ],
    status=['Sales overview · v12 Accepted', 'Filters 3 active', 'Updated 09:42 · refresh 5 min', 'Cards 8 · 1 failed', 'Published: kiosk'],
    forms=['FM34', 'FM37', 'FM38', 'FM39', 'FM40', 'FM41', 'FM42', 'FM43', 'FM44'],
)

# ---------------------------------------------------------------- Dashboard designer
SURFACES['designer'] = dict(
    title='Dashboard Designer', code='DBD',
    purpose='Design a dashboard on the shared DDN designer libraries: cards, tabs, filters, mappings, interaction. Opened only from an authorised menu item.',
    areas='Canvas in the first area; an optional second area shows the selected card\'s query or the DDN text.',
    content=['Canvas', 'Card query', 'DDN text', 'Checks'],
    presentation=['Canvas', 'Outline'],
    tabs=[
        ('Design', [
            ('Insert', [C('Question', 'bi_add_card', 'L', 'G03', 'FM26'), C('Text', 'NEW:card_text', 'S', 'G03', 'FM27'),
                        C('Heading', 'NEW:card_heading', 'S', 'G03', 'FM27'), C('Link', 'NEW:card_link', 'S', 'G03', 'FM27'),
                        C('Iframe', 'NEW:card_iframe', 'S', 'G03', 'allow-listed domains'),
                        C('Divider', 'NEW:card_divider', 'S', 'G03'), C('Section', 'NEW:card_section', 'S', 'G03', 'template')]),
            ('Tabs', [C('Add tab', 'NEW:tab_add', 'L', 'G04', 'FM28'), C('Rename', 'record_edit', 'S', 'G04'), C('Delete', 'record_delete', 'S', 'G04')]),
            ('Edit', [C('Select', 'canvas_pointer', 'S', 'G02'), C('Pan', 'canvas_pan', 'S', 'G02'), C('Marquee', 'canvas_marquee', 'S', 'G02'),
                      C('Duplicate', 'record_duplicate', 'S', 'G02'), C('Remove', 'record_delete', 'S', 'G02'),
                      C('Card settings', 'NEW:card_settings', 'S', 'G15', 'FM32')]),
            ('Arrange', [C('Align', 'canvas_align', 'S', 'G02'), C('Auto layout', 'canvas_autolayout', 'S', 'G02'), C('Pin position', 'canvas_pin', 'S', 'G02'),
                         C('Minimap', 'canvas_minimap', 'TOG', 'G02')]),
        ]),
        ('Filters & Interaction', [
            ('Filters', [C('Add filter', 'filter_builder', 'SPLIT', 'G05', 'Text, Number, Date, Time grain, Location, Boolean, ID; FM29'),
                         C('Map to cards', 'NEW:filter_map', 'L', 'G06', 'FM30'),
                         C('Scope', 'NEW:filter_scope', 'S', 'G08'), C('Dependencies', 'NEW:filter_link', 'S', 'G07')]),
            ('Interaction', [C('Click behaviour', 'bi_cross_filter', 'L', 'G09', 'FM31'), C('Drill', 'NEW:drill_detail', 'S', 'F16'),
                             C('Parameter links', 'parameters', 'S', 'E08')]),
            ('Refresh', [C('Auto-refresh', 'autorefresh', 'S', 'G11', 'FM34'), C('Applies filters', 'record_accept', 'TOG', 'G10', 'auto or on demand')]),
        ]),
        ('Layout & Format', [
            ('Page', [C('Grid density', 'NEW:grid_density', 'S', 'G13'), C('Width', 'NEW:width_fixed', 'S', 'G13', 'fixed / full'),
                      C('Zoom in', 'zoom_in', 'S', 'G02'), C('Zoom out', 'zoom_out', 'S', 'G02'), C('Fit', 'zoom_fit', 'S', 'G02')]),
            ('Style', [C('Palette', 'font_colour_selector', 'S', 'F12'), C('Card style', 'NEW:card_style', 'S', 'G13'),
                       C('Number format', 'numeric_format', 'S', 'F12')]),
            ('Properties', [C('Properties...', 'information', 'L', 'G13', 'FM33')]),
        ]),
        ('Review & Accept', [
            ('Check', [C('Check', 'NEW:check', 'L', 'G06', 'unmapped filters, missing sources'), C('Suspect bindings', 'suspect_bindings', 'S', 'G06')]),
            ('Compare', [C('Diff vs active', 'natrev_diff_live', 'L', 'G14', 'base against active version'), C('Reconcile', 'gov_reconcile', 'S', 'G14', 'FM36')]),
            ('Status', [C('Draft', 'gov_in_progress', 'SEG', 'B08'), C('In review', 'gov_in_review', 'SEG', 'B08'),
                        C('Accept', 'gov_accept_version', 'L', 'B08', 'needs permission; applies, outward effects stay off')]),
            ('Versions', [C('History', 'history', 'S', 'B08'), C('New draft from active', 'gov_branch_draft', 'S', 'B08'),
                          C('Save to Git', 'git_sync', 'S', 'B15'), C('Export DDN', 'ddn_export', 'S', 'B15')]),
        ]),
    ],
    status=['Sales overview · Draft v13 · base v12 · active v12', 'Cards 12', 'Checks 0 errors · 2 warnings', 'Filters 4 · 1 unmapped', 'Unsaved changes'],
    forms=['FM26', 'FM27', 'FM28', 'FM29', 'FM30', 'FM31', 'FM32', 'FM33', 'FM34', 'FM35', 'FM36'],
)

# ---------------------------------------------------------------- Model
SURFACES['model'] = dict(
    title='Model', code='MDL',
    purpose='Define a reusable source: a table, view or query with curated fields, metrics and saved filters. One concept for the donors\' dataset and model.',
    areas='Editor in the first area; a data preview or the SQL in the second.',
    content=['Fields', 'Metrics', 'Segments', 'Data preview', 'SQL', 'Usage'],
    presentation=['Grid', 'Form'],
    tabs=[
        ('Model', [
            ('Workspace & Panels', [C('Fields', 'fields', 'SEG', 'C10'), C('Metrics', 'cube_add_measure', 'SEG', 'C07'),
                                    C('Segments', 'NEW:segment', 'SEG', 'C08'), C('Data', 'data', 'SEG', 'E14'),
                                    C('SQL', 'sql', 'SEG', 'C05'), C('Usage', 'where_used', 'SEG', 'B12')]),
            ('Source', [C('Choose source', 'NEW:source_pick', 'L', 'C05', 'FM19'), C('Sync fields', 'refresh', 'S', 'C03')]),
            ('Save', [C('Save', 'save_bi', 'L', 'E16', 'FM01'), C('Save as...', 'save_as', 'S', 'E16')]),
        ]),
        ('Fields', [
            ('Columns', [C('Visible columns', 'visible_columns', 'L', 'C10'), C('Semantic type', 'NEW:semantic_type', 'S', 'C10'),
                         C('Format', 'numeric_format', 'S', 'C10'), C('Display values', 'NEW:display_map', 'S', 'C10', 'FM20')]),
            ('Calculated', [C('Calculated column', 'NEW:custom_column', 'L', 'C09', 'FM15')]),
            ('Governance', [C('Certify', 'NEW:certified', 'S', 'B09'), C('Cache', 'NEW:cache', 'S', 'C13')]),
        ]),
        ('Metrics & Segments', [
            ('Metrics', [C('New metric', 'cube_add_measure', 'L', 'C07', 'FM21'), C('Default grain', 'datetime_tz', 'S', 'C07')]),
            ('Segments', [C('New segment', 'NEW:segment', 'L', 'C08', 'FM22')]),
            ('Dimensions', [C('Dimensions', 'cube_add_dimension', 'S', 'C07')]),
        ]),
        ('Review & Accept', [
            ('Status', [C('Draft', 'gov_in_progress', 'SEG', 'B08'), C('In review', 'gov_in_review', 'SEG', 'B08'),
                        C('Accept', 'gov_accept_version', 'L', 'B08')]),
            ('Compare', [C('Diff vs active', 'natrev_diff_live', 'L', 'G14'), C('Reconcile', 'gov_reconcile', 'S', 'G14')]),
            ('Versions', [C('History', 'history', 'S', 'B08'), C('Where used', 'where_used', 'S', 'B12')]),
        ]),
    ],
    status=['Model Sales · orders (PostgreSQL 18.3)', 'Draft v4 (active v3)', 'Fields 31 · Metrics 6 · Segments 3', 'Used by 9 items', 'Unsaved changes'],
    forms=['FM19', 'FM20', 'FM21', 'FM22', 'FM15', 'FM35', 'FM36'],
)

# ---------------------------------------------------------------- Delivery
SURFACES['delivery'] = dict(
    title='Delivery', code='DLV',
    purpose='Manage alerts, subscriptions and publications and review their run logs. Every outward effect is a separate, reviewed switch.',
    areas='Item list in the first area; run log or preview in the second.',
    content=['Alerts', 'Subscriptions', 'Publications', 'Run log'],
    presentation=['Grid'],
    tabs=[
        ('Delivery', [
            ('Workspace & Panels', [C('Alerts', 'bi_alerts', 'SEG', 'I01'), C('Subscriptions', 'section_reports_bi', 'SEG', 'I02'),
                                    C('Publications', 'bi_kiosk_embed', 'SEG', 'H02'), C('Run log', 'history', 'SEG', 'I05')]),
            ('Create', [C('New alert', 'bi_alerts', 'L', 'I01', 'FM43'), C('New subscription', 'section_reports_bi', 'S', 'I02', 'FM44'),
                        C('Publish...', 'bi_kiosk_embed', 'S', 'H03', 'FM42')]),
            ('Control', [C('Pause / resume', 'NEW:pause', 'S', 'I01'), C('Send now', 'NEW:send_now', 'S', 'I02'),
                         C('Revoke', 'NEW:revoke', 'S', 'H02'), C('Delete', 'record_delete', 'S', 'I07')]),
            ('Owner', [C('Change owner', 'security_users', 'S', 'I07')]),
            ('Log', [C('Refresh', 'refresh', 'S', 'I05'), C('Download log', 'ops_download_log', 'S', 'I05')]),
        ]),
    ],
    status=['Alerts 4 active', 'Subscriptions 7', 'Publications 2', 'Last failure 09:12 · SMTP refused'],
    forms=['FM42', 'FM43', 'FM44', 'FM45', 'FM46'],
)

# ---------------------------------------------------------------- Monitor
SURFACES['monitor'] = dict(
    title='Analytics Monitor', code='MON',
    purpose='See what is slow, failing or stale: question runs, cache, refresh jobs. Read only except clearing the cache.',
    areas='Table in the first area; the selected run\'s detail in the second.',
    content=['Runs', 'Failing', 'Slow', 'Cache'],
    presentation=['Grid'],
    tabs=[
        ('Monitor', [
            ('Workspace & Panels', [C('Runs', 'history', 'SEG', 'J06'), C('Failing', 'NEW:failing', 'SEG', 'J06'),
                                    C('Slow', 'explain_plan', 'SEG', 'J06'), C('Cache', 'NEW:cache', 'SEG', 'J05')]),
            ('Window', [C('Live', 'window_live', 'SEG', 'J06'), C('1 hour', 'window_1h', 'SEG', 'J06'), C('24 hours', 'window_24h', 'SEG', 'J06'),
                        C('30 days', 'window_30d', 'SEG', 'J06')]),
            ('Control', [C('Refresh', 'refresh', 'L', 'J06'), C('Clear cache', 'NEW:cache_clear', 'S', 'C13'), C('Open item', 'open_sql', 'S', 'J06')]),
        ]),
    ],
    status=['Questions run 1,420 / 24 h', 'Failing 3', 'Median 0.6 s · p95 4.1 s', 'Cache hit 71 %'],
    forms=['FM51'],
)

SURFACE_ORDER = ['library', 'question', 'viewer', 'designer', 'model', 'delivery', 'monitor']

# ---------------------------------------------------------------- Menus (index, title, items)
MENUS = [
    (10, 'Library', 'Library, Question, Dashboard, Model, Delivery',
     [('New >', 'Question; SQL query; Dashboard; Model; Metric; Collection', 'A03'),
      ('Open...', 'search dialog over the library', 'A02'),
      ('Open Recent >', 'last items', 'A06'),
      ('Save', 'Ctrl+S', 'E16'), ('Save As...', '', 'E16'),
      ('Move To...', '', 'B06'), ('Duplicate', '', 'B06'), ('Move to Trash', '', 'B07'),
      ('Import...', '', 'B15'), ('Export...', '', 'B15'),
      ('Close', 'closes the instance', '')]),
    (20, 'Edit', 'all surfaces',
     [('Undo / Redo', 'Ctrl+Z / Ctrl+Y', ''), ('Cut / Copy / Paste / Select All', '', ''),
      ('Find...', 'Ctrl+F in the focused area', 'A02'), ('Properties...', 'opens FM06 or FM33', 'B12'),
      ('Bookmark', '', 'A05'), ('Tags...', '', 'B04')]),
    (30, 'View', 'all surfaces',
     [('Content >', 'items depend on the surface (Visualization, Query, Data, SQL, Metadata, Messages)', 'DN-07'),
      ('Presentation >', 'Grid, Mini-forms, Hybrid, Single form, Chart', 'DN-08'),
      ('Display Areas >', 'Single; Stacked (first above second)', 'DN-09'),
      ('Navigator', 'toggles the left drawer', ''), ('Inspector >', 'Properties, Fields, History, Usage, Checks, Help', ''),
      ('Full Screen', '', 'G12'), ('Zoom >', 'In, Out, Fit', ''), ('Refresh', 'F5', 'G11')]),
    (40, 'Query', 'Question',
     [('Run', 'F5 / Ctrl+Enter', 'E11'), ('Cancel', '', 'E11'), ('Refresh (skip cache)', '', 'C13'),
      ('Edit Visually / Edit as SQL', '', 'E10'), ('Convert SQL to Visual...', 'reports fidelity: exact, lossy, none', 'E10'),
      ('Add Filter... / Summarize... / Join... / Sort... / Limit...', '', 'E01'),
      ('Parameters...', '', 'E08'), ('Prepare', '', 'E12'), ('Open in SQL Editor', '', 'E10')]),
    (45, 'Dashboard', 'Dashboard Viewer, Dashboard Designer',
     [('Edit Dashboard', 'viewer only, authorised; opens the designer', 'G02'),
      ('Add Card >', 'Question; Text; Heading; Link; Iframe; Divider; Section (designer)', 'G03'),
      ('Add Filter >', 'by type (designer)', 'G05'), ('Tabs >', 'Add, Rename, Reorder, Delete (designer)', 'G04'),
      ('Auto-refresh...', '', 'G11'), ('Interaction >', 'Cross-filter, Highlight, None', 'G09'),
      ('Check', 'designer', 'G06'), ('Accept Version...', 'designer; permission', 'B08')]),
    (50, 'Share', 'Question, Dashboard Viewer, Delivery',
     [('Copy Link', '', 'H01'), ('Download >', 'CSV; XLSX; JSON; PNG; PDF', 'H04'),
      ('Subscribe...', '', 'I02'), ('Alert...', '', 'I01'), ('Publish...', 'public link, embed, dashboard server', 'H02'),
      ('Delivery Log', '', 'I05')]),
]
MERGED = [
    (60, 'Applications', 'Data Sources (project); Preferences (project); Analytics Settings... (Application Settings target)'),
    (70, 'Window', 'Toolbars; Open Application List; User Dashboard; Close'),
    (80, 'Help', 'Analytics Reference; Chart Reference; Expression Functions; Keyboard Shortcuts (existing items: SQL Reference, Database Engine Reference, Glossary, Help, About)'),
]

LEFT_DRAWER = [
    ('Favourites', 'bookmarked items, reorderable', 'bookmark'),
    ('Recent', 'last viewed, edited, created', 'history'),
    ('Collections', 'Shared root (Our analytics) with nested collections; Personal; Official marker', 'object.folder'),
    ('Models', 'models and their metrics and segments', 'object.semantic_model'),
    ('Metrics', 'saved aggregations by model', 'object.measure'),
    ('Data Sources', 'registered connectors from Data Sources, expandable to tables (the Data Explorer tree)', 'object.database'),
    ('Trash', 'archived items, restore and delete', 'record_delete'),
]

RIGHT_DRAWER = [
    ('Properties', 'Selected item: description, owners, tags, certification, status, version, cache, source. Edit via FM06 / FM33.'),
    ('Fields', 'Question and Designer: the model\'s fields, metrics and segments to drag into the query or onto cards.'),
    ('History', 'Versions with status (Draft, In-progress, In-review, Accepted), author, note; load as draft, compare.'),
    ('Usage', 'Where the item is used: dashboards, questions, alerts, publications. Shown before trash or rename.'),
    ('Checks', 'Designer, Model: errors and warnings with a jump to the cause.'),
    ('Help', 'Context help for the focused control (same help-below-focus rule as forms).'),
]
