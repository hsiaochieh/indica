<script lang="ts">
  import Check from '@lucide/svelte/icons/check';
  import LoaderCircle from '@lucide/svelte/icons/loader-circle';
  import X from '@lucide/svelte/icons/x';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { Button } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { api } from '#lib/api.ts';
  import { showError } from '#lib/errors.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';
  import type { Job } from '#lib/types.ts';

  const id = $derived(page.params.id ?? '');
  const job = $derived(app.jobs[id]);

  // The event stream may have started after the job; fetch it once.
  onMount(async () => {
    if (app.jobs[id]) return;
    try {
      const fetched = await api.get<Job>(`/jobs/${id}`);
      app.jobs[fetched.id] = fetched;
    } catch (error) {
      showError(error);
    }
  });

  const titles = {
    'update-release': m.job_update_release,
    'update-system': m.job_update_system,
    'factory-reset': m.job_factory_reset,
  };
  const steps: Record<string, () => string> = {
    download: m.step_download,
    install: m.step_install,
    restart: m.step_restart,
    stop: m.step_stop,
    reset: m.step_reset,
  };

  let logEl = $state<HTMLPreElement>();
  $effect(() => {
    void job?.log.length;
    logEl?.scrollTo({ top: logEl.scrollHeight });
  });

  async function reboot() {
    try {
      await api.post('/system/power', { action: 'reboot' });
    } catch (error) {
      showError(error);
    }
  }
</script>

<div class="flex h-full flex-col gap-4 p-4">
  {#if job}
    <h1 class="text-xl font-semibold">{titles[job.kind]()}</h1>
    <ol class="flex flex-col gap-2">
      {#each job.steps as step (step.id)}
        <li class="flex items-center gap-3">
          {#if step.state === 'done'}
            <Check class="size-5 text-success" aria-hidden="true" />
          {:else if step.state === 'running'}
            <LoaderCircle class="size-5 animate-spin text-primary" aria-hidden="true" />
          {:else if step.state === 'failed'}
            <X class="size-5 text-danger" aria-hidden="true" />
          {:else}
            <span class="size-5 rounded-full border-2 border-border" aria-hidden="true"></span>
          {/if}
          <span class={step.state === 'pending' ? 'text-muted' : ''}>{steps[step.id]?.() ?? step.id}</span>
        </li>
      {/each}
    </ol>
    <p class="text-xs font-semibold tracking-wider text-muted uppercase">{m.job_log()}</p>
    <pre
      bind:this={logEl}
      class="min-h-0 flex-1 overflow-y-auto rounded-xl bg-surface p-3 font-mono text-xs"
      aria-live="polite">{job.log.join('\n')}</pre>

    {#if job.state === 'running'}
      <p class="text-sm text-muted">{m.job_keep_awake()}</p>
    {:else if job.state === 'failed'}
      <p class="text-danger" role="alert">{m.job_failed()}</p>
      <Button size="lg" block onclick={() => goto('/system')}>{m.close()}</Button>
    {:else if job.rebootRequired}
      <p>{m.job_reboot_required()}</p>
      <Button variant="primary" size="lg" block onclick={reboot}>{m.restart_now()}</Button>
      <Button size="lg" block onclick={() => goto('/system')}>{m.later()}</Button>
    {:else}
      <Button variant="primary" size="lg" block onclick={() => goto('/system')}>{m.job_done()}</Button>
    {/if}
  {:else}
    <LoaderCircle class="size-8 animate-spin self-center text-primary" aria-hidden="true" />
  {/if}
</div>
