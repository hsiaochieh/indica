import { m } from '#lib/paraglide/messages.js';
import { getLocale } from '#lib/paraglide/runtime.js';
import type { Phd2AppState, ServiceId, ServiceState } from './types';

export function duration(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);
  const days = Math.floor(hours / 24);
  if (days > 0) return m.duration_dh({ d: String(days), h: String(hours % 24) });
  if (hours > 0) return m.duration_hm({ h: String(hours), m: String(minutes % 60) });
  if (minutes === 0) return m.duration_lt_m();
  return m.duration_m({ m: String(minutes) });
}

/** "2 minutes ago", in the console's language. */
export function ago(iso: string, now = Date.now()): string {
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  const rtf = new Intl.RelativeTimeFormat(getLocale(), { numeric: 'auto' });
  const abs = Math.abs(seconds);
  if (abs < 60) return rtf.format(seconds, 'second');
  if (abs < 3600) return rtf.format(Math.round(seconds / 60), 'minute');
  if (abs < 86400) return rtf.format(Math.round(seconds / 3600), 'hour');
  return rtf.format(Math.round(seconds / 86400), 'day');
}

export function clock(date: Date): string {
  return new Intl.DateTimeFormat(getLocale(), {
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).format(date);
}

export function dateTime(iso: string): string {
  return new Intl.DateTimeFormat(getLocale(), { dateStyle: 'medium', timeStyle: 'short' }).format(
    new Date(iso),
  );
}

export function number(value: number, digits = 1): string {
  return new Intl.NumberFormat(getLocale(), {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

export function serviceName(id: ServiceId): string {
  return { phd2: m.service_phd2, indi: m.service_indi, web: m.service_web }[id]();
}

export function serviceState(state: ServiceState): string {
  return {
    running: m.state_running,
    starting: m.state_starting,
    degraded: m.state_degraded,
    stopped: m.state_stopped,
    failed: m.state_failed,
  }[state]();
}

export function serviceTone(state: ServiceState): 'ok' | 'busy' | 'warn' | 'bad' | 'off' {
  return ({ running: 'ok', starting: 'busy', degraded: 'warn', stopped: 'off', failed: 'bad' } as const)[
    state
  ];
}

export function phd2State(state: Phd2AppState): string {
  return {
    Stopped: m.phd2_stopped,
    Selected: m.phd2_selected,
    Calibrating: m.phd2_calibrating,
    Guiding: m.phd2_guiding,
    LostLock: m.phd2_lost_lock,
    Paused: m.phd2_paused,
    Looping: m.phd2_looping,
  }[state]();
}

/** The Wi-Fi QR code payload phones understand; special characters must be escaped. */
export function wifiQr(ssid: string, password: string): string {
  const escape = (v: string) => v.replace(/([\\;,:"])/g, '\\$1');
  return `WIFI:T:WPA;S:${escape(ssid)};P:${escape(password)};;`;
}
