<script lang="ts">
  import type { Snippet } from 'svelte';
  import ChevronRight from '@lucide/svelte/icons/chevron-right';

  type Props = {
    label: string;
    value?: string;
    href?: string;
    onclick?: () => void;
    chevron?: boolean;
    disabled?: boolean;
    leading?: Snippet;
    trailing?: Snippet;
    sub?: string;
  };

  let { label, value, href, onclick, chevron, disabled = false, leading, trailing, sub }: Props =
    $props();

  const interactive = $derived(Boolean(href || onclick));
  const showChevron = $derived(chevron ?? interactive);
  const rowClass = 'flex min-h-14 w-full items-center gap-3 px-4 py-2 text-start';
</script>

{#snippet content()}
  {@render leading?.()}
  <span class="flex min-w-0 flex-1 flex-col">
    <span class="truncate">{label}</span>
    {#if sub}<span class="truncate text-sm text-muted">{sub}</span>{/if}
  </span>
  {#if value}<span class="shrink-0 text-muted">{value}</span>{/if}
  {@render trailing?.()}
  {#if showChevron}<ChevronRight class="size-5 shrink-0 text-muted" aria-hidden="true" />{/if}
{/snippet}

{#if href && !disabled}
  <a {href} class={[rowClass, 'active:bg-surface-2']}>{@render content()}</a>
{:else if onclick}
  <button type="button" {onclick} {disabled} class={[rowClass, 'active:bg-surface-2 disabled:opacity-50']}>
    {@render content()}
  </button>
{:else}
  <div class={[rowClass, disabled && 'opacity-50']}>{@render content()}</div>
{/if}
