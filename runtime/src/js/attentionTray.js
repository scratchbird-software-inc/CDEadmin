/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The tray item and desktop notifications of the user dashboard (docs/USER_DASHBOARD.md
// section 6). The page decides what to say (what a locked dashboard may reveal is already
// settled by the time it gets here); this only shows it, and refuses anything that is not
// the plain shape it expects. The tray shows the worst unacknowledged severity as a colour
// and the unread count; a notification is raised for a warning or critical item.
//
// Linux is built and checked here. Windows and macOS use the same Electron calls, but their
// behaviour belongs to the platform teams to qualify.

import zlib from 'zlib';

export const COLOURS = Object.freeze({
  none: [96, 125, 139], info: [66, 133, 244], warning: [245, 166, 35], critical: [217, 48, 37],
});
const SEVERITIES = new Set(['info', 'warning', 'critical']);
const CONTROL = /[\u0000-\u001f\u007f]/;

function crc32(buffer) {
  let crc = 0xffffffff;
  for (let i = 0; i < buffer.length; i += 1) {
    crc ^= buffer[i];
    for (let bit = 0; bit < 8; bit += 1) crc = (crc >>> 1) ^ (0xedb88320 & -(crc & 1));
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function chunk(type, data) {
  const body = Buffer.concat([Buffer.from(type, 'ascii'), data]);
  const out = Buffer.alloc(body.length + 8);
  out.writeUInt32BE(data.length, 0);
  body.copy(out, 4);
  out.writeUInt32BE(crc32(body), body.length + 4);
  return out;
}

// A filled round dot as a PNG, with no image library: the tray's whole icon set.
export function dotPng([red, green, blue], size = 16) {
  const radius = size / 2 - 1;
  const rows = [];
  for (let y = 0; y < size; y += 1) {
    const row = Buffer.alloc(1 + size * 4);          // filter byte 0, then RGBA
    for (let x = 0; x < size; x += 1) {
      const inside = (x + 0.5 - size / 2) ** 2 + (y + 0.5 - size / 2) ** 2 <= radius * radius;
      row.set([red, green, blue, inside ? 255 : 0], 1 + x * 4);
    }
    rows.push(row);
  }
  const header = Buffer.alloc(13);
  header.writeUInt32BE(size, 0);
  header.writeUInt32BE(size, 4);
  header.set([8, 6, 0, 0, 0], 8);                    // 8-bit RGBA
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', header), chunk('IDAT', zlib.deflateSync(Buffer.concat(rows))), chunk('IEND', Buffer.alloc(0)),
  ]);
}

function plainText(value, limit) {
  return typeof value === 'string' && value.length > 0 && value.length <= limit && !CONTROL.test(value);
}

// {worst, unread, tooltip}, or null when it is not that shape.
export function validateStatus(status) {
  if (!status || typeof status !== 'object') return null;
  const {worst, unread, tooltip} = status;
  if (worst !== null && !SEVERITIES.has(worst)) return null;
  if (!Number.isInteger(unread) || unread < 0 || unread > 9999) return null;
  if (!plainText(tooltip, 120)) return null;
  return {worst, unread, tooltip};
}

// {severity, title, body}, or null. Only a warning or critical item is worth a notification.
export function validateNotification(notification) {
  if (!notification || typeof notification !== 'object') return null;
  const {severity, title, body} = notification;
  if (severity !== 'warning' && severity !== 'critical') return null;
  if (!plainText(title, 80) || !plainText(body, 200)) return null;
  return {severity, title, body};
}

export function setupAttentionTray({
  ipcMain, Tray, Notification, nativeImage, getWindow = () => null, platform = process.platform,
}) {
  let tray = null;
  let disabled = false;
  const images = {};

  const image = (worst) => {
    const key = worst || 'none';
    if (!images[key]) images[key] = nativeImage.createFromBuffer(dotPng(COLOURS[key]));
    return images[key];
  };
  const show = () => {
    const window = getWindow();
    if (!window || window.isDestroyed?.()) return;
    if (window.isMinimized?.()) window.restore();
    window.show();
    window.focus();
  };

  ipcMain.on('attention:status', (_event, raw) => {
    const status = validateStatus(raw);
    if (!status || disabled) return;
    try {
      if (!tray) {
        tray = new Tray(image(status.worst));
        tray.on?.('click', show);
      }
      tray.setImage(image(status.worst));
      tray.setToolTip(status.unread > 0 ? `${status.tooltip} (${status.unread})` : status.tooltip);
      if (platform === 'darwin' && typeof tray.setTitle === 'function') {
        tray.setTitle(status.unread > 0 ? String(status.unread) : '');
      }
    } catch {
      disabled = true;       // a desktop with no tray: carry on without one
    }
  });

  ipcMain.on('attention:notify', (_event, raw) => {
    const notification = validateNotification(raw);
    if (!notification || (Notification.isSupported && !Notification.isSupported())) return;
    const shown = new Notification({
      title: notification.title, body: notification.body,
      urgency: notification.severity === 'critical' ? 'critical' : 'normal',
    });
    shown.on?.('click', show);
    shown.show();
  });

  return {tray: () => tray};
}
