<script lang="ts">
  import { goto } from '$app/navigation';
  import { HoldButton, QrCode, Switch } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { api } from '#lib/api.ts';
  import { showError } from '#lib/errors.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';
  import type { Job } from '#lib/types.ts';
  import SubHeader from '#lib/components/SubHeader.svelte';

  let keepNetwork = $state(true);
  const webUrl = $derived(app.status?.access.urls[0]);

  async function reset() {
    try {
      const job = await api.post<Job>('/system/factory-reset', { keepNetwork });
      await goto(`/system/job/${job.id}`);
    } catch (error) {
      showError(error);
    }
  }
</script>

<div class="flex h-full flex-col">
  <SubHeader title={m.reset_title()} back="/system" />
  <div class="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4">
    <div>
      <p class="font-medium">{m.reset_erases()}</p>
      <ul class="mt-1 list-disc ps-6 text-muted">
        <li>{m.reset_item_settings()}</li>
        <li>{m.reset_item_profiles()}</li>
        <li>{m.reset_item_darks()}</li>
      </ul>
    </div>
    <div class="flex items-center gap-4 rounded-2xl border border-border bg-surface p-3">
      {#if webUrl}
        <QrCode text={`${webUrl}/settings/backup`} size={112} label={m.reset_backup_qr()} />
      {/if}
      <div class="flex flex-col gap-1">
        <p class="font-semibold">{m.reset_backup_first()}</p>
        <p class="text-sm text-muted">{m.reset_backup_qr()}</p>
      </div>
    </div>
    <div class="flex items-center gap-3">
      <span class="flex flex-1 flex-col">
        <span>{m.reset_keep_network()}</span>
        <span class="text-sm text-muted">{m.reset_keep_network_note()}</span>
      </span>
      <Switch bind:checked={keepNetwork} label={m.reset_keep_network()} />
    </div>
    <HoldButton label={m.reset_hold()} hint={m.hold_to_confirm()} duration={3000} onconfirm={reset} />
  </div>
</div>
