<script lang="ts">
  import { goto } from '$app/navigation';
  import { Button, Sheet } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { phd2State } from '#lib/format.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';
  import type { Phd2AppState, Release } from '#lib/types.ts';
  import SubHeader from '#lib/components/SubHeader.svelte';
  import { install } from '../updates.ts';

  const updates = $derived(app.updates);
  const installedIndex = $derived(updates?.releases.findIndex((r) => r.installed) ?? -1);

  let chosen = $state<Release | null>(null);
  let busyState = $state<string | null>(null);
  let installing = $state(false);

  function isRollback(release: Release): boolean {
    const index = updates?.releases.indexOf(release) ?? -1;
    return installedIndex >= 0 && index > installedIndex;
  }

  async function start(force = false) {
    const release = chosen;
    if (!release) return;
    installing = true;
    busyState = null;
    const result = await install({ release: release.version }, force);
    installing = false;
    if (result && 'job' in result) {
      chosen = null;
      await goto(`/system/job/${result.job.id}`);
    } else if (result) {
      busyState = result.busyState;
    } else {
      chosen = null;
    }
  }
</script>

<div class="flex h-full flex-col">
  <SubHeader title={m.releases_title()} back="/system" />
  <ul class="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-3">
    {#each updates?.releases ?? [] as release (release.version)}
      <li class="flex flex-col gap-2 rounded-2xl border border-border bg-surface p-4">
        <div class="flex flex-wrap items-baseline gap-2">
          <span class="text-lg font-semibold">{release.version}</span>
          <span class="text-sm text-muted">{release.date}</span>
          <span class="text-sm text-muted">
            · {release.channel === 'stable' ? m.channel_stable() : m.channel_beta()}
          </span>
          <span class="flex-1"></span>
          {#if release.installed}
            <span class="rounded-full bg-surface-2 px-2 py-0.5 text-xs">{m.release_installed()}</span>
          {:else if release.latest}
            <span class="rounded-full bg-primary px-2 py-0.5 text-xs text-primary-foreground">
              {m.release_latest()}
            </span>
          {:else if isRollback(release)}
            <span class="rounded-full border border-border px-2 py-0.5 text-xs text-muted">
              {m.release_rollback()}
            </span>
          {/if}
        </div>
        <p class="text-sm text-muted">{m.release_contents({ phd2: release.phd2, indi: release.indi })}</p>
        <p class="text-sm">{release.notes}</p>
        {#if !release.installed}
          <Button
            variant={release.latest ? 'primary' : 'secondary'}
            block
            disabled={!updates?.online}
            onclick={() => (chosen = release)}
          >
            {m.release_install({ version: release.version })}
          </Button>
        {/if}
      </li>
    {/each}
    {#if updates && !updates.online}<li class="px-1 text-sm text-muted">{m.updates_offline()}</li>{/if}
  </ul>
</div>

<Sheet
  open={chosen !== null && busyState === null}
  title={m.release_confirm_title({ version: chosen?.version ?? '' })}
  onclose={() => (chosen = null)}
>
  <p>{chosen && isRollback(chosen) ? m.release_rollback_body() : m.release_confirm_body()}</p>
  {#snippet actions()}
    <Button variant="primary" size="lg" block loading={installing} onclick={() => start()}>
      {m.install()}
    </Button>
    <Button size="lg" block onclick={() => (chosen = null)}>{m.cancel()}</Button>
  {/snippet}
</Sheet>

<Sheet
  open={busyState !== null}
  title={m.update_busy_title()}
  onclose={() => {
    busyState = null;
    chosen = null;
  }}
>
  <p>{m.update_busy_body({ state: busyState ? phd2State(busyState as Phd2AppState) : '' })}</p>
  {#snippet actions()}
    <Button variant="danger" size="lg" block loading={installing} onclick={() => start(true)}>
      {m.update_anyway()}
    </Button>
    <Button
      size="lg"
      block
      onclick={() => {
        busyState = null;
        chosen = null;
      }}
    >
      {m.cancel()}
    </Button>
  {/snippet}
</Sheet>
