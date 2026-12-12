<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { Button, Segmented, TextField, toasts } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { api, ApiFailure } from '#lib/api.ts';
  import { errorMessage } from '#lib/errors.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';
  import KeyboardDock from '#lib/components/KeyboardDock.svelte';
  import SubHeader from '#lib/components/SubHeader.svelte';

  type Field = 'address' | 'prefix' | 'gateway' | 'dns';

  const id = $derived(page.params.id ?? '');
  const connection = $derived(app.network?.connections.find((c) => c.id === id));

  let method = $state<'auto' | 'manual'>('auto');
  let values = $state<Record<Field, string>>({ address: '', prefix: '24', gateway: '', dns: '' });
  let active = $state<Field | null>(null);
  let errors = $state<Partial<Record<Field, string>>>({});
  let saving = $state(false);
  let loaded = false;

  // Fill the form once, from the connection's current settings.
  $effect(() => {
    if (loaded || !connection) return;
    loaded = true;
    const ip = connection.ipv4;
    method = ip.method;
    values = {
      address: ip.address ?? connection.address ?? '',
      prefix: String(ip.prefix ?? connection.prefix ?? 24),
      gateway: ip.gateway ?? connection.gateway ?? '',
      dns: ip.dns[0] ?? '',
    };
  });

  const labels: Record<Field, () => string> = {
    address: m.ip_address,
    prefix: m.ip_prefix,
    gateway: m.ip_gateway,
    dns: m.ip_dns,
  };

  async function save() {
    saving = true;
    errors = {};
    const body =
      method === 'auto'
        ? { method }
        : {
            method,
            address: values.address,
            prefix: Number(values.prefix) || 24,
            gateway: values.gateway || null,
            dns: values.dns ? [values.dns] : [],
          };
    try {
      await api.put(`/network/connections/${encodeURIComponent(id)}/ipv4`, body);
      const address = method === 'manual' ? values.address : (connection?.address ?? '');
      toasts.push(m.ip_saved({ address }));
      await goto('/network');
    } catch (e) {
      const field = e instanceof ApiFailure ? String(e.params.field ?? '').split('.')[0] : '';
      if (field in labels) errors = { [field]: errorMessage(e) };
      else toasts.push(errorMessage(e), 'error');
    } finally {
      saving = false;
    }
  }

  function next() {
    const order: Field[] = ['address', 'prefix', 'gateway', 'dns'];
    const i = active ? order.indexOf(active) : -1;
    active = i >= 0 && i < order.length - 1 ? order[i + 1] : null;
  }
</script>

<div class="flex h-full flex-col">
  <SubHeader title={m.ip_title()} back="/network" />
  <div class="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4">
    <Segmented
      label={m.ip_title()}
      bind:value={method}
      options={[
        { value: 'auto', label: m.ip_auto() },
        { value: 'manual', label: m.ip_static() },
      ]}
      onchange={() => (active = null)}
    />
    {#if method === 'manual'}
      {#each ['address', 'prefix', 'gateway', 'dns'] as const as field (field)}
        <TextField
          label={labels[field]()}
          value={values[field]}
          active={active === field}
          error={errors[field]}
          onactivate={() => (active = field)}
        />
      {/each}
    {/if}
    <p class="text-sm text-muted">{m.ip_warning()}</p>
    <Button variant="primary" size="lg" block loading={saving} onclick={save}>{m.save()}</Button>
  </div>
  {#if active}
    <KeyboardDock
      bind:value={values[active]}
      layout="ip"
      maxlength={active === 'prefix' ? 2 : 15}
      ondone={next}
    />
  {/if}
</div>
