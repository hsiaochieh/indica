<script lang="ts">
  import { goto } from '$app/navigation';
  import { Button, QrCode, TextField, toasts } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { api } from '#lib/api.ts';
  import { showError } from '#lib/errors.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';
  import { wifiQr } from '#lib/format.ts';
  import KeyboardDock from '#lib/components/KeyboardDock.svelte';
  import SubHeader from '#lib/components/SubHeader.svelte';

  const hotspot = $derived(app.network?.hotspot);

  let ssid = $state('');
  let password = $state('');
  let active = $state<'ssid' | 'password' | null>(null);
  let saving = $state(false);
  let loaded = false;

  $effect(() => {
    if (loaded || !hotspot) return;
    loaded = true;
    ssid = hotspot.ssid;
    password = hotspot.password;
  });

  const tooShort = $derived(password.length > 0 && password.length < 8);

  async function save() {
    if (tooShort || !ssid) return;
    saving = true;
    try {
      await api.patch('/network/hotspot', { ssid, password });
      toasts.push(m.hotspot_saved());
      await goto('/network');
    } catch (error) {
      showError(error);
    } finally {
      saving = false;
    }
  }
</script>

<div class="flex h-full flex-col">
  <SubHeader title={m.hotspot_settings_title()} back="/network" />
  <div class="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4">
    <TextField
      label={m.hotspot_name_label()}
      value={ssid}
      active={active === 'ssid'}
      onactivate={() => (active = 'ssid')}
    />
    <TextField
      label={m.hotspot_password_label()}
      value={password}
      masked
      active={active === 'password'}
      error={tooShort ? m.password_too_short() : undefined}
      showLabel={m.network_show_password()}
      hideLabel={m.network_hide_password()}
      onactivate={() => (active = 'password')}
    />
    <Button variant="primary" size="lg" block loading={saving} disabled={tooShort || !ssid} onclick={save}>
      {m.save()}
    </Button>
    {#if !active && hotspot}
      <div class="grid grid-cols-2 gap-3">
        <figure class="flex flex-col items-center gap-2 rounded-2xl border border-border bg-surface p-3">
          <QrCode
            text={wifiQr(hotspot.ssid, hotspot.password)}
            size={128}
            label={m.hotspot_join_qr()}
          />
          <figcaption class="text-center text-sm">{m.hotspot_join_qr()}</figcaption>
        </figure>
        <figure class="flex flex-col items-center gap-2 rounded-2xl border border-border bg-surface p-3">
          <QrCode text={`http://${hotspot.address}`} size={128} label={m.hotspot_web_qr()} />
          <figcaption class="text-center text-sm">{m.hotspot_web_qr()}</figcaption>
        </figure>
      </div>
    {/if}
    <p class="text-sm text-muted">{m.hotspot_radio_note()}</p>
  </div>
  {#if active === 'ssid'}
    <KeyboardDock bind:value={ssid} maxlength={32} ondone={() => (active = 'password')} />
  {:else if active === 'password'}
    <KeyboardDock bind:value={password} maxlength={63} ondone={() => (active = null)} />
  {/if}
</div>
