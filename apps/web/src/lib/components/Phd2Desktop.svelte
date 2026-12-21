<script lang="ts">
  // PHD2's own GUI in the browser: noVNC, through the web backend's WebSocket proxy to wayvnc.
  import { onMount } from 'svelte';
  import type RFB from '@novnc/novnc';
  import Clipboard from '@lucide/svelte/icons/clipboard';
  import Maximize from '@lucide/svelte/icons/maximize';
  import Minimize from '@lucide/svelte/icons/minimize';
  import RefreshCw from '@lucide/svelte/icons/refresh-cw';
  import { Button } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { copyToDevice, Phd2Clipboard } from '#lib/phd2-clipboard.ts';

  /** Red theme: PHD2 cannot be themed, so its picture is shown through a red filter. */
  let { red = false }: { red?: boolean } = $props();

  let frame: HTMLDivElement;
  let screen: HTMLDivElement;
  let rfb: RFB | undefined;
  let mounted = false;
  let status = $state<'connecting' | 'connected' | 'disconnected'>('connecting');
  let fullscreen = $state(false);

  let catcher: HTMLTextAreaElement;
  let clipboard: Phd2Clipboard | undefined;
  let clipboardOpen = $state(false);
  let toPhd2 = $state('');
  let fromPhd2 = $state('');
  let sending = $state(false);
  // Shown inside the frame: in full screen the app's toasts are not visible.
  let notice = $state('');
  let noticeTimer: ReturnType<typeof setTimeout> | undefined;

  const overlayButton =
    'flex size-10 items-center justify-center rounded-lg bg-surface/80 text-foreground opacity-60 hover:opacity-100';

  function notify(message: string) {
    notice = message;
    clearTimeout(noticeTimer);
    noticeTimer = setTimeout(() => (notice = ''), 4000);
  }

  async function pasteToPhd2() {
    sending = true;
    const ok = await clipboard?.paste(toPhd2);
    sending = false;
    if (!ok) return notify(m.web_clipboard_unavailable());
    toPhd2 = '';
    clipboardOpen = false;
    rfb?.focus({ preventScroll: true });
  }

  async function copyFromPhd2() {
    const ok = await copyToDevice(fromPhd2, frame);
    notify(ok ? m.web_clipboard_copied() : m.web_clipboard_copy_failed());
  }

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
    client.addEventListener('clipboard', (e) => (fromPhd2 = e.detail.text));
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
    clipboard = new Phd2Clipboard({
      rfb: () => (status === 'connected' ? rfb : undefined),
      screen,
      catcher,
      onerror: () => notify(m.web_clipboard_unavailable()),
    });
    const onFullscreen = () => (fullscreen = document.fullscreenElement === frame);
    document.addEventListener('fullscreenchange', onFullscreen);
    return () => {
      document.removeEventListener('fullscreenchange', onFullscreen);
      mounted = false;
      clipboard?.destroy();
      clearTimeout(noticeTimer);
      const client = rfb;
      rfb = undefined;
      client?.disconnect();
    };
  });
</script>

<div bind:this={frame} class="relative flex h-full flex-col bg-black">
  <div class="relative min-h-0 flex-1">
    <div bind:this={screen} class="absolute inset-0"></div>
    <!-- Receives Ctrl+V; see Phd2Clipboard. 16 px: iOS zooms into smaller fields. -->
    <textarea
      bind:this={catcher}
      tabindex="-1"
      aria-hidden="true"
      class="pointer-events-none absolute top-0 left-0 size-px resize-none text-base opacity-0"
    ></textarea>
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
    {#if clipboardOpen}
      <section
        id="phd2-clipboard"
        aria-label={m.web_clipboard()}
        class="absolute right-2 bottom-14 flex w-80 max-w-[calc(100%-1rem)] flex-col gap-4 rounded-xl border border-border bg-surface p-4 text-foreground"
      >
        <form
          class="flex flex-col gap-2"
          onsubmit={(e) => {
            e.preventDefault();
            void pasteToPhd2();
          }}
        >
          <label for="phd2-clipboard-to" class="text-sm font-medium">{m.web_clipboard_to()}</label>
          <textarea
            id="phd2-clipboard-to"
            bind:value={toPhd2}
            rows="2"
            autocapitalize="off"
            autocomplete="off"
            spellcheck="false"
            aria-describedby="phd2-clipboard-hint"
            class="resize-none rounded-lg border border-border bg-background p-2 text-base"
          ></textarea>
          <p id="phd2-clipboard-hint" class="text-sm text-muted">{m.web_clipboard_to_hint()}</p>
          <Button type="submit" variant="primary" loading={sending} disabled={!toPhd2.trim()}>
            {m.web_clipboard_paste()}
          </Button>
        </form>
        <div class="flex flex-col gap-2 border-t border-border pt-4">
          <span class="text-sm font-medium">{m.web_clipboard_from()}</span>
          <p class={['max-h-24 overflow-y-auto text-sm break-words whitespace-pre-wrap select-text', !fromPhd2 && 'text-muted']}>
            {fromPhd2 || m.web_clipboard_empty()}
          </p>
          <Button onclick={copyFromPhd2} disabled={!fromPhd2}>{m.web_clipboard_copy()}</Button>
        </div>
      </section>
    {/if}
    <div class="absolute right-2 bottom-2 flex gap-2">
      <button
        type="button"
        onclick={() => (clipboardOpen = !clipboardOpen)}
        aria-label={m.web_clipboard()}
        title={m.web_clipboard()}
        aria-expanded={clipboardOpen}
        aria-controls="phd2-clipboard"
        class={overlayButton}
      >
        <Clipboard class="size-5" />
      </button>
      <button
        type="button"
        onclick={toggleFullscreen}
        aria-label={fullscreen ? m.web_desktop_exit_fullscreen() : m.web_desktop_fullscreen()}
        title={fullscreen ? m.web_desktop_exit_fullscreen() : m.web_desktop_fullscreen()}
        class={overlayButton}
      >
        {#if fullscreen}<Minimize class="size-5" />{:else}<Maximize class="size-5" />{/if}
      </button>
    </div>
  {/if}
  <p role="status" class="pointer-events-none absolute inset-x-4 top-4 text-center">
    {#if notice}
      <span class="inline-block rounded-lg border border-border bg-surface px-4 py-2 text-sm text-foreground">{notice}</span>
    {/if}
  </p>
</div>
