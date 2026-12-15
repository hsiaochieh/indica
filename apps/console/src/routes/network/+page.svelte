<script lang="ts">
  import Cable from '@lucide/svelte/icons/cable';
  import Lock from '@lucide/svelte/icons/lock';
  import RefreshCw from '@lucide/svelte/icons/refresh-cw';
  import Smartphone from '@lucide/svelte/icons/smartphone';
  import { goto } from '$app/navigation';
  import { Button, ListRow, Section, Sheet, Switch, toasts } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { api } from '#lib/api.ts';
  import { showError } from '#lib/errors.ts';
  import { duration } from '#lib/format.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';
  import type { Connection, WifiNetwork } from '#lib/types.ts';
  import SignalIcon from '#lib/components/SignalIcon.svelte';

  const network = $derived(app.network);

  let disconnecting = $state<Connection | null>(null);
  let savedSheet = $state<WifiNetwork | null>(null);
  let confirmHotspot = $state(false);
  let busy = $state(false);
  // What the hotspot switches show while a change is being applied; null = show the real state.
  let pendingHotspot = $state<boolean | null>(null);
  let pendingAuto = $state<boolean | null>(null);

  function ipLine(c: Connection): string {
    const address = c.address ?? '';
    return c.ipv4.method === 'manual'
      ? m.network_ip_static({ address })
      : m.network_ip_dhcp({ address });
  }

  async function run(action: () => Promise<unknown>, success?: string) {
    busy = true;
    try {
      await action();
      if (success) toasts.push(success);
    } catch (error) {
      showError(error);
    } finally {
      busy = false;
    }
  }

  function choose(net: WifiNetwork) {
    if (net.connected) return;
    if (net.saved) savedSheet = net;
    else goto(`/network/wifi/${encodeURIComponent(net.ssid)}`);
  }

  async function disconnect() {
    const c = disconnecting;
    disconnecting = null;
    if (c) await run(() => api.post(`/network/connections/${encodeURIComponent(c.id)}/disconnect`));
  }

  async function connectSaved() {
    const net = savedSheet;
    savedSheet = null;
    if (net) {
      await run(
        () => api.post('/network/connect', { ssid: net.ssid }),
        m.network_connected_to({ ssid: net.ssid }),
      );
    }
  }

  async function forget() {
    const net = savedSheet;
    savedSheet = null;
    if (net) {
      await run(
        () => api.delete(`/network/saved/${encodeURIComponent(net.ssid)}`),
        m.network_forgot({ ssid: net.ssid }),
      );
    }
  }

  async function applyHotspot(enabled: boolean) {
    pendingHotspot = enabled;
    await run(() => api.patch('/network/hotspot', { enabled }));
    pendingHotspot = null;
  }

  function setHotspot(enabled: boolean) {
    if (enabled && network?.connections.some((c) => c.kind === 'wifi')) {
      confirmHotspot = true; // the switch stays off unless the user confirms
      return;
    }
    void applyHotspot(enabled);
  }

  async function setAuto(auto: boolean) {
    pendingAuto = auto;
    await run(() => api.patch('/network/hotspot', { auto }));
    pendingAuto = null;
  }
</script>

{#if network}
  <div class="flex flex-col gap-4 p-3">
    <Section title={m.network_connected()}>
      {#each network.connections as c (c.id)}
        <div class="flex flex-col gap-3 p-4 [&+&]:border-t [&+&]:border-border">
          <div class="flex items-center gap-2">
            {#if c.kind === 'wifi'}<SignalIcon signal={c.signal ?? 0} />{:else}<Cable
                class="size-4"
                aria-hidden="true"
              />{/if}
            <span class="flex-1 font-medium">{c.name}</span>
            <span class="text-sm text-muted">
              {c.kind === 'wifi' ? m.network_kind_wifi() : m.network_kind_ethernet()}
            </span>
          </div>
          <div class="text-sm">
            <p class="font-mono">{ipLine(c)}</p>
            {#if c.gateway}<p class="text-muted">{m.network_gateway({ gateway: c.gateway })}</p>{/if}
          </div>
          {#if c.kind === 'wifi'}
            <div class="flex gap-2">
              <Button class="flex-1" onclick={() => goto(`/network/ip/${encodeURIComponent(c.id)}`)}>
                {m.network_ip_settings()}
              </Button>
              <Button class="flex-1" disabled={busy} onclick={() => (disconnecting = c)}>
                {m.network_disconnect()}
              </Button>
            </div>
          {/if}
        </div>
      {:else}
        <p class="p-4 text-muted">{network.hotspot.enabled ? m.hotspot_title() : m.network_none_connected()}</p>
      {/each}
    </Section>

    <Section title={m.network_wifi_networks()}>
      {#snippet action()}
        <Button
          variant="ghost"
          class="min-h-10 px-2 text-sm"
          disabled={network.scanning || network.hotspot.enabled}
          onclick={() => run(() => api.post('/network/scan'))}
        >
          <RefreshCw class={['size-4', network.scanning && 'animate-spin']} aria-hidden="true" />
          {network.scanning ? m.network_scanning() : m.network_scan()}
        </Button>
      {/snippet}
      <ul class="divide-y divide-border">
        {#each network.networks as net (net.ssid)}
          <li>
            <ListRow
              label={net.ssid}
              sub={net.connected ? m.network_connected() : net.saved ? m.network_saved() : undefined}
              disabled={network.hotspot.enabled}
              chevron={!net.connected}
              onclick={net.connected ? undefined : () => choose(net)}
            >
              {#snippet leading()}<SignalIcon signal={net.signal} />{/snippet}
              {#snippet trailing()}
                {#if net.secure}
                  <Lock class="size-4 text-muted" aria-label={m.network_secured()} />
                {/if}
              {/snippet}
            </ListRow>
          </li>
        {/each}
      </ul>
    </Section>

    <Section title={m.hotspot_title()}>
      <div class="divide-y divide-border">
        <div class="flex min-h-14 items-center gap-3 ps-4 pe-2">
          <span class="flex-1">{m.hotspot_title()}</span>
          <Switch
            controlled
            checked={pendingHotspot ?? network.hotspot.enabled}
            label={m.hotspot_title()}
            disabled={busy}
            onchange={setHotspot}
          />
        </div>
        <div class="flex min-h-14 items-center gap-3 ps-4 pe-2">
          <span class="flex-1">{m.hotspot_auto()}</span>
          <Switch
            controlled
            checked={pendingAuto ?? network.hotspot.auto}
            label={m.hotspot_auto()}
            onchange={setAuto}
          />
        </div>
        <ListRow label={m.hotspot_name({ ssid: network.hotspot.ssid })} href="/network/hotspot" />
      </div>
    </Section>

    {#if network.hotspot.enabled}
      <Section title={m.hotspot_devices({ count: String(network.hotspot.clients.length) })}>
        {#if network.hotspot.clients.length}
          <ul class="divide-y divide-border">
            {#each network.hotspot.clients as client (client.mac)}
              <li class="flex min-h-14 items-center gap-3 px-4 py-2">
                <Smartphone class="size-5 shrink-0 text-muted" aria-hidden="true" />
                <span class="flex min-w-0 flex-1 flex-col">
                  <span class="truncate">
                    {client.name ?? m.hotspot_unknown_device({ id: client.mac.slice(-8).toUpperCase() })}
                  </span>
                  <span class="truncate text-sm text-muted">
                    {[
                      client.ip,
                      client.signalDbm != null ? `${client.signalDbm} dBm` : null,
                      client.connectedS != null ? duration(client.connectedS) : null,
                    ]
                      .filter(Boolean)
                      .join(' · ')}
                  </span>
                </span>
              </li>
            {/each}
          </ul>
        {:else}
          <p class="p-4 text-muted">{m.hotspot_no_devices()}</p>
        {/if}
      </Section>
    {/if}
  </div>
{/if}

<Sheet
  open={disconnecting !== null}
  title={m.network_disconnect_title({ name: disconnecting?.name ?? '' })}
  onclose={() => (disconnecting = null)}
>
  <p>{m.network_disconnect_body()}</p>
  {#snippet actions()}
    <Button variant="danger" size="lg" block onclick={disconnect}>{m.network_disconnect()}</Button>
    <Button size="lg" block onclick={() => (disconnecting = null)}>{m.cancel()}</Button>
  {/snippet}
</Sheet>

<Sheet open={savedSheet !== null} title={savedSheet?.ssid ?? ''} onclose={() => (savedSheet = null)}>
  {#snippet actions()}
    <Button variant="primary" size="lg" block onclick={connectSaved}>{m.network_connect()}</Button>
    <Button variant="danger" size="lg" block onclick={forget}>{m.network_forget()}</Button>
    <Button size="lg" block onclick={() => (savedSheet = null)}>{m.cancel()}</Button>
  {/snippet}
</Sheet>

<Sheet bind:open={confirmHotspot} title={m.hotspot_enable_title()}>
  <p>{m.hotspot_radio_note()}</p>
  {#snippet actions()}
    <Button
      variant="primary"
      size="lg"
      block
      onclick={() => {
        confirmHotspot = false;
        void applyHotspot(true);
      }}
    >
      {m.hotspot_turn_on()}
    </Button>
    <Button size="lg" block onclick={() => (confirmHotspot = false)}>{m.cancel()}</Button>
  {/snippet}
</Sheet>
