<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { Button, Sheet, TextField, toasts } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { api } from '#lib/api.ts';
  import { showError } from '#lib/errors.ts';
  import KeyboardDock from '#lib/components/KeyboardDock.svelte';
  import SubHeader from '#lib/components/SubHeader.svelte';

  let isSet = $state(false);
  let first = $state('');
  let second = $state('');
  let active = $state<'first' | 'second' | null>('first');
  let saving = $state(false);
  let confirmRemove = $state(false);

  onMount(async () => {
    try {
      isSet = (await api.get<{ set: boolean }>('/system/web-password')).set;
    } catch (error) {
      showError(error);
    }
  });

  const tooShort = $derived(first.length > 0 && first.length < 8);
  const mismatch = $derived(second.length > 0 && second !== first);
  const valid = $derived(first.length >= 8 && second === first);

  async function save() {
    if (!valid) return;
    saving = true;
    try {
      await api.put('/system/web-password', { password: first });
      toasts.push(m.password_saved());
      await goto('/system');
    } catch (error) {
      showError(error);
    } finally {
      saving = false;
    }
  }

  async function remove() {
    confirmRemove = false;
    try {
      await api.delete('/system/web-password');
      toasts.push(m.password_removed());
      await goto('/system');
    } catch (error) {
      showError(error);
    }
  }
</script>

<div class="flex h-full flex-col">
  <SubHeader title={m.password_title()} back="/system" />
  <div class="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4">
    <TextField
      label={m.password_new()}
      value={first}
      masked
      active={active === 'first'}
      error={tooShort ? m.password_too_short() : undefined}
      showLabel={m.network_show_password()}
      hideLabel={m.network_hide_password()}
      onactivate={() => (active = 'first')}
    />
    <TextField
      label={m.password_repeat()}
      value={second}
      masked
      active={active === 'second'}
      error={mismatch ? m.password_mismatch() : undefined}
      showLabel={m.network_show_password()}
      hideLabel={m.network_hide_password()}
      onactivate={() => (active = 'second')}
    />
    <Button variant="primary" size="lg" block loading={saving} disabled={!valid} onclick={save}>
      {m.save()}
    </Button>
    {#if !active}
      <p class="text-sm text-muted">{m.password_note()}</p>
      <p class="text-sm text-muted">{m.password_signout_note()}</p>
      {#if isSet}
        <Button variant="danger" block onclick={() => (confirmRemove = true)}>{m.password_remove()}</Button>
      {/if}
    {/if}
  </div>
  {#if active === 'first'}
    <KeyboardDock bind:value={first} maxlength={128} ondone={() => (active = 'second')} />
  {:else if active === 'second'}
    <KeyboardDock bind:value={second} maxlength={128} ondone={() => (active = null)} />
  {/if}
</div>

<Sheet bind:open={confirmRemove} title={m.password_remove()}>
  <p>{m.password_remove_confirm()}</p>
  {#snippet actions()}
    <Button variant="danger" size="lg" block onclick={remove}>{m.password_remove()}</Button>
    <Button size="lg" block onclick={() => (confirmRemove = false)}>{m.cancel()}</Button>
  {/snippet}
</Sheet>
