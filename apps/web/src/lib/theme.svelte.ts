/**
 * Theme: auto (follows the device's light/dark setting), light, dark or red (night vision).
 * Kept in this browser (localStorage); applied as data-theme on <html> (see @indica/ui/theme.css).
 */

export type ThemeChoice = 'auto' | 'light' | 'dark' | 'red';

const KEY = 'indica.theme';
const dark = typeof matchMedia === 'function' ? matchMedia('(prefers-color-scheme: dark)') : null;

function stored(): ThemeChoice {
  const value = typeof localStorage === 'undefined' ? null : localStorage.getItem(KEY);
  return value === 'light' || value === 'dark' || value === 'red' ? value : 'auto';
}

class Theme {
  choice = $state<ThemeChoice>(stored());
  #systemDark = $state(dark?.matches ?? true);

  constructor() {
    dark?.addEventListener('change', (event) => (this.#systemDark = event.matches));
  }

  /** The theme in effect: auto resolved to light or dark. */
  get applied(): 'light' | 'dark' | 'red' {
    if (this.choice === 'auto') return this.#systemDark ? 'dark' : 'light';
    return this.choice;
  }

  set(choice: ThemeChoice) {
    this.choice = choice;
    localStorage.setItem(KEY, choice);
  }
}

export const theme = new Theme();
