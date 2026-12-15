/**
 * Live console state, fed by the console API's event stream (/api/events).
 * The server sends full snapshots on connect, then every change, so the UI never polls.
 */
import type {
  DisplayState,
  Job,
  NetworkState,
  PowerEvent,
  Status,
  Theme,
  UpdatesState,
} from './types';

class ConsoleState {
  status = $state<Status | null>(null);
  network = $state<NetworkState | null>(null);
  display = $state<DisplayState | null>(null);
  updates = $state<UpdatesState | null>(null);
  jobs = $state<Record<string, Job>>({});
  power = $state<PowerEvent | null>(null);
  connected = $state(false);
  /** Screen blanked (timeout or the header's screen-off button); the first tap wakes it. */
  asleep = $state(false);
  /** Last tap or key press (ms), for the screen timeout. */
  lastActivity = Date.now();

  #socket: WebSocket | null = null;
  #retry = 0;

  /** True while PHD2 is calibrating or guiding: actions that interrupt it ask first. */
  get phd2Busy(): boolean {
    const phd2 = this.status?.services.find((s) => s.id === 'phd2');
    return (
      phd2?.state === 'running' &&
      (phd2.detail.phd2State === 'Guiding' || phd2.detail.phd2State === 'Calibrating')
    );
  }

  get theme(): Theme {
    return this.display?.theme ?? 'dark';
  }

  /** True while an update or reset runs; the screen stays awake. */
  get jobRunning(): boolean {
    return Object.values(this.jobs).some((j) => j.state === 'running');
  }

  connect(): void {
    const scheme = location.protocol === 'https:' ? 'wss' : 'ws';
    const socket = new WebSocket(`${scheme}://${location.host}/api/events`);
    this.#socket = socket;
    socket.onopen = () => {
      this.connected = true;
      this.#retry = 0;
    };
    socket.onmessage = (message) => this.#apply(JSON.parse(message.data));
    socket.onclose = () => {
      this.connected = false;
      if (this.#socket !== socket) return;
      const delay = Math.min(10_000, 500 * 2 ** this.#retry++);
      setTimeout(() => this.connect(), delay);
    };
  }

  #apply(event: { type: string; data: unknown }): void {
    switch (event.type) {
      case 'status':
        this.status = event.data as Status;
        break;
      case 'network':
        this.network = event.data as NetworkState;
        break;
      case 'display':
        this.display = event.data as DisplayState;
        break;
      case 'updates':
        this.updates = event.data as UpdatesState;
        break;
      case 'job': {
        const job = event.data as Job;
        this.jobs[job.id] = job;
        break;
      }
      case 'power': {
        const power = event.data as PowerEvent;
        this.power = power.state === 'started' ? power : null;
        break;
      }
      case 'screen':
        // The console API woke the panel on a touch (the browser gets no input while it is off).
        if ((event.data as { on: boolean }).on && this.asleep) {
          this.lastActivity = Date.now();
          this.asleep = false;
        }
        break;
    }
  }
}

export const consoleState = new ConsoleState();
