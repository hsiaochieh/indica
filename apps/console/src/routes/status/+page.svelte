<script lang="ts">
  import Cpu from '@lucide/svelte/icons/cpu';
  import HardDrive from '@lucide/svelte/icons/hard-drive';
  import MemoryStick from '@lucide/svelte/icons/memory-stick';
  import Thermometer from '@lucide/svelte/icons/thermometer';
  import Clock from '@lucide/svelte/icons/clock';
  import { QrCode } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { duration, number, wifiQr } from '#lib/format.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';
  import ServiceCard from './ServiceCard.svelte';

  const access = $derived(app.status?.access);
  const vitals = $derived(app.status?.vitals);
  const gb = (mb: number) => number(mb / 1024);
</script>

<div class="flex flex-col gap-3 p-3">
  {#if access}
    <div class="flex items-center gap-4 rounded-2xl border border-border bg-surface p-3">
      {#if access.mode === 'offline'}
        <div class="flex flex-col gap-1">
          <p class="font-semibold">{m.status_offline_title()}</p>
          <p class="text-sm text-muted">{m.status_offline_hint()}</p>
        </div>
      {:else}
        <QrCode text={access.urls[0]} size={120} label={m.status_open_web_app()} />
        <div class="flex min-w-0 flex-col gap-1">
          <p class="font-semibold">{m.status_open_web_app()}</p>
          {#each access.urls as url (url)}
            <p class="truncate font-mono text-sm">{url}</p>
          {/each}
          {#if access.mode === 'hotspot' && access.hotspotSsid}
            <p class="mt-1 text-sm text-muted">
              {m.status_join_hotspot()}: {access.hotspotSsid}<br />
              {m.status_hotspot_password({ password: access.hotspotPassword ?? '' })}
            </p>
          {/if}
        </div>
      {/if}
    </div>
    {#if access.mode === 'hotspot' && access.hotspotSsid}
      <div class="flex items-center gap-4 rounded-2xl border border-border bg-surface p-3">
        <QrCode
          text={wifiQr(access.hotspotSsid, access.hotspotPassword ?? '')}
          size={120}
          label={m.status_join_hotspot()}
        />
        <div class="flex flex-col gap-1">
          <p class="font-semibold">{m.status_join_hotspot()}</p>
          <p class="text-sm text-muted">
            {m.status_hotspot_devices({ count: String(app.network?.hotspot.clients.length ?? 0) })}
          </p>
        </div>
      </div>
    {/if}
  {/if}

  {#each app.status?.services ?? [] as service (service.id)}
    <ServiceCard {service} />
  {/each}

  {#if vitals}
    <ul class="grid grid-cols-2 gap-x-3 gap-y-1.5 px-1 text-sm text-muted">
      <li class="flex items-center gap-1.5">
        <Thermometer class="size-4" aria-hidden="true" />
        <span>{m.vitals_cpu_temp({ temp: number(vitals.cpuTempC, 0) })}</span>
      </li>
      <li class="flex items-center gap-1.5">
        <Cpu class="size-4" aria-hidden="true" />
        <span>{m.vitals_load({ load: number(vitals.load1) })}</span>
      </li>
      <li class="flex items-center gap-1.5">
        <MemoryStick class="size-4" aria-hidden="true" />
        <span>{m.vitals_ram({ used: gb(vitals.memUsedMb), total: gb(vitals.memTotalMb) })}</span>
      </li>
      <li class="flex items-center gap-1.5">
        <HardDrive class="size-4" aria-hidden="true" />
        <span>
          {m.vitals_disk({ used: number(vitals.diskUsedGb, 0), total: number(vitals.diskTotalGb, 0) })}
        </span>
      </li>
      <li class="col-span-2 flex items-center gap-1.5">
        <Clock class="size-4" aria-hidden="true" />
        <span>{m.vitals_uptime({ duration: duration(vitals.uptimeS) })}</span>
      </li>
    </ul>
  {/if}
</div>
