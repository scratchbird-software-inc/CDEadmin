"""Shared pieces for the BI module mockups: one shell, one look, taken from the Data Navigator.

Mockups are static HTML with fixture data. They show layout, regions, controls and wording for review; they are not
runtime code and do not establish that any function works. Icons are simple stand-ins drawn here; the real icons
come from the application registry (each control carries the registry key it would use in its tooltip).

Licence: the stand-in glyphs below were drawn for this project and are under the PostgreSQL Licence, like everything
created for it. They are not the proposed production icons, which have not been created.
"""
import html
import re

CSS = """
:root{--backdrop:#dce6f2;--island:#fff;--island-border:#b8c7dc;--drawer:#f8fafc;--radius:12px;--ctl:7px;--accent:#0f62fe;
--accent-soft:rgba(15,98,254,.10);--active:#e8eef6;--hover:#f1f5f9;--fg:#0f172a;--muted:#52637a;--danger:#dc2626;--ok:#15803d;
--warn:#b45309;--strip:#e3ecf7;--line:#e2e8f0;--c1:#2563eb;--c2:#0d9488;--c3:#d97706;--c4:#9333ea;--c5:#dc2626;--c6:#0891b2;
--c7:#65a30d;--c8:#db2777;font:13px/1.35 "Inter","Segoe UI",Arial,sans-serif}
:root[data-tone=dark]{--backdrop:#0a0f18;--island:#172030;--island-border:#2c3a50;--drawer:#141c2b;--accent:#60a5fa;
--accent-soft:rgba(96,165,250,.16);--active:#263248;--hover:#1e2636;--fg:#f1f5f9;--muted:#94a3b8;--strip:#1b2638;--line:#283449}
*{box-sizing:border-box}body{margin:0;background:var(--backdrop);color:var(--fg);height:100vh;display:flex;flex-direction:column;overflow:hidden;padding-bottom:26px}
svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;flex:none}
.top{height:36px;display:flex;align-items:center;gap:2px;padding:0 10px;background:var(--island);border-bottom:1px solid var(--island-border)}
.top .logo{width:24px;height:24px;border-radius:6px;background:linear-gradient(135deg,#0f62fe,#38bdf8);margin-right:8px}
.top .m{padding:5px 10px;border-radius:var(--ctl);font-weight:600;font-size:13px}.top .m:after{content:" \\25BE";font-size:10px;color:var(--muted)}
.top .m.on{background:var(--active)}.top .sp{flex:1}.top .r{padding:4px 10px;border:1px solid var(--island-border);border-radius:var(--ctl);font-size:12px;margin-left:6px;background:var(--island)}
.body{flex:1;display:flex;gap:6px;padding:6px;min-height:0}
.dock{width:52px;flex:none;background:var(--island);border:1px solid var(--island-border);border-radius:var(--radius);display:flex;flex-direction:column;align-items:center;gap:8px;padding:8px 0}
.dock .d{width:36px;height:36px;border:1px solid var(--island-border);border-radius:9px;display:grid;place-items:center;background:var(--hover);color:var(--fg)}
.dock .d.on{background:var(--accent-soft);border-color:var(--accent);color:var(--accent)}.dock .sp{flex:1}.dock .d.off{opacity:.45}
.area3{flex:1;display:flex;flex-direction:column;gap:6px;min-width:0}
.isl{background:var(--island);border:1px solid var(--island-border);border-radius:var(--radius);min-height:0;min-width:0}
.tib{flex:none}.tib .strip{display:flex;align-items:flex-end;gap:6px;background:var(--strip);border-radius:var(--radius) var(--radius) 0 0;padding:6px 10px 0}
.tib .q{display:flex;gap:4px;margin-right:8px;padding-bottom:5px;color:var(--muted)}
.inst{padding:5px 12px;background:var(--island);border:1px solid var(--island-border);border-bottom:0;border-radius:8px 8px 0 0;font-weight:700;display:flex;gap:8px;align-items:center}
.inst .x{color:var(--muted);font-weight:400}.tib .strip .sp{flex:1}.tib .strip .cl{padding-bottom:6px;color:var(--muted);display:flex;gap:10px}
.tabs{display:flex;gap:2px;padding:0 10px;border-bottom:1px solid var(--line)}
.tabs .t{padding:6px 12px 7px;font-size:13px;border-bottom:2px solid transparent;color:var(--fg)}.tabs .t.on{border-color:var(--accent);color:var(--accent);font-weight:600}
.groups{display:flex;padding:6px 8px 0;min-height:78px;overflow:hidden}
.g{display:flex;flex-direction:column;border-right:1px solid var(--line);padding:0 10px}.g:last-child{border:0}
.g .row{display:flex;gap:4px;align-items:flex-start;flex:1}.g .cap{font-size:11px;color:var(--muted);text-align:center;padding:3px 0 4px;white-space:nowrap}
.btn{display:flex;flex-direction:column;align-items:center;gap:2px;padding:4px 6px;border-radius:var(--ctl);font-size:11px;min-width:42px;color:var(--fg)}
.btn.sm{flex-direction:row;padding:3px 5px;min-width:0}.btn.on{background:var(--accent-soft);color:var(--accent)}.btn.dis{opacity:.4}
.btn:hover{background:var(--hover)}.stack{display:flex;flex-direction:column;gap:0}.stack .btn.sm{font-size:11px}
.seg{display:flex;border:1px solid var(--island-border);border-radius:999px;overflow:hidden;align-self:center}
.seg .s{padding:5px 9px;border-right:1px solid var(--island-border)}.seg .s:last-child{border:0}.seg .s.on{background:var(--accent);color:#fff}
.main{flex:1;display:flex;gap:6px;min-height:0}.left{width:262px;flex:none;background:var(--drawer);display:flex;flex-direction:column}
.right{width:290px;flex:none;background:var(--drawer);display:flex;flex-direction:column;overflow:auto}
.work{flex:1;display:flex;flex-direction:column;min-width:0;overflow:hidden}
.dh{display:flex;justify-content:space-between;align-items:center;padding:9px 12px;font-weight:700;font-size:14px;border-bottom:1px solid var(--line)}
.crumb{padding:5px 12px;font-size:12px;border-bottom:1px solid var(--line);color:var(--muted)}
.tree{padding:6px 8px;overflow:auto;flex:1}.tree .n{display:flex;align-items:center;gap:6px;padding:3px 4px;border-radius:7px;white-space:nowrap;position:relative}
.tree .n.sel{background:var(--accent-soft);font-weight:700}.tree .n .ex{width:14px;height:14px;border:1px solid var(--muted);border-radius:50%;display:grid;place-items:center;font-size:10px;color:var(--muted);flex:none;line-height:1}
.tree .n svg{width:15px;height:15px;color:var(--muted)}.tree .n .ct{color:var(--muted);font-size:11px;margin-left:auto}
.tree .ind1{margin-left:16px;border-left:1px solid var(--island-border);padding-left:6px}.tree .ind2{margin-left:32px;border-left:1px solid var(--island-border);padding-left:6px}
.tree .ind3{margin-left:48px;border-left:1px solid var(--island-border);padding-left:6px}
.status{flex:none;display:flex;gap:6px;padding:5px 8px;align-items:center;flex-wrap:wrap}
.pill{padding:3px 10px;border:1px solid var(--island-border);border-radius:999px;font-size:11.5px;background:var(--island)}.pill.al{border-color:#d97706;color:var(--warn)}
.pill.ok{color:var(--ok);border-color:#86efac}.pill.bad{color:var(--danger);border-color:#fca5a5}
.help{padding:6px 12px;color:var(--muted);font-size:12px}
.grid{width:100%;border-collapse:collapse;font-size:13px}.grid th{position:sticky;top:0;text-align:left;padding:6px 10px;border-bottom:1px solid var(--island-border);background:var(--island);font-weight:700}
.grid td{padding:5px 10px;border-bottom:1px solid var(--line)}.grid td.n,.grid th.n{text-align:right}.grid tr.sel td{background:var(--accent-soft)}.grid td.g0{color:var(--muted);width:40px;text-align:right}
.card{border:1px solid var(--island-border);border-radius:10px;background:var(--island);overflow:hidden;display:flex;flex-direction:column;min-width:0}
.card>.h{display:flex;justify-content:space-between;align-items:center;padding:7px 12px;font-weight:600;border-bottom:1px solid var(--line);font-size:13px}
.card>.b{flex:1;padding:10px 12px;min-height:0}.card .sub{color:var(--muted);font-size:11.5px;font-weight:400}
.dlg-back{position:absolute;inset:0;background:rgba(15,23,42,.42);backdrop-filter:blur(2px);display:grid;place-items:center;z-index:5}
.dlg{background:var(--island);border:1px solid var(--island-border);border-radius:12px;box-shadow:0 12px 40px rgba(0,0,0,.28);max-width:92%;max-height:92%;display:flex;flex-direction:column}
.dlg>.h{display:flex;justify-content:space-between;padding:12px 16px;font-weight:700;font-size:15px;border-bottom:1px solid var(--line)}
.dlg>.b{padding:14px 16px;overflow:auto;display:flex;flex-direction:column;gap:12px}.dlg>.f{display:flex;justify-content:flex-end;gap:8px;padding:10px 16px;border-top:1px solid var(--line)}
.fld{display:flex;flex-direction:column;gap:4px}.fld>label{font-weight:600;font-size:12px}.fld .in{border:1px solid var(--island-border);border-radius:var(--ctl);padding:6px 9px;background:var(--island);min-height:30px;display:flex;align-items:center;gap:6px}
.fld .hp{color:var(--muted);font-size:11.5px}.fld.row{flex-direction:row;align-items:center;gap:8px}.two{display:grid;grid-template-columns:1fr 1fr;gap:12px}.three{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.b1,.b2{padding:6px 14px;border-radius:var(--ctl);border:1px solid var(--island-border);background:var(--island);font-weight:600;font-size:12.5px;display:inline-flex;gap:6px;align-items:center}
.b2{background:var(--accent);border-color:var(--accent);color:#fff}.b1.dg{border-color:var(--danger);color:var(--danger)}
.chip{display:inline-flex;gap:5px;align-items:center;padding:2px 9px;border:1px solid var(--island-border);border-radius:999px;font-size:12px;background:var(--hover)}
.chip.a{background:var(--accent-soft);border-color:var(--accent);color:var(--accent)}
.lg{display:flex;gap:12px;font-size:11.5px;color:var(--muted);flex-wrap:wrap}.lg i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px}
.note{position:absolute;right:10px;bottom:46px;max-width:330px;background:#fffbe6;border:1px solid #e5d48a;color:#5c4a00;border-radius:8px;padding:8px 10px;font-size:11.5px;z-index:4}
:root[data-tone=dark] .note{background:#2b2610;border-color:#6b5a14;color:#f3e3a0}
.cap-bar{position:fixed;left:0;right:0;bottom:0;height:26px;background:#eef3f9;color:#33475b;font:12px Arial,sans-serif;padding:5px 12px;border-top:1px solid #c7d4e4;z-index:9}
.wrap{position:relative;min-height:0}

/* Data Navigator look (owner review 2026-12-01): icon-only TiB buttons in captioned group boxes; navigator with a toolbar row,
   breadcrumb arrows, circled toggles, tree lines and a full-width selected row. Measured from the running Data Navigator. */
.groups{padding:6px 8px 6px;min-height:0;gap:6px;overflow:hidden}
.g{border:1px solid #9fb7dc;border-radius:6px;padding:0;overflow:hidden;background:rgba(15,98,254,.04);border-right:1px solid #9fb7dc}
.g:last-child{border:1px solid #9fb7dc}
.g .row{padding:5px 6px;gap:4px;align-items:center;flex:none}
.g .cap{background:var(--strip);border-top:1px solid var(--line);color:var(--accent);font-size:11px;padding:2px 8px}
.btn{width:32px;height:32px;min-width:0;padding:0;flex-direction:row;justify-content:center;align-items:center;background:rgba(15,98,254,.12);border:1px solid #9fb7dc;border-radius:4px}
.btn span{display:none}.btn svg{width:20px;height:20px}.btn.sm{width:24px;height:24px}.btn.sm svg{width:15px;height:15px}
.btn.on{background:var(--accent);color:#fff;border-color:var(--accent)}.btn.dis{opacity:.4}
.stack{flex-direction:row;flex-wrap:wrap;width:52px;gap:2px}
.ntool{display:flex;gap:5px;padding:5px 8px 4px;border-bottom:1px solid var(--line)}
.ntool .nt{width:22px;height:22px;border-radius:5px;display:grid;place-items:center;color:var(--accent)}
.ntool .nt svg{width:15px;height:15px}.ntool .nt.on{background:var(--accent);color:#fff}
.crumb{display:flex;gap:4px;align-items:center;color:var(--muted);padding:5px 10px}

/* Data Navigator tree (measured from the running app): 30px rows, one 20px column per depth, 16px circled toggle with a 2px
   border, rounded elbow connectors, full-width active row. Rows are clickable in the mockups (expand, collapse, select). */
:root{--tl:rgba(71,85,105,.78);--tsel:#dbeafe;--thov:#eff6ff}
:root[data-tone=dark]{--tl:rgba(148,163,184,.8);--tsel:#263a5e;--thov:#1e2a42}
.tree{padding:2px 0;overflow:auto;flex:1}
.tree .n{display:flex;align-items:center;height:30px;padding:0 6px 0 4px;white-space:nowrap;position:relative;cursor:default;gap:0;border-radius:0}
.tree .n.hid{display:none}.tree .n:hover{background:var(--thov)}.tree .n.sel{background:var(--tsel);font-weight:400}
.tree .sg{width:20px;height:30px;flex:none;position:relative}
.tree .sg.v::before,.tree .sg.t::before{content:"";position:absolute;left:9px;top:0;bottom:0;border-left:2px solid var(--tl)}
.tree .sg.t::after{content:"";position:absolute;left:9px;top:14px;width:11px;border-top:2px solid var(--tl)}
.tree .sg.e::before{content:"";position:absolute;left:9px;top:0;height:15px;width:11px;border-left:2px solid var(--tl);border-bottom:2px solid var(--tl);border-bottom-left-radius:7px}
.tree .slot{width:20px;height:30px;flex:none;position:relative;display:grid;place-items:center}
.tree .slot.stem::after{content:"";position:absolute;left:9px;top:23px;bottom:0;border-left:2px solid var(--tl)}
.tree .tg{width:16px;height:16px;border:2px solid var(--tl);border-radius:50%;background:var(--island);color:var(--fg);padding:0;font:700 13px/1 Arial,sans-serif;display:grid;place-items:center;cursor:pointer;position:relative;z-index:1}
.tree .tg:hover{border-color:var(--accent);color:var(--accent)}
.tree .ico{width:20px;height:20px;margin:0 4px 0 2px;display:grid;place-items:center;flex:none;color:#64748b}
.tree .ico svg{width:17px;height:17px}.tree .ico.k-db{color:#ca8a04}.tree .ico.k-table,.tree .ico.k-chart,.tree .ico.k-dash,.tree .ico.k-model,.tree .ico.k-metric{color:#2563eb}
.tree .ico.k-user,.tree .ico.k-lock,.tree .ico.k-share{color:#0d9488}.tree .ico.k-star{color:#d97706}.tree .ico.k-trash{color:#dc2626}
.tree .n .ct{margin-left:auto;color:var(--muted);font-size:11px}
"""

# Stand-in glyphs: name -> inner SVG markup (24x24 viewBox, stroke icons).
G = {
 'home': '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/>',
 'dash': '<rect x="3" y="3" width="8" height="9"/><rect x="13" y="3" width="8" height="5"/><rect x="13" y="10" width="8" height="11"/><rect x="3" y="14" width="8" height="7"/>',
 'chart': '<path d="M4 20V4"/><path d="M4 20h16"/><rect x="7" y="11" width="3" height="6"/><rect x="12" y="7" width="3" height="10"/><rect x="17" y="13" width="3" height="4"/>',
 'line': '<path d="M3 17l5-6 4 3 8-9"/><path d="M3 21h18"/>',
 'table': '<rect x="3" y="4" width="18" height="16" rx="1"/><path d="M3 10h18M9 4v16"/>',
 'db': '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
 'folder': '<path d="M3 6h6l2 2h10v11H3z"/>',
 'q': '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 015 .5c0 1.7-2.5 2-2.5 3.5M12 17h.01"/>',
 'model': '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M8 7l3 9M16 7l-3 9M8.5 6h7"/>',
 'metric': '<path d="M4 18l5-6 4 3 7-9"/><circle cx="20" cy="6" r="1.5"/>',
 'cube': '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12L4 7.5M12 12v9"/>',
 'bell': '<path d="M6 17V11a6 6 0 0112 0v6l2 2H4z"/><path d="M10 21h4"/>',
 'mail': '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
 'share': '<circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8.2 11l7.6-3.8M8.2 13l7.6 3.8"/>',
 'embed': '<path d="M8 8l-4 4 4 4M16 8l4 4-4 4M14 5l-4 14"/>',
 'filter': '<path d="M3 5h18l-7 8v6l-4-2v-4z"/>',
 'sort': '<path d="M7 4v16M7 20l-3-3M7 20l3-3M17 20V4M17 4l-3 3M17 4l3 3"/>',
 'save': '<path d="M5 3h12l4 4v14H5z"/><path d="M8 3v6h8V3M8 21v-7h8v7"/>',
 'undo': '<path d="M9 7L4 12l5 5"/><path d="M4 12h10a6 6 0 010 8h-3"/>',
 'redo': '<path d="M15 7l5 5-5 5"/><path d="M20 12H10a6 6 0 000 8h3"/>',
 'new': '<path d="M6 3h8l4 4v14H6z"/><path d="M12 11v6M9 14h6"/>',
 'plus': '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
 'edit': '<path d="M4 20h4L19 9l-4-4L4 16z"/>',
 'copy': '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 00-1-1H5a1 1 0 00-1 1v10a1 1 0 001 1h3"/>',
 'trash': '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
 'refresh': '<path d="M20 11a8 8 0 10-2 6"/><path d="M20 4v7h-7"/>',
 'play': '<circle cx="12" cy="12" r="9"/><path d="M10 8l6 4-6 4z"/>',
 'search': '<circle cx="11" cy="11" r="6"/><path d="M16 16l5 5"/>',
 'eye': '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
 'gear': '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"/>',
 'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
 'lock': '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/>',
 'cal': '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
 'clock': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
 'code': '<path d="M8 8l-4 4 4 4M16 8l4 4-4 4"/>',
 'sql': '<path d="M4 6h16M4 12h10M4 18h16"/>',
 'download': '<path d="M12 4v11M7 11l5 5 5-5M4 20h16"/>',
 'upload': '<path d="M12 20V9M7 13l5-5 5 5M4 4h16"/>',
 'star': '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
 'pin': '<path d="M9 3h6l-1 6 3 3H7l3-3zM12 12v9"/>',
 'tag': '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.3"/>',
 'hist': '<path d="M4 12a8 8 0 112.5 5.8"/><path d="M4 6v6h6M12 8v5l3 2"/>',
 'layers': '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/>',
 'cross': '<path d="M12 3v18M3 12h18"/><circle cx="12" cy="12" r="3"/>',
 'text': '<path d="M5 6h14M12 6v13M9 19h6"/>',
 'img': '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M4 18l6-5 4 3 3-2 3 3"/>',
 'link': '<path d="M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1"/>',
 'import': '<path d="M12 3v12M7 10l5 5 5-5"/><rect x="4" y="17" width="16" height="4" rx="1"/>',
 'info': '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.01"/>',
 'warn': '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.01"/>',
 'check': '<path d="M4 12l5 5L20 6"/>',
 'x': '<path d="M5 5l14 14M19 5L5 19"/>',
 'grid4': '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/>',
 'wand': '<path d="M5 19L17 7l2 2L7 21z"/><path d="M15 3v3M13.5 4.5h3M20 12v3M18.5 13.5h3"/>',
 'compass': '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>',
 'frame': '<rect x="4" y="4" width="16" height="16"/><path d="M4 9h16"/>',
 'arrows': '<path d="M5 9l-3 3 3 3M19 9l3 3-3 3M9 5l3-3 3 3M9 19l3 3 3-3M2 12h20M12 2v20"/>',
 'bookmark': '<path d="M7 3h10v18l-5-4-5 4z"/>',
 'first': '<path d="M6 5v14M18 6l-8 6 8 6z"/>', 'prev': '<path d="M15 6l-6 6 6 6"/>', 'next': '<path d="M9 6l6 6-6 6"/>', 'last': '<path d="M18 5v14M6 6l8 6-8 6z"/>',
 'panel': '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/>',
 'drag': '<circle cx="9" cy="6" r="1"/><circle cx="15" cy="6" r="1"/><circle cx="9" cy="12" r="1"/><circle cx="15" cy="12" r="1"/><circle cx="9" cy="18" r="1"/><circle cx="15" cy="18" r="1"/>',
}

def ic(name, size=None):
    s = f' style="width:{size}px;height:{size}px"' if size else ''
    return f'<svg viewBox="0 0 24 24"{s}>{G.get(name, G["info"])}</svg>'

def e(text):
    return html.escape(str(text), quote=True)

def btn(label, icon, key=None, on=False, dis=False, small=False):
    cls = 'btn' + (' sm' if small else '') + (' on' if on else '') + (' dis' if dis else '')
    tip = f' title="{e(label)} · icon: {e(key)}"' if key else f' title="{e(label)}"'
    return f'<div class="{cls}"{tip}>{ic(icon)}<span>{e(label)}</span></div>'

def stack(*items):
    return '<div class="stack">' + ''.join(items) + '</div>'

def group(caption, *items):
    return f'<div class="g"><div class="row">{"".join(items)}</div><div class="cap">{e(caption)}</div></div>'

def seg(*items):
    out = ''.join(f'<div class="s{" on" if on else ""}" title="{e(t)}">{ic(i)}</div>' for i, t, on in items)
    return f'<div class="seg">{out}</div>'

def tib(tabs, active, groups_html, instance='Analytics #1'):
    strip = (f'<div class="strip"><div class="q">{ic("new")}{ic("save")}{ic("undo")}{ic("redo")}</div>'
             f'<div class="inst">{e(instance)}<span class="x">{ic("x",12)}</span></div><div class="sp"></div>'
             f'<div class="cl">{ic("panel")}{ic("x")}</div></div>')
    tb = '<div class="tabs">' + ''.join(f'<div class="t{" on" if t == active else ""}">{e(t)}</div>' for t in tabs) + '</div>'
    return f'<div class="isl tib">{strip}{tb}<div class="groups">{groups_html}</div></div>'

def node(label, icon='folder', depth=0, sel=False, open_=None, count=None):
    ct = f'<span class="ct">{e(count)}</span>' if count is not None else ''
    tg = f'<button class="tg" aria-label="{"Collapse" if open_ else "Expand"}">{"\u2212" if open_ else "+"}</button>' if open_ is not None else ''
    return (f'<div class="n{" sel" if sel else ""}" data-d="{depth}" data-o="{1 if open_ else 0}" data-t="{0 if open_ is None else 1}"><!--SG-->'
            f'<span class="slot{{STEM}}">{tg}</span><span class="ico k-{icon}">{ic(icon)}</span><span>{e(label)}</span>{ct}</div>')


def _tree(nodes_html):
    """Adds the connector segments and the open-parent stem to a sequence of node() rows."""
    rows = [r for r in re.split(r'(?=<div class="n[ "])', nodes_html) if r.strip()]
    depth = [int(re.search(r'data-d="(\d+)"', r).group(1)) for r in rows]
    opened = [('data-o="1"' in r and 'data-t="1"' in r) for r in rows]

    def last(i):
        for j in range(i + 1, len(rows)):
            if depth[j] < depth[i]:
                return True
            if depth[j] == depth[i]:
                return False
        return True
    out = []
    for i, r in enumerate(rows):
        d = depth[i]
        segs = ''
        anc = {}
        for k in range(i - 1, -1, -1):          # nearest ancestor at each shallower depth
            if depth[k] < d and (depth[k] + 1) not in anc and depth[k] + 1 <= d - 1:
                anc[depth[k] + 1] = k
        for c in range(d):
            if c == d - 1:
                segs += f'<span class="sg {"e" if last(i) else "t"}"></span>'
            else:
                a = anc.get(c + 1)
                segs += f'<span class="sg{" v" if a is not None and not last(a) else ""}"></span>'
        stem = ' stem' if opened[i] and i + 1 < len(rows) and depth[i + 1] > d else ''
        out.append(r.replace('<!--SG-->', segs).replace('{STEM}', stem))
    return ''.join(out)


def left(title, crumb, nodes_html, extra=''):
    tools = ''.join(f'<span class="nt{" on" if on else ""}">{ic(n)}</span>' for n, on in
                    (('filter', True), ('db', False), ('table', False), ('search', True), ('sql', False), ('layers', True)))
    crumb = ' <span>\u203a</span> '.join(c.strip() for c in crumb.replace(' > ', '>').split('>'))
    return (f'<div class="isl left"><div class="dh"><span>{e(title)}</span>{ic("panel")}</div><div class="ntool">{tools}</div>'
            f'<div class="crumb">{crumb}</div><div class="tree">{_tree(nodes_html)}</div>{extra}</div>')


TREE_JS = """<script>(function(){
function rows(t){return Array.prototype.slice.call(t.querySelectorAll('.n'));}
function layout(t){var r=rows(t),hide=-1;r.forEach(function(n){var d=+n.dataset.d;
 if(hide>=0&&d>hide){n.classList.add('hid');return;} hide=-1;n.classList.remove('hid');
 if(n.dataset.t==='1'&&n.dataset.o==='0'){hide=d;}});
 var vis=r.filter(function(n){return !n.classList.contains('hid');});
 r.forEach(function(n){var s=n.querySelector('.slot');if(!s)return;var i=vis.indexOf(n);
  var open=n.dataset.t==='1'&&n.dataset.o==='1'&&i>=0&&vis[i+1]&&+vis[i+1].dataset.d>+n.dataset.d;s.classList.toggle('stem',!!open);});}
document.querySelectorAll('.tree').forEach(function(t){layout(t);
 t.addEventListener('click',function(ev){var n=ev.target.closest('.n');if(!n)return;
  var g=ev.target.closest('.tg');
  if(g){n.dataset.o=n.dataset.o==='1'?'0':'1';g.textContent=n.dataset.o==='1'?'\u2212':'+';layout(t);return;}
  rows(t).forEach(function(x){x.classList.remove('sel');});n.classList.add('sel');});});
})();</script>"""

def status(*pills):
    out = ''
    for p in pills:
        text, kind = (p if isinstance(p, tuple) else (p, ''))
        out += f'<span class="pill {kind}">{e(text)}</span>'
    return f'<div class="isl status">{out}</div>'

def field(label, value='', help_='', kind='text', icon=None):
    h = f'<div class="hp">{e(help_)}</div>' if help_ else ''
    ico = ic(icon, 14) if icon else ''
    return f'<div class="fld"><label>{e(label)}</label><div class="in">{ico}{value}</div>{h}</div>'

def dialog(title, body, primary='Save', secondary='Cancel', width=560, tabs=None, danger=False):
    t = ''
    if tabs:
        t = '<div class="tabs" style="padding:0 16px">' + ''.join(
            f'<div class="t{" on" if i == 0 else ""}">{e(x)}</div>' for i, x in enumerate(tabs)) + '</div>'
    d = ' dg' if danger else ''
    return (f'<div class="dlg-back"><div class="dlg" style="width:{width}px"><div class="h"><span>{e(title)}</span>{ic("x")}</div>{t}'
            f'<div class="b">{body}</div><div class="f"><span class="b1">{e(secondary)}</span>'
            f'<span class="b2{d}">{e(primary)}</span></div></div></div>')

def page(title, caption, menus, dock_active, tib_html, left_html, work_html, right_html, status_html, overlay='', tone='light',
         note='', dock_icons=None):
    dock_icons = dock_icons or ['db', 'dash', 'compass', 'cube', 'frame', 'code']
    dock = ('<div class="dock"><div class="d off">' + ic('panel') + '</div>' +
            ''.join(f'<div class="d{" on" if i == dock_active else ""}">{ic(n)}</div>' for i, n in enumerate(dock_icons)) +
            f'<div class="sp"></div><div class="d">{ic("gear")}</div></div>')
    top = ('<div class="top"><div class="logo"></div>' +
           ''.join(f'<div class="m{" on" if i == 0 else ""}">{e(m)}</div>' for i, m in enumerate(menus)) +
           '<div class="sp"></div><span class="r">EN ▾</span><span class="r">Settings</span><span class="r">' +
           ('Dark' if tone == 'dark' else 'Light') + '</span></div>')
    right = f'<div class="isl right">{right_html}</div>' if right_html else ''
    nt = f'<div class="note">{note}</div>' if note else ''
    return (f'<!doctype html><html lang="en" data-tone="{tone}"><head><meta charset="utf-8"><title>{e(title)}</title>'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><style>{CSS}</style></head><body>{top}'
            f'<div class="body">{dock}<div class="area3">{tib_html}<div class="main wrap">{left_html}'
            f'<div class="isl work">{work_html}</div>{right}{overlay}{nt}</div>{status_html}</div></div>'
            f'<div class="cap-bar">MOCKUP · fixture data · {e(caption)}</div>{TREE_JS}</body></html>')

# ---- chart stand-ins (pure SVG, theme coloured) -------------------------------------------------
PAL = ['var(--c1)', 'var(--c2)', 'var(--c3)', 'var(--c4)', 'var(--c5)', 'var(--c6)', 'var(--c7)', 'var(--c8)']

def bars(vals, w=320, h=150, labels=None, colour=0, stacked=None):
    m = max(vals) or 1
    n = len(vals); bw = (w - 30) / n
    out = [f'<div style="display:flex;flex-direction:column;height:100%;width:100%"><svg viewBox="0 0 {w} {h}" style="width:100%;flex:1;min-height:0" preserveAspectRatio="none">']
    for i in range(1, 4):
        y = 10 + (h - 10) * i / 4
        out.append(f'<line x1="26" x2="{w}" y1="{y:.0f}" y2="{y:.0f}" stroke="var(--line)" stroke-width="1"/>')
    for i, v in enumerate(vals):
        bh = (h - 10) * v / m
        x = 28 + i * bw + bw * .15
        out.append(f'<rect x="{x:.1f}" y="{h-bh:.1f}" width="{bw*.7:.1f}" height="{bh:.1f}" rx="2" fill="{PAL[colour]}" stroke="none"/>')
    out.append('</svg>')
    if labels:
        out.append('<div style="display:flex;padding-left:8%;font-size:10.5px;color:var(--muted)">' + ''.join(f'<span style="flex:1;text-align:center">{e(l)}</span>' for l in labels) + '</div>')
    out.append('</div>')
    return ''.join(out)

def lines(series, w=320, h=150, area=False):
    allv = [v for s in series for v in s]; m = max(allv) or 1
    out = [f'<svg viewBox="0 0 {w} {h+20}" style="width:100%;height:100%" preserveAspectRatio="none">']
    for i in range(1, 4):
        y = 10 + (h - 10) * i / 4
        out.append(f'<line x1="26" x2="{w}" y1="{y:.0f}" y2="{y:.0f}" stroke="var(--line)"/>')
    for k, s in enumerate(series):
        pts = [(28 + i * (w - 34) / (len(s) - 1), h - (h - 10) * v / m) for i, v in enumerate(s)]
        d = 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in pts)
        if area:
            out.append(f'<path d="{d} L{pts[-1][0]:.1f},{h} L{pts[0][0]:.1f},{h} Z" fill="{PAL[k]}" opacity=".18" stroke="none"/>')
        out.append(f'<path d="{d}" stroke="{PAL[k]}" stroke-width="2" fill="none"/>')
    out.append('</svg>')
    return ''.join(out)

def donut(vals, size=130):
    import math
    tot = sum(vals); a0 = -math.pi / 2; r = 52; c = 65; out = [f'<svg viewBox="0 0 130 130" style="width:{size}px;height:{size}px">']
    for i, v in enumerate(vals):
        a1 = a0 + 2 * math.pi * v / tot
        x0, y0, x1, y1 = c + r * math.cos(a0), c + r * math.sin(a0), c + r * math.cos(a1), c + r * math.sin(a1)
        big = 1 if a1 - a0 > math.pi else 0
        out.append(f'<path d="M{x0:.1f},{y0:.1f} A{r},{r} 0 {big} 1 {x1:.1f},{y1:.1f}" stroke="{PAL[i]}" stroke-width="20" fill="none"/>')
        a0 = a1
    out.append('</svg>')
    return ''.join(out)

def legend(names):
    return '<div class="lg">' + ''.join(f'<span><i style="background:{PAL[i]}"></i>{e(n)}</span>' for i, n in enumerate(names)) + '</div>'

def kpi(label, value, delta='', good=True):
    c = 'var(--ok)' if good else 'var(--danger)'
    return (f'<div style="display:flex;flex-direction:column;gap:2px"><div class="sub" style="color:var(--muted);font-size:12px">{e(label)}</div>'
            f'<div style="font-size:30px;font-weight:700;letter-spacing:-.5px">{e(value)}</div>'
            f'<div style="font-size:12px;color:{c}">{e(delta)}</div></div>')
