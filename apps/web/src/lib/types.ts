/** API types of the web backend (camelCase JSON). */

export type Phd2State = 'Stopped' | 'Selected' | 'Calibrating' | 'Guiding' | 'LostLock' | 'Paused' | 'Looping';

export interface Phd2Status {
  /** PHD2's state, or null when PHD2 does not answer. */
  state: Phd2State | null;
  /** Whether PHD2's desktop (VNC) is reachable. */
  desktop: boolean;
}
