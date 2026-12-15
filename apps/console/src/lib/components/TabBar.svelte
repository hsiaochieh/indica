<script lang="ts">
  import Activity from '@lucide/svelte/icons/activity';
  import Monitor from '@lucide/svelte/icons/monitor';
  import Settings from '@lucide/svelte/icons/settings';
  import Wifi from '@lucide/svelte/icons/wifi';
  import { page } from '$app/state';
  import { m } from '#lib/paraglide/messages.js';
  import { consoleState as app } from '#lib/state.svelte.ts';

  const problem = $derived(
    app.status?.services.some((s) => s.installed && s.state !== 'running') ?? false,
  );
  const tabs = $derived([
    { href: '/status', label: m.tab_status(), icon: Activity, alert: problem },
    { href: '/network', label: m.tab_network(), icon: Wifi, alert: false },
    { href: '/display', label: m.tab_display(), icon: Monitor, alert: false },
    { href: '/system', label: m.tab_system(), icon: Settings, alert: false },
  ]);
</script>

<nav class="flex h-16 shrink-0 border-t border-border bg-surface" aria-label="Console">
  {#each tabs as tab (tab.href)}
    {@const current = page.url.pathname.startsWith(tab.href)}
    <a
      href={tab.href}
      aria-current={current ? 'page' : undefined}
      class={[
        'relative flex flex-1 flex-col items-center justify-center gap-0.5 text-xs',
        current ? 'text-primary' : 'text-muted',
      ]}
    >
      <tab.icon class="size-6" aria-hidden="true" />
      <span class="max-[359px]:sr-only">{tab.label}</span>
      {#if tab.alert}
        <span class="absolute top-2 left-1/2 ms-3 size-2.5 rounded-full bg-danger" aria-hidden="true"></span>
      {/if}
    </a>
  {/each}
</nav>
