<script lang="ts" generics="T extends string | number">
  import type { Component } from 'svelte';

  type Option = { value: T; label: string; icon?: Component<{ class?: string }> };

  let {
    options,
    value = $bindable(),
    label,
    onchange,
    disabled = false,
  }: {
    options: Option[];
    value: T;
    label: string;
    onchange?: (value: T) => void;
    disabled?: boolean;
  } = $props();

  function select(next: T) {
    if (next === value || disabled) return;
    value = next;
    onchange?.(next);
  }
</script>

<div
  role="radiogroup"
  aria-label={label}
  class="flex gap-1 rounded-xl border border-border bg-surface-2 p-1"
>
  {#each options as option (option.value)}
    {@const selected = option.value === value}
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      {disabled}
      onclick={() => select(option.value)}
      class={[
        'flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-lg px-2 text-sm font-medium',
        selected ? 'bg-primary text-primary-foreground' : 'text-foreground active:bg-surface',
        disabled && 'opacity-50',
      ]}
    >
      {#if option.icon}<option.icon class="size-4" />{/if}
      <span class="truncate">{option.label}</span>
    </button>
  {/each}
</div>
