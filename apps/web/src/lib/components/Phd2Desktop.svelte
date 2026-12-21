<script lang="ts">
  // PHD2's own GUI in the browser: noVNC, through the web backend's WebSocket proxy to wayvnc.
  import { onMount } from 'svelte';
  import type RFB from '@novnc/novnc';
  import Maximize from '@lucide/svelte/icons/maximize';
  import Minimize from '@lucide/svelte/icons/minimize';
  import RefreshCw from '@lucide/svelte/icons/refresh-cw';
  import { Button } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';

  /** Red theme: PHD2 cannot be themed, so its picture is shown through a red filter. */
  let { red = false }: { red?: boolean } = $props();

  let frame: HTMLDivElement;
  let screen: HTMLDivElement;
  let rfb: RFB | undefined;
  let mounted = false;
  let status = $state<'connecting' | 'connected' | 'disconnected'>('connecting');
  let fullscreen = $state(false);

  async function connect() {
    rfb?.disconnect();
    status = 'connecting';
    // Loaded here, not with the page: noVNC uses top-level await, and Safari runs modules that
    // import such a module too early ("… is not a function"), which broke the whole page.
    let NoVnc: typeof RFB;
    try {
      NoVnc = (await import('@novnc/novnc')).default;
    } catch {
      status = 'disconnected';
      return;
    }
    if (!mounted) return;
    const scheme = location.protocol === 'https:' ? 'wss' : 'ws';
    const client = new NoVnc(screen, `${scheme}://${location.host}/api/phd2/desktop`, {
      wsProtocols: ['binary'],
    });
    client.scaleViewport = true; // fit PHD2's display into the page, on phones too
    client.resizeSession = false; // PHD2's display keeps its size (/etc/indica/phd2.conf)
    client.focusOnClick = true;
    client.addEventListener('connect', () => (status = 'connected'));
    client.addEventListener('disconnect', () => {
      if (rfb === client) status = 'disconnected';
    });
    rfb = client;
  }

  function toggleFullscreen() {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void frame.requestFullscreen();
  }

  onMount(() => {
    mounted = true;
    void connect();
    const onFullscreen = () => (fullscreen = document.fullscreenElement === frame);
    document.addEventListener('fullscreenchange', onFullscreen);
    return () => {
      document.removeEventListener('fullscreenchange', onFullscreen);
      mounted = false;
      const client = rfb;
      rfb = undefined;
      client?.disconnect();
    };
  });
</script>

<div bind:this={frame} class="relative flex h-full flex-col bg-black">
  <div class="relative min-h-0 flex-1">
    <div bind:this={screen} class="absolute inset-0"></div>
    {#if red}
      <!-- Multiply with pure red: light becomes red, dark stays black. -->
      <div class="pointer-events-none absolute inset-0 bg-[#ff0000] mix-blend-multiply"></div>
    {/if}
    {#if status !== 'connected'}
      <div class="absolute inset-0 flex flex-col items-center justify-center gap-4 bg-background/90 p-6 text-center">
        <p role="status">
          {status === 'connecting' ? m.web_desktop_connecting() : m.web_desktop_disconnected()}
        </p>
        {#if status === 'disconnected'}
          <p class="max-w-md text-sm text-muted">{m.web_phd2_desktop_unavailable()}</p>
          <Button onclick={connect}>
            <RefreshCw class="size-4" />
            {m.web_desktop_reconnect()}
          </Button>
        {/if}
      </div>
    {/if}
  </div>
  {#if status === 'connected'}
    <button
      type="button"
      onclick={toggleFullscreen}
      aria-label={fullscreen ? m.web_desktop_exit_fullscreen() : m.web_desktop_fullscreen()}
      title={fullscreen ? m.web_desktop_exit_fullscreen() : m.web_desktop_fullscreen()}
      class="absolute right-2 bottom-2 flex size-10 items-center justify-center rounded-lg bg-surface/80 text-foreground opacity-60 hover:opacity-100"
    >
      {#if fullscreen}<Minimize class="size-5" />{:else}<Maximize class="size-5" />{/if}
    </button>
  {/if}
</div>
