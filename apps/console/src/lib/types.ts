// Mirrors backend/src/indica/console/models.py (JSON, camelCase).

export type ServiceId = 'phd2' | 'indi' | 'web';
export type ServiceState = 'running' | 'starting' | 'degraded' | 'stopped' | 'failed';
export type Phd2AppState =
  | 'Stopped'
  | 'Selected'
  | 'Calibrating'
  | 'Guiding'
  | 'LostLock'
  | 'Paused'
  | 'Looping';

export interface ServiceDetail {
  phd2State?: Phd2AppState | null;
  rmsArcsec?: number | null;
  driversRunning?: number | null;
  driversTotal?: number | null;
  failingDriver?: string | null;
  clients?: number | null;
}

export interface Service {
  id: ServiceId;
  installed: boolean;
  state: ServiceState;
  since: string;
  version: string;
  detail: ServiceDetail;
  logTail: string[];
}

export interface Vitals {
  cpuTempC: number;
  load1: number;
  memUsedMb: number;
  memTotalMb: number;
  diskUsedGb: number;
  diskTotalGb: number;
  uptimeS: number;
}

export interface AccessInfo {
  hostname: string;
  mode: 'wifi' | 'ethernet' | 'hotspot' | 'offline';
  urls: string[];
  hotspotSsid?: string | null;
  hotspotPassword?: string | null;
}

export interface Status {
  services: Service[];
  vitals: Vitals;
  access: AccessInfo;
}

export interface Ipv4Config {
  method: 'auto' | 'manual';
  address?: string | null;
  prefix?: number | null;
  gateway?: string | null;
  dns: string[];
}

export interface Connection {
  id: string;
  kind: 'wifi' | 'ethernet';
  name: string;
  connected: boolean;
  signal?: number | null;
  address?: string | null;
  prefix?: number | null;
  gateway?: string | null;
  ipv4: Ipv4Config;
}

export interface WifiNetwork {
  ssid: string;
  signal: number;
  secure: boolean;
  saved: boolean;
  connected: boolean;
}

export interface HotspotClient {
  mac: string;
  ip?: string | null;
  name?: string | null;
  signalDbm?: number | null;
  connectedS?: number | null;
}

export interface Hotspot {
  clients: HotspotClient[];
  enabled: boolean;
  auto: boolean;
  ssid: string;
  password: string;
  address: string;
}

export interface NetworkState {
  connections: Connection[];
  networks: WifiNetwork[];
  scanning: boolean;
  hotspot: Hotspot;
}

export type Theme = 'light' | 'dark' | 'red';
export type Orientation = 'portrait' | 'portrait-flipped';
export type Language = 'en' | 'zh-TW';

export interface DisplayState {
  theme: Theme;
  brightness: number;
  redBrightness: number;
  timeoutS: number;
  orientation: Orientation;
  language: Language;
  hardwareBacklight: boolean;
}

export interface Release {
  version: string;
  date: string;
  channel: 'stable' | 'beta';
  phd2: string;
  indi: string;
  notes: string;
  installed: boolean;
  latest: boolean;
}

export interface UpdatesState {
  installed: string;
  releases: Release[];
  systemPackages: number;
  lastChecked: string | null;
  online: boolean;
}

export interface About {
  indica: string;
  phd2: string;
  indi: string;
  os: string;
  board: string;
  ramMb: number;
  hostname: string;
}

export interface JobStep {
  id: string;
  state: 'pending' | 'running' | 'done' | 'failed';
}

export interface Job {
  id: string;
  kind: 'update-release' | 'update-system' | 'factory-reset';
  state: 'running' | 'done' | 'failed';
  steps: JobStep[];
  log: string[];
  rebootRequired: boolean;
  error?: string | null;
}

export interface PowerEvent {
  action: 'reboot' | 'shutdown';
  state: 'started' | 'done' | 'failed';
}
