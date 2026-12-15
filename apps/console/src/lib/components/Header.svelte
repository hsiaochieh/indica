<script lang="ts">
  import Cable from '@lucide/svelte/icons/cable';
  import Moon from '@lucide/svelte/icons/moon';
  import MonitorOff from '@lucide/svelte/icons/monitor-off';
  import RadioTower from '@lucide/svelte/icons/radio-tower';
  import WifiOff from '@lucide/svelte/icons/wifi-off';
  import { m } from '#lib/paraglide/messages.js';
  import { clock } from '#lib/format.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';
  import { toggleNightMode } from '#lib/display.ts';
  import SignalIcon from './SignalIcon.svelte';

  let now = $state(new Date());
  $effect(() => {
    const timer = setInterval(() => (now = new Date()), 10_000);
    return () => clearInterval(timer);
  });

  const wifi = $derived(app.network?.connections.find((c) => c.kind === 'wifi'));
  const mode = $derived(app.status?.access.mode ?? 'offline');
</script>

<header class="flex h-12 shrink-0 items-center gap-2 border-b border-border bg-surface px-3">
  <span class="font-semibold">Indica</span>
  <span class="flex min-w-0 flex-1 items-center justify-end gap-1.5 text-sm text-muted">
    {#if mode === 'hotspot'}
      <RadioTower class="size-4 shrink-0" aria-hidden="true" />
      <span class="truncate">{app.network?.hotspot.ssid}</span>
    {:else if mode === 'wifi' && wifi}
      <SignalIcon signal={wifi.signal ?? 0} />
      <span class="truncate">{wifi.name}</span>
    {:else if mode === 'ethernet'}
      <Cable class="size-4 shrink-0" aria-hidden="true" />
    {:else}
      <WifiOff class="size-4 shrink-0" aria-hidden="true" />
    {/if}
  </span>
  <time class="text-sm tabular-nums">{clock(now)}</time>
  <button
    type="button"
    onclick={() => (app.asleep = true)}
    aria-label={m.screen_off()}
    class="flex size-11 items-center justify-center rounded-xl text-foreground active:bg-surface-2"
  >
    <MonitorOff class="size-5" />
  </button>
  <button
    type="button"
    onclick={toggleNightMode}
    aria-label={m.night_mode()}
    aria-pressed={app.theme === 'red'}
    class={[
      'flex size-11 items-center justify-center rounded-xl',
      app.theme === 'red' ? 'bg-primary text-primary-foreground' : 'text-foreground active:bg-surface-2',
    ]}
  >
    <Moon class="size-5" />
  </button>
</header>
