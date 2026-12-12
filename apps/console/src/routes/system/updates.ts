import { api, ApiFailure } from '#lib/api.ts';
import { showError } from '#lib/errors.ts';
import type { Job } from '#lib/types.ts';

export type InstallRequest = { release: string } | { system: true };
export type InstallResult = { job: Job } | { busyState: string } | null;

/**
 * Start an update. While PHD2 is calibrating or guiding the API refuses with
 * `system.phd2_busy`; the caller then asks the user and retries with `force`.
 */
export async function install(request: InstallRequest, force = false): Promise<InstallResult> {
  try {
    return { job: await api.post<Job>('/system/updates/install', { ...request, force }) };
  } catch (error) {
    if (error instanceof ApiFailure && error.code === 'system.phd2_busy') {
      return { busyState: String(error.params.state ?? '') };
    }
    showError(error);
    return null;
  }
}
