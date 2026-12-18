<script lang="ts">
  import Settings from '@lucide/svelte/icons/settings';
  import { Segmented, Sheet } from '@indica/ui';
  import { page } from '$app/state';
  import { m } from '#lib/paraglide/messages.js';
  import { getLocale, setLocale, type Locale } from '#lib/paraglide/runtime.js';
  import { theme, type ThemeChoice } from '#lib/theme.svelte.ts';

  let settingsOpen = $state(false);

  const links = [
    { href: '/', label: () => m.web_nav_home() },
    { href: '/phd2', label: () => m.web_nav_phd2() },
  ];
  const themes: { value: ThemeChoice; label: string }[] = $derived([
    { value: 'auto', label: m.web_theme_auto() },
    { value: 'light', label: m.theme_light() },
    { value: 'dark', label: m.theme_dark() },
    { value: 'red', label: m.theme_red() },
  ]);
  const languages: { value: Locale; label: string }[] = [
    { value: 'en', label: 'English' },
    { value: 'zh-TW', label: '繁體中文' },
  ];
</script>

<header class="flex h-12 shrink-0 items-center gap-1 border-b border-border bg-surface px-3">
  <a href="/" class="mr-3 font-semibold">Indica</a>
  <nav class="flex min-w-0 flex-1 gap-1">
    {#each links as link (link.href)}
      {@const current = page.url.pathname === link.href}
      <a
        href={link.href}
        aria-current={current ? 'page' : undefined}
        class={[
          'truncate rounded-lg px-3 py-1.5 text-sm',
          current ? 'bg-surface-2 text-foreground' : 'text-muted hover:text-foreground',
        ]}
      >
        {link.label()}
      </a>
    {/each}
  </nav>
  <button
    type="button"
    onclick={() => (settingsOpen = true)}
    aria-label={m.web_settings()}
    title={m.web_settings()}
    class="flex size-10 items-center justify-center rounded-lg text-muted hover:text-foreground"
  >
    <Settings class="size-5" />
  </button>
</header>

<Sheet bind:open={settingsOpen} title={m.web_settings()}>
  <div class="flex flex-col gap-5">
    <div class="flex flex-col gap-2">
      <span class="text-sm text-muted">{m.web_theme()}</span>
      <Segmented options={themes} value={theme.choice} label={m.web_theme()} onchange={(v) => theme.set(v)} />
    </div>
    <div class="flex flex-col gap-2">
      <span class="text-sm text-muted">{m.display_language()}</span>
      <Segmented
        options={languages}
        value={getLocale()}
        label={m.display_language()}
        onchange={(v) => setLocale(v)}
      />
    </div>
  </div>
</Sheet>
