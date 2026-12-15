<script lang="ts">
  import Eye from '@lucide/svelte/icons/eye';
  import EyeOff from '@lucide/svelte/icons/eye-off';

  /**
   * A field edited with the on-screen keyboard. It is not a native <input>, so tapping it never
   * opens a phone's or the kiosk's own keyboard; the page shows <Keyboard> for the active field.
   */
  let {
    label,
    value,
    active = false,
    masked = false,
    error,
    placeholder = '',
    showLabel,
    hideLabel,
    onactivate,
  }: {
    label: string;
    value: string;
    active?: boolean;
    masked?: boolean;
    error?: string;
    placeholder?: string;
    showLabel?: string;
    hideLabel?: string;
    onactivate?: () => void;
  } = $props();

  let reveal = $state(false);
  const shown = $derived(masked && !reveal ? '•'.repeat(value.length) : value);
</script>

<div class="flex flex-col gap-1">
  <span class="px-1 text-sm text-muted">{label}</span>
  <div class="flex gap-2">
    <div
      role="textbox"
      tabindex="0"
      aria-label={label}
      aria-invalid={error ? true : undefined}
      class={[
        'flex min-h-12 min-w-0 flex-1 items-center rounded-xl border bg-surface-2 px-3',
        active ? 'border-primary ring-2 ring-primary/40' : error ? 'border-danger' : 'border-border',
      ]}
      onclick={onactivate}
      onfocus={onactivate}
      onkeydown={() => {}}
    >
      {#if value}
        <span class="truncate font-mono text-lg">{shown}</span>
      {:else if !active}
        <span class="truncate text-muted">{placeholder}</span>
      {/if}
      {#if active}<span class="ms-0.5 h-6 w-0.5 shrink-0 animate-pulse bg-primary"></span>{/if}
    </div>
    {#if masked}
      <button
        type="button"
        class="flex min-h-12 min-w-12 items-center justify-center rounded-xl border border-border bg-surface-2"
        aria-label={reveal ? hideLabel : showLabel}
        aria-pressed={reveal}
        onclick={() => (reveal = !reveal)}
      >
        {#if reveal}<EyeOff class="size-5" />{:else}<Eye class="size-5" />{/if}
      </button>
    {/if}
  </div>
  {#if error}<span class="px-1 text-sm text-danger" role="alert">{error}</span>{/if}
</div>
