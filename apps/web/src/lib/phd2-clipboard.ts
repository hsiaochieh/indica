// Copy and paste between this device and PHD2's desktop (noVNC). See docs/phd2.md.
import type RFB from '@novnc/novnc';
import { api } from './api';

// X11 keysyms.
const CONTROL = 0xffe3;
const ALT = 0xffe9;

/** Copy to this device's clipboard. Call from a click: browsers require one. */
export async function copyToDevice(text: string, parent: HTMLElement): Promise<boolean> {
  if (navigator.clipboard) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Not allowed: try the old way.
    }
  }
  // The Pi serves plain HTTP, where navigator.clipboard does not exist.
  const area = document.createElement('textarea');
  area.value = text;
  area.readOnly = true; // no on-screen keyboard
  area.style.cssText = 'position:absolute;opacity:0;font-size:16px';
  parent.append(area);
  area.select();
  const ok = document.execCommand('copy');
  area.remove();
  return ok;
}

/**
 * Ctrl or Cmd with V, C, X and A on PHD2's picture, and pasting for the clipboard panel.
 *
 * Ctrl+V pastes the newest copy: the device's, or PHD2's own if something was copied there since
 * the page last had the focus (the device's clipboard cannot have changed in between).
 */
export class Phd2Clipboard {
  #rfb: () => RFB | undefined;
  #catcher: HTMLTextAreaElement;
  #onerror: () => void;
  #held = new Set<string>();
  #phd2Newest = false;
  #pasting = false;
  #giveUp: ReturnType<typeof setTimeout> | undefined;
  #stop = new AbortController();

  /** `catcher` is an invisible text field: Safari sends paste events only to editable elements. */
  constructor(options: {
    rfb: () => RFB | undefined;
    screen: HTMLElement;
    catcher: HTMLTextAreaElement;
    onerror: () => void;
  }) {
    this.#rfb = options.rfb;
    this.#catcher = options.catcher;
    this.#onerror = options.onerror;
    const { signal } = this.#stop;
    // Capture: before noVNC, which swallows every key.
    window.addEventListener('keydown', (e) => this.#track(e, true), { capture: true, signal });
    window.addEventListener('keyup', (e) => this.#track(e, false), { capture: true, signal });
    window.addEventListener('blur', () => this.#left(), { signal });
    for (const type of ['copy', 'cut']) {
      document.addEventListener(type, () => (this.#phd2Newest = false), { signal });
    }
    options.screen.addEventListener('keydown', (e) => this.#keydown(e), { capture: true, signal });
    options.catcher.addEventListener('paste', (e) => this.#caught(e), { signal });
  }

  destroy(): void {
    clearTimeout(this.#giveUp);
    this.#stop.abort();
  }

  /** Paste into the field selected in PHD2. False if PHD2's clipboard could not be set. */
  async paste(text: string): Promise<boolean> {
    text = text.replace(/[\r\n]+$/, ''); // PHD2's fields are single lines
    if (text) {
      try {
        await api.put('/phd2/clipboard', { text });
      } catch {
        return false;
      }
    }
    this.#pressCtrl('v');
    return true;
  }

  #track(e: KeyboardEvent, down: boolean): void {
    if (!/^(Control|Meta)/.test(e.code)) return;
    if (down) this.#held.add(e.code);
    else this.#held.delete(e.code);
  }

  #left(): void {
    this.#held.clear();
    this.#phd2Newest = false;
  }

  #keydown(e: KeyboardEvent): void {
    if (e.ctrlKey === e.metaKey || e.altKey || e.shiftKey) return;
    const key = e.key.toLowerCase();
    if (key === 'c' || key === 'x') this.#phd2Newest = true;
    if (key === 'v') {
      e.stopImmediatePropagation();
      if (this.#pasting || e.repeat) {
        e.preventDefault();
      } else if (this.#phd2Newest) {
        e.preventDefault();
        this.#pressCtrl('v');
      } else {
        // Let the browser paste into the catcher: the only way to read the device's clipboard.
        this.#pasting = true;
        this.#catcher.value = '';
        this.#catcher.focus({ preventScroll: true });
        this.#giveUp = setTimeout(() => void this.#finish(''), 300);
      }
    } else if (e.metaKey && ['a', 'c', 'x'].includes(key)) {
      // Mac: PHD2 runs on Linux and expects Ctrl.
      e.preventDefault();
      e.stopImmediatePropagation();
      this.#pressCtrl(key);
    }
  }

  #caught(e: ClipboardEvent): void {
    e.preventDefault();
    if (this.#pasting) void this.#finish(e.clipboardData?.getData('text/plain') ?? '');
  }

  async #finish(text: string): Promise<void> {
    clearTimeout(this.#giveUp);
    this.#rfb()?.focus({ preventScroll: true }); // at once, so noVNC sees the keys being released
    if (!(await this.paste(text))) this.#onerror();
    this.#pasting = false;
  }

  /** Ctrl+key in PHD2, whatever modifiers are held here, which are then put back. */
  #pressCtrl(key: string): void {
    const rfb = this.#rfb();
    if (!rfb) return;
    // noVNC has already sent a held Cmd, as Alt.
    for (const code of ['MetaLeft', 'MetaRight']) rfb.sendKey(ALT, code, false);
    rfb.sendKey(CONTROL, 'ControlLeft', true);
    rfb.sendKey(key.charCodeAt(0), `Key${key.toUpperCase()}`);
    rfb.sendKey(CONTROL, 'ControlLeft', false);
    for (const code of this.#held) rfb.sendKey(code.startsWith('Control') ? CONTROL : ALT, code, true);
  }
}
