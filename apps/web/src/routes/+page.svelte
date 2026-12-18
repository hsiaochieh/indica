<script lang="ts">
  import { onMount } from 'svelte';
  import MonitorPlay from '@lucide/svelte/icons/monitor-play';
  import { Section, StatusDot } from '@indica/ui';
  import { api } from '#lib/api.ts';
  import { m } from '#lib/paraglide/messages.js';
  import type { Phd2State, Phd2Status } from '#lib/types.ts';

  let phd2 = $state<Phd2Status | null>(null);

  const stateLabel: Record<Phd2State, () => string> = {
    Stopped: m.phd2_stopped,
    Selected: m.phd2_selected,
    Calibrating: m.phd2_calibrating,
    Guiding: m.phd2_guiding,
    LostLock: m.phd2_lost_lock,
    Paused: m.phd2_paused,
    Looping: m.phd2_looping,
  };

  onMount(() => {
    const refresh = () =>
      api.get<Phd2Status>('/phd2').then(
        (s) => (phd2 = s),
        () => (phd2 = { state: null, desktop: false }),
      );
    void refresh();
    const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  });
</script>

<div class="mx-auto flex max-w-2xl flex-col gap-4 p-4">
  <Section title={m.service_phd2()}>
    <div class="flex flex-col gap-4 p-4">
      <div class="flex items-center gap-2">
        <StatusDot tone={phd2?.state ? 'ok' : phd2 ? 'bad' : 'busy'} />
        <span>{phd2?.state ? stateLabel[phd2.state]() : phd2 ? m.web_phd2_not_answering() : '…'}</span>
      </div>
      <p class="text-sm text-muted">{m.web_phd2_hint()}</p>
      {#if phd2 && !phd2.desktop}
        <p class="text-sm text-warning">{m.web_phd2_desktop_unavailable()}</p>
      {/if}
      <a
        href="/phd2"
        class="flex items-center justify-center gap-2 self-start rounded-xl bg-primary px-4 py-2.5 font-medium text-primary-foreground"
      >
        <MonitorPlay class="size-5" />
        {m.web_phd2_open()}
      </a>
    </div>
  </Section>
</div>
