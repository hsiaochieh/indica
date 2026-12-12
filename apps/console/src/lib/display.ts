import { api } from './api';
import { showError } from './errors';
import { consoleState as app } from './state.svelte';
import type { DisplayState, Theme } from './types';

const LAST_DAY_THEME = 'indica.lastDayTheme';

/** Change display settings; the new state also arrives over the event stream. */
export async function updateDisplay(update: Partial<Omit<DisplayState, 'hardwareBacklight'>>) {
  try {
    app.display = await api.patch<DisplayState>('/display', update);
  } catch (error) {
    showError(error);
  }
}

/** The header's moon button: red theme on, or back to the theme used before. */
export function toggleNightMode(): void {
  if (app.theme === 'red') {
    const previous = (localStorage.getItem(LAST_DAY_THEME) as Theme | null) ?? 'dark';
    void updateDisplay({ theme: previous });
  } else {
    localStorage.setItem(LAST_DAY_THEME, app.theme);
    void updateDisplay({ theme: 'red' });
  }
}
