<script lang="ts">
  import '../app.css';
  import { onMount, type Snippet } from 'svelte';
  import { Toaster } from '@indica/ui';
  import { page } from '$app/state';
  import { m } from '#lib/paraglide/messages.js';
  import { setLocale, type Locale } from '#lib/paraglide/runtime.js';
  import Header from '#lib/components/Header.svelte';
  import PowerOverlay from '#lib/components/PowerOverlay.svelte';
  import TabBar from '#lib/components/TabBar.svelte';
  import { api } from '#lib/api.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';

  let { children }: { children: Snippet } = $props();

  onMount(() => app.connect());

  // On the touchscreen the kiosk opens /status?kiosk: hide the mouse cursor for the whole session.
  // In a desktop browser (development) the cursor stays.
  $effect(() => {
    if (page.url.searchParams.has('kiosk')) sessionStorage.setItem('indica.kiosk', '1');
    if (sessionStorage.getItem('indica.kiosk')) document.documentElement.dataset.kiosk = '';
  });

  // Theme and language follow the display settings held by the console API.
  $effect(() => {
    document.documentElement.dataset.theme = app.theme;
  });
  let locale = $state<Locale>('en');
  $effect(() => {
    const language = app.display?.language ?? 'en';
    if (language !== locale) {
      setLocale(language, { reload: false });
      document.documentElement.lang = language;
      locale = language;
    }
  });

  const topLevel = $derived(
    ['/status', '/network', '/display', '/system'].includes(page.url.pathname),
  );

  // Screen timeout: blank the screen after inactivity, never during an update or reset.
  // The first tap only wakes the screen; it does not reach the control underneath. While the
  // panel is off the browser gets no input, so the console API does the waking (event 'screen');
  // the held-back tap then lands on the overlay below.
  $effect(() => {
    const timer = setInterval(() => {
      const timeout = app.display?.timeoutS ?? 0;
      if (timeout > 0 && !app.jobRunning && Date.now() - app.lastActivity > timeout * 1000) app.asleep = true;
    }, 1000);
    return () => clearInterval(timer);
  });
  function activity() {
    app.lastActivity = Date.now();
  }
  // Turn the panel's backlight off while the screen is blanked, and back on when woken.
  $effect(() => {
    if (app.display?.hardwareBacklight) {
      void api.put('/display/screen', { on: !app.asleep }).catch(() => {});
    }
  });

  function wake(event: Event) {
    event.preventDefault();
    event.stopPropagation();
    app.asleep = false;
    activity();
  }

  // Software dimming, only for panels without a backlight control.
  const dim = $derived.by(() => {
    const d = app.display;
    if (!d || d.hardwareBacklight) return 0;
    return 1 - (d.theme === 'red' ? d.redBrightness : d.brightness) / 100;
  });
</script>

<svelte:window onpointerdowncapture={activity} onkeydowncapture={activity} />

{#key locale}
  <div class="flex h-dvh flex-col">
    <Header />
    {#if !app.connected}
      <div class="shrink-0 bg-warning/20 px-3 py-1.5 text-center text-sm" role="status">
        {m.reconnecting()}
      </div>
    {/if}
    <main class="min-h-0 flex-1 overflow-y-auto">{@render children()}</main>
    {#if topLevel}<TabBar />{/if}
  </div>
  <Toaster />
  <PowerOverlay />
{/key}

{#if dim > 0}
  <div class="pointer-events-none fixed inset-0 z-[80] bg-black" style:opacity={dim}></div>
{/if}
{#if app.asleep}
  <div class="fixed inset-0 z-[90] bg-black" role="presentation" onpointerdown={wake}></div>
{/if}
