<script lang="ts">
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import RotateCw from '@lucide/svelte/icons/rotate-cw';
  import { Button, Sheet, StatusDot, toasts } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { api } from '#lib/api.ts';
  import { showError } from '#lib/errors.ts';
  import { ago, duration, number, phd2State, serviceName, serviceState, serviceTone } from '#lib/format.ts';
  import type { Service } from '#lib/types.ts';

  let { service }: { service: Service } = $props();

  let expanded = $state(false);
  let confirming = $state(false);
  let restarting = $state(false);

  const name = $derived(serviceName(service.id));
  const down = $derived(
    service.installed && (service.state === 'failed' || service.state === 'stopped'),
  );
  const guiding = $derived(service.id === 'phd2' && service.detail.phd2State === 'Guiding');

  const detail = $derived.by(() => {
    const d = service.detail;
    if (!service.installed) return '';
    if (service.state === 'failed') return m.state_since_failed({ ago: ago(service.since) });
    if (service.state === 'stopped') return m.state_since_stopped({ ago: ago(service.since) });
    if (service.state !== 'running') return '';
    if (service.id === 'phd2' && d.phd2State) {
      return d.phd2State === 'Guiding' && d.rmsArcsec != null
        ? m.detail_guiding_rms({ rms: number(d.rmsArcsec, 2) })
        : phd2State(d.phd2State);
    }
    if (service.id === 'indi' && d.driversTotal != null) {
      return m.detail_drivers({ running: String(d.driversRunning ?? 0), total: String(d.driversTotal) });
    }
    if (service.id === 'web' && d.clients != null) return m.detail_clients({ count: String(d.clients) });
    return '';
  });

  async function restart() {
    confirming = false;
    restarting = true;
    try {
      await api.post(`/services/${service.id}/restart`);
      toasts.push(m.toast_restarting({ service: name }));
    } catch (error) {
      showError(error);
    } finally {
      restarting = false;
    }
  }

  const uptimeSeconds = $derived(Math.max(0, (Date.now() - new Date(service.since).getTime()) / 1000));
</script>

<article class="rounded-2xl border border-border bg-surface">
  <button
    type="button"
    class="flex min-h-16 w-full items-center gap-3 px-4 py-2 text-start"
    aria-expanded={expanded}
    onclick={() => (expanded = !expanded)}
  >
    <StatusDot tone={service.installed ? serviceTone(service.state) : 'off'} />
    <span class="flex min-w-0 flex-1 flex-col">
      <span class="font-medium">{name}</span>
      {#if detail}<span class="truncate text-sm text-muted">{detail}</span>{/if}
    </span>
    <span class={['shrink-0 text-sm', down ? 'font-semibold text-danger' : 'text-muted']}>
      {service.installed ? serviceState(service.state) : m.state_not_installed()}
    </span>
    <ChevronDown class={['size-5 shrink-0 text-muted transition-transform', expanded && 'rotate-180']} />
  </button>

  {#if down}
    {#if service.id === 'indi' && service.detail.failingDriver}
      <p class="px-4 pb-2 text-sm text-danger">
        {m.detail_driver_failed({ driver: service.detail.failingDriver })}
      </p>
    {/if}
    <div class="px-3 pb-3">
      <Button variant="primary" size="lg" block loading={restarting} onclick={restart}>
        <RotateCw class="size-5" aria-hidden="true" />{m.restart()}
      </Button>
    </div>
  {/if}

  {#if expanded}
    <div class="flex flex-col gap-2 border-t border-border px-4 py-3 text-sm">
      {#if service.state === 'running'}
        <p>{m.service_uptime({ duration: duration(uptimeSeconds) })}</p>
      {/if}
      <p class="text-muted">{m.service_version({ version: service.version })}</p>
      {#if service.logTail.length}
        <p class="text-xs font-semibold tracking-wider text-muted uppercase">{m.service_recent_log()}</p>
        <pre class="overflow-x-auto rounded-lg bg-background p-2 font-mono text-xs">{service.logTail.join(
            '\n',
          )}</pre>
      {/if}
      {#if !down && service.installed}
        <Button block disabled={service.state === 'starting'} onclick={() => (confirming = true)}>
          <RotateCw class="size-4" aria-hidden="true" />{m.restart()}
        </Button>
      {/if}
    </div>
  {/if}
</article>

<Sheet bind:open={confirming} title={m.restart_confirm_title({ service: name })}>
  <p>{guiding ? m.restart_confirm_guiding() : m.restart_confirm_body()}</p>
  {#snippet actions()}
    <Button variant={guiding ? 'danger' : 'primary'} size="lg" block onclick={restart}>{m.restart()}</Button>
    <Button size="lg" block onclick={() => (confirming = false)}>{m.cancel()}</Button>
  {/snippet}
</Sheet>
