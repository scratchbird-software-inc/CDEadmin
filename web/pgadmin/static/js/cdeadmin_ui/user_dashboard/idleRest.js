/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Resting on the dashboard after the user has been idle
// (docs/USER_DASHBOARD.md section 3, and the owner's answer that Studio rests after
// 10 minutes by default). Idle means no pointer press, key, wheel or touch in the
// window. The check runs on a coarse interval and fires once per idle spell.

import {useEffect, useRef} from 'react';

export const DEFAULT_IDLE_REST_MINUTES = 10;
export const CHECK_MILLISECONDS = 15000;
export const ACTIVITY_EVENTS = Object.freeze(['pointerdown', 'keydown', 'wheel', 'touchstart']);

// Whether the user has been idle for `minutes` as of `now` (milliseconds).
export function isIdle(lastActivity, now, minutes) {
  if (!Number.isFinite(minutes) || minutes <= 0) return false;
  return now - lastActivity >= minutes * 60 * 1000;
}

// The configured minutes, or the default; zero or a negative number turns it off.
export function idleRestMinutes(settings) {
  const value = settings?.global?.idle_rest_minutes;
  if (value === undefined || value === null || value === '') return DEFAULT_IDLE_REST_MINUTES;
  const minutes = Number(value);
  return Number.isFinite(minutes) ? minutes : DEFAULT_IDLE_REST_MINUTES;
}

export function useIdleRest({
  enabled, minutes, onIdle, target = typeof window === 'undefined' ? null : window,
  now = Date.now, checkMilliseconds = CHECK_MILLISECONDS,
  setIntervalFn = setInterval, clearIntervalFn = clearInterval,
}) {
  const last = useRef(now());
  const fired = useRef(false);
  const callback = useRef(onIdle);
  callback.current = onIdle;

  useEffect(() => {
    if (!enabled || !target || !(minutes > 0)) return undefined;
    last.current = now();
    fired.current = false;
    const touch = () => {
      last.current = now();
      fired.current = false;
    };
    ACTIVITY_EVENTS.forEach((name) => target.addEventListener(name, touch, true));
    const timer = setIntervalFn(() => {
      if (!fired.current && isIdle(last.current, now(), minutes)) {
        fired.current = true;
        callback.current?.();
      }
    }, checkMilliseconds);
    return () => {
      ACTIVITY_EVENTS.forEach((name) => target.removeEventListener(name, touch, true));
      clearIntervalFn(timer);
    };
  }, [enabled, minutes, target, now, checkMilliseconds, setIntervalFn, clearIntervalFn]);
}
