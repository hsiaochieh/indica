<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { Button, Switch, TextField, toasts } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { api } from '#lib/api.ts';
  import { errorMessage } from '#lib/errors.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';
  import KeyboardDock from '#lib/components/KeyboardDock.svelte';
  import SubHeader from '#lib/components/SubHeader.svelte';

  const ssid = $derived(page.params.ssid ?? '');
  const net = $derived(app.network?.networks.find((n) => n.ssid === ssid));
  const secure = $derived(net?.secure ?? true);

  let password = $state('');
  let autoconnect = $state(true);
  let connecting = $state(false);
  let error = $state<string | undefined>();

  async function connect() {
    if (secure && password.length < 8) {
      error = m.error_network_password_too_short({ min: '8' });
      return;
    }
    connecting = true;
    error = undefined;
    try {
      await api.post('/network/connect', {
        ssid,
        password: secure ? password : undefined,
        autoconnect,
      });
      toasts.push(m.network_connected_to({ ssid }));
      await goto('/network');
    } catch (e) {
      error = errorMessage(e);
    } finally {
      connecting = false;
    }
  }
</script>

<div class="flex h-full flex-col">
  <SubHeader title={ssid} back="/network" />
  <div class="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4">
    {#if secure}
      <TextField
        label={m.network_password()}
        value={password}
        active
        masked
        {error}
        showLabel={m.network_show_password()}
        hideLabel={m.network_hide_password()}
      />
    {:else if error}
      <p class="text-danger" role="alert">{error}</p>
    {/if}
    <div class="flex items-center gap-3">
      <span class="flex-1">{m.network_autoconnect()}</span>
      <Switch bind:checked={autoconnect} label={m.network_autoconnect()} />
    </div>
    <Button variant="primary" size="lg" block loading={connecting} onclick={connect}>
      {connecting ? m.network_connecting() : m.network_connect()}
    </Button>
  </div>
  {#if secure}
    <KeyboardDock bind:value={password} maxlength={63} ondone={connect} />
  {/if}
</div>
