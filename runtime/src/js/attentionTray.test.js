import test from 'node:test';
import assert from 'node:assert/strict';
import zlib from 'zlib';
import {COLOURS, dotPng, setupAttentionTray, validateNotification, validateStatus} from './attentionTray.js';

function fakes({trayFails = false, supported = true} = {}) {
  const handlers = {};
  const log = {trays: [], notifications: [], shown: 0};
  class Tray {
    constructor(icon) {
      if (trayFails) throw new Error('no tray on this desktop');
      this.icon = icon; this.calls = []; this.listeners = {}; log.trays.push(this);
    }
    on(name, fn) { this.listeners[name] = fn; }
    setImage(icon) { this.icon = icon; }
    setToolTip(text) { this.tip = text; }
    setTitle(text) { this.title = text; }
  }
  class Notification {
    static isSupported() { return supported; }
    constructor(options) { this.options = options; this.listeners = {}; log.notifications.push(this); }
    on(name, fn) { this.listeners[name] = fn; }
    show() { log.shown += 1; }
  }
  const window = {minimized: true, shown: 0, focused: 0, restored: 0,
    isDestroyed: () => false, isMinimized() { return this.minimized; },
    restore() { this.restored += 1; this.minimized = false; }, show() { this.shown += 1; }, focus() { this.focused += 1; }};
  const nativeImage = {createFromBuffer: (buffer) => ({buffer})};
  const ipcMain = {on: (name, fn) => { handlers[name] = fn; }};
  return {handlers, log, window, setup: (extra = {}) => setupAttentionTray({
    ipcMain, Tray, Notification, nativeImage, getWindow: () => window, ...extra})};
}

test('the tray icon is a real PNG of the right colour', () => {
  const png = dotPng(COLOURS.critical);
  assert.deepEqual([...png.subarray(0, 8)], [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  assert.equal(png.readUInt32BE(16), 16);
  assert.equal(png.readUInt32BE(20), 16);
  const idat = png.indexOf('IDAT');
  const length = png.readUInt32BE(idat - 4);
  const raw = zlib.inflateSync(png.subarray(idat + 4, idat + 4 + length));
  const centre = 1 + (8 * (1 + 16 * 4)) + 8 * 4;       // row 8, column 8 (each row: filter byte + 16 RGBA pixels)
  assert.deepEqual([...raw.subarray(centre - 1 + 0, centre + 3)].slice(1), [...COLOURS.critical]);
  assert.equal(raw[1 + 3], 0);                          // the corner is transparent
});

test('the tray shows the worst severity as a colour, the unread count, and follows changes', () => {
  const {handlers, log, setup} = fakes();
  setup();
  handlers['attention:status']({}, {worst: 'warning', unread: 2, tooltip: 'Studio: 2 need attention'});
  assert.equal(log.trays.length, 1);
  assert.equal(log.trays[0].tip, 'Studio: 2 need attention (2)');
  const warning = log.trays[0].icon;
  handlers['attention:status']({}, {worst: 'critical', unread: 3, tooltip: 'Studio'});
  assert.equal(log.trays.length, 1);                      // one tray item, reused
  assert.notDeepEqual(log.trays[0].icon.buffer, warning.buffer);
  handlers['attention:status']({}, {worst: null, unread: 0, tooltip: 'Studio'});
  assert.equal(log.trays[0].tip, 'Studio');                // no count when nothing is unread
});

test('a click on the tray brings the window back', () => {
  const {handlers, log, window, setup} = fakes();
  setup();
  handlers['attention:status']({}, {worst: null, unread: 0, tooltip: 'Studio'});
  log.trays[0].listeners.click();
  assert.deepEqual([window.restored, window.shown, window.focused], [1, 1, 1]);
});

test('only a plain status and a plain notification are accepted', () => {
  assert.equal(validateStatus({worst: 'urgent', unread: 1, tooltip: 'x'}), null);
  assert.equal(validateStatus({worst: 'info', unread: -1, tooltip: 'x'}), null);
  assert.equal(validateStatus({worst: 'info', unread: 1.5, tooltip: 'x'}), null);
  assert.equal(validateStatus({worst: 'info', unread: 1, tooltip: 'two\nlines'}), null);
  assert.equal(validateStatus({worst: 'info', unread: 1, tooltip: 'x'.repeat(121)}), null);
  assert.equal(validateStatus(null), null);
  assert.deepEqual(validateStatus({worst: null, unread: 0, tooltip: 'Studio', extra: 1}), {worst: null, unread: 0, tooltip: 'Studio'});
  assert.equal(validateNotification({severity: 'info', title: 'Studio', body: 'x'}), null);      // not worth a notification
  assert.equal(validateNotification({severity: 'warning', title: '', body: 'x'}), null);
  assert.equal(validateNotification({severity: 'warning', title: 'Studio', body: 'a\u0007b'}), null);
  assert.deepEqual(validateNotification({severity: 'critical', title: 'Studio', body: 'Orders dropped', x: 1}),
    {severity: 'critical', title: 'Studio', body: 'Orders dropped'});
  const {handlers, log, setup} = fakes();
  setup();
  handlers['attention:status']({}, {worst: 'bogus', unread: 1, tooltip: 'x'});
  handlers['attention:notify']({}, {severity: 'info', title: 'Studio', body: 'x'});
  assert.equal(log.trays.length, 0);
  assert.equal(log.notifications.length, 0);
});

test('a warning notification is shown, a critical one is urgent, and a click returns to the window', () => {
  const {handlers, log, window, setup} = fakes();
  setup();
  handlers['attention:notify']({}, {severity: 'warning', title: 'Studio', body: 'Orders dropped'});
  handlers['attention:notify']({}, {severity: 'critical', title: 'Studio', body: 'Billing failed'});
  assert.equal(log.shown, 2);
  assert.deepEqual(log.notifications.map((n) => n.options.urgency), ['normal', 'critical']);
  assert.equal(log.notifications[0].options.body, 'Orders dropped');
  log.notifications[0].listeners.click();
  assert.equal(window.focused, 1);
});

test('a desktop with no tray or no notifications carries on without them', () => {
  const noTray = fakes({trayFails: true});
  noTray.setup();
  assert.doesNotThrow(() => noTray.handlers['attention:status']({}, {worst: 'warning', unread: 1, tooltip: 'Studio'}));
  assert.doesNotThrow(() => noTray.handlers['attention:status']({}, {worst: 'warning', unread: 1, tooltip: 'Studio'}));
  const none = fakes({supported: false});
  none.setup();
  none.handlers['attention:notify']({}, {severity: 'warning', title: 'Studio', body: 'x'});
  assert.equal(none.log.notifications.length, 0);
});

test('macOS shows the unread count beside the tray item', () => {
  const {handlers, log, setup} = fakes();
  setup({platform: 'darwin'});
  handlers['attention:status']({}, {worst: 'warning', unread: 4, tooltip: 'Studio'});
  assert.equal(log.trays[0].title, '4');
});
