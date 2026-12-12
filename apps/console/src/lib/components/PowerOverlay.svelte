<script lang="ts">
  import LoaderCircle from '@lucide/svelte/icons/loader-circle';
  import { m } from '#lib/paraglide/messages.js';
  import { consoleState as app } from '#lib/state.svelte.ts';
</script>

{#if app.power}
  <div
    class="fixed inset-0 z-[70] flex flex-col items-center justify-center gap-4 bg-background p-8 text-center"
    role="alertdialog"
    aria-live="assertive"
  >
    <LoaderCircle class="size-10 animate-spin text-primary" aria-hidden="true" />
    <p class="text-xl font-semibold">
      {app.power.action === 'reboot' ? m.power_restarting() : m.power_shutting_down()}
    </p>
    {#if app.power.action === 'shutdown'}<p class="text-muted">{m.power_unplug_hint()}</p>{/if}
  </div>
{/if}
