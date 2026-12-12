import { toasts } from '@indica/ui';
import { m } from '#lib/paraglide/messages.js';
import { ApiFailure } from './api';

type Params = Record<string, unknown>;
const s = (v: unknown) => String(v ?? '');

const messages: Record<string, (p: Params) => string> = {
  'connection.lost': () => m.error_connection_lost(),
  'request.invalid': () => m.error_request_invalid(),
  'network.auth_failed': (p) => m.error_network_auth_failed({ ssid: s(p.ssid) }),
  'network.password_required': () => m.error_network_password_required(),
  'network.password_too_short': (p) => m.error_network_password_too_short({ min: s(p.min) }),
  'network.not_found': (p) => m.error_network_not_found({ ssid: s(p.ssid) }),
  'network.invalid_address': () => m.error_network_invalid_address(),
  'network.gateway_outside_subnet': () => m.error_network_gateway_outside_subnet(),
  'system.offline': () => m.error_system_offline(),
  'system.job_running': () => m.error_system_job_running(),
  'system.up_to_date': () => m.error_system_up_to_date(),
  'service.not_installed': () => m.error_service_not_installed(),
  'service.restart_failed': () => m.error_service_restart_failed(),
  'network.connect_failed': () => m.error_network_connect_failed(),
  'network.command_failed': () => m.error_network_command_failed(),
  'network.not_saved': (p) => m.error_network_not_saved({ ssid: s(p.ssid) }),
  'network.connection_not_found': () => m.error_network_connection_not_found(),
  'network.cannot_disconnect_ethernet': () => m.error_network_cannot_disconnect_ethernet(),
};

/** The translated message for an error from the API (or anything else thrown). */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiFailure) {
    const translate = messages[error.code];
    return translate ? translate(error.params) : m.error_generic({ code: error.code });
  }
  return m.error_generic({ code: String(error) });
}

/** Show an error as a toast. */
export function showError(error: unknown): void {
  toasts.push(errorMessage(error), 'error');
}
