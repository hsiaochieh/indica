<script lang="ts">
  import Power from '@lucide/svelte/icons/power';
  import RotateCw from '@lucide/svelte/icons/rotate-cw';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { Button, HoldButton, ListRow, QrCode, Section, Sheet } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { api } from '#lib/api.ts';
  import { showError } from '#lib/errors.ts';
  import { dateTime } from '#lib/format.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';
  import type { About } from '#lib/types.ts';
  import { phd2State } from '#lib/format.ts';
  import type { Phd2AppState } from '#lib/types.ts';
  import { install } from './updates.ts';

  let about = $state<About | null>(null);
  let passwordSet = $state<boolean | null>(null);
  let checking = $state(false);
  let powerAction = $state<'reboot' | 'shutdown' | null>(null);
  let confirmSystem = $state(false);
  let diagnostics = $state(false);
  let busyState = $state<string | null>(null);

  onMount(async () => {
    try {
      about = await api.get<About>('/system/about');
      passwordSet = (await api.get<{ set: boolean }>('/system/web-password')).set;
    } catch (error) {
      showError(error);
    }
  });

  const updates = $derived(app.updates);
  const latest = $derived(updates?.releases.find((r) => r.latest));
  const updateAvailable = $derived(latest && latest.version !== updates?.installed);

  async function power(action: 'reboot' | 'shutdown') {
    powerAction = null;
    try {
      await api.post('/system/power', { action });
    } catch (error) {
      showError(error);
    }
  }

  async function check() {
    checking = true;
    try {
      app.updates = await api.post('/system/updates/check');
    } catch (error) {
      showError(error);
    } finally {
      checking = false;
    }
  }

  async function installSystem(force = false) {
    confirmSystem = false;
    busyState = null;
    const result = await install({ system: true }, force);
    if (result && 'job' in result) await goto(`/system/job/${result.job.id}`);
    else if (result) busyState = result.busyState;
  }

  const diagnosticsText = $derived(
    about
      ? [
          `Indica ${about.indica}`,
          `PHD2 ${about.phd2}`,
          `INDI ${about.indi}`,
          about.os,
          `${about.board}, ${about.ramMb} MB`,
          ...(app.status?.services.map((s) => `${s.id}: ${s.state}`) ?? []),
        ].join('\n')
      : '',
  );
</script>

<div class="flex flex-col gap-4 p-3">
  <Section title={m.system_power()} plain>
    <div class="grid grid-cols-2 gap-3">
      <Button size="lg" class="border-danger text-danger" onclick={() => (powerAction = 'reboot')}>
        <RotateCw class="size-5" aria-hidden="true" />{m.power_restart()}
      </Button>
      <Button size="lg" class="border-danger text-danger" onclick={() => (powerAction = 'shutdown')}>
        <Power class="size-5" aria-hidden="true" />{m.power_shutdown()}
      </Button>
    </div>
  </Section>

  {#if updates}
    <Section title={m.updates_title()}>
      <div class="divide-y divide-border">
        <ListRow
          label={m.updates_release()}
          sub={updateAvailable && latest
            ? m.updates_available({ version: latest.version })
            : m.updates_up_to_date()}
          value={updates.installed}
          href="/system/releases"
        />
        <ListRow
          label={m.updates_system_packages()}
          value={updates.systemPackages > 0
            ? m.updates_count({ count: String(updates.systemPackages) })
            : m.updates_up_to_date()}
          disabled={!updates.online || updates.systemPackages === 0}
          onclick={updates.systemPackages > 0 ? () => (confirmSystem = true) : undefined}
        />
        <div class="flex min-h-14 items-center gap-3 ps-4 pe-2 text-sm text-muted">
          <span class="flex-1">
            {#if !updates.online}
              {m.updates_offline()}
            {:else if updates.lastChecked}
              {m.updates_last_checked({ when: dateTime(updates.lastChecked) })}
            {:else}
              {m.updates_never_checked()}
            {/if}
          </span>
          <Button disabled={!updates.online} loading={checking} onclick={check}>
            {checking ? m.updates_checking() : m.updates_check_now()}
          </Button>
        </div>
      </div>
    </Section>
  {/if}

  <Section title={m.web_access_title()}>
    <ListRow
      label={m.web_password()}
      value={passwordSet === null ? '' : passwordSet ? m.web_password_set() : m.web_password_not_set()}
      href="/system/password"
    />
  </Section>

  {#if about}
    <Section title={m.about_title()}>
      <button
        type="button"
        class="block w-full text-start"
        aria-describedby="about-hint"
        oncontextmenu={(e) => {
          e.preventDefault();
          diagnostics = true;
        }}
      >
        <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 p-4 text-sm">
          <dt class="text-muted">Indica</dt>
          <dd class="text-end">{about.indica}</dd>
          <dt class="text-muted">PHD2</dt>
          <dd class="text-end">{about.phd2}</dd>
          <dt class="text-muted">{m.about_indi()}</dt>
          <dd class="text-end">{about.indi}</dd>
          <dt class="text-muted">{m.about_os()}</dt>
          <dd class="text-end">{about.os}</dd>
          <dt class="text-muted">{m.about_board()}</dt>
          <dd class="text-end">{about.board} · {Math.round(about.ramMb / 1024)} GB · {about.hostname}</dd>
        </dl>
        <span id="about-hint" class="sr-only">{m.about_diagnostics_hint()}</span>
      </button>
    </Section>
  {/if}

  <a href="/system/reset" class="self-center px-4 py-3 text-sm text-danger underline underline-offset-4">
    {m.factory_reset_link()}
  </a>
</div>

<Sheet
  open={powerAction !== null}
  title={powerAction === 'shutdown' ? m.power_shutdown_title() : m.power_restart_title()}
  onclose={() => (powerAction = null)}
>
  <p>{powerAction === 'shutdown' ? m.power_shutdown_body() : m.power_restart_body()}</p>
  {#if app.phd2Busy}<p class="mt-2 font-medium text-danger">{m.power_guiding_note()}</p>{/if}
  {#snippet actions()}
    <HoldButton
      label={powerAction === 'shutdown' ? m.power_hold_shutdown() : m.power_hold_restart()}
      onconfirm={() => powerAction && power(powerAction)}
    >
      {#snippet icon()}
        {#if powerAction === 'shutdown'}<Power class="size-5" aria-hidden="true" />{:else}<RotateCw
            class="size-5"
            aria-hidden="true"
          />{/if}
      {/snippet}
    </HoldButton>
    <Button size="lg" block onclick={() => (powerAction = null)}>{m.cancel()}</Button>
  {/snippet}
</Sheet>

<Sheet bind:open={confirmSystem} title={m.system_packages_title()}>
  <p>{m.system_packages_body({ count: String(updates?.systemPackages ?? 0) })}</p>
  {#snippet actions()}
    <Button variant="primary" size="lg" block onclick={() => installSystem()}>{m.install()}</Button>
    <Button size="lg" block onclick={() => (confirmSystem = false)}>{m.cancel()}</Button>
  {/snippet}
</Sheet>

<Sheet open={busyState !== null} title={m.update_busy_title()} onclose={() => (busyState = null)}>
  <p>{m.update_busy_body({ state: busyState ? phd2State(busyState as Phd2AppState) : '' })}</p>
  {#snippet actions()}
    <Button variant="danger" size="lg" block onclick={() => installSystem(true)}>{m.update_anyway()}</Button>
    <Button size="lg" block onclick={() => (busyState = null)}>{m.cancel()}</Button>
  {/snippet}
</Sheet>

<Sheet bind:open={diagnostics} title={m.diagnostics_title()}>
  <div class="flex flex-col items-center gap-3">
    <QrCode text={diagnosticsText} size={200} label={m.diagnostics_title()} />
    <p class="text-sm">{m.diagnostics_body()}</p>
  </div>
  {#snippet actions()}
    <Button size="lg" block onclick={() => (diagnostics = false)}>{m.close()}</Button>
  {/snippet}
</Sheet>
