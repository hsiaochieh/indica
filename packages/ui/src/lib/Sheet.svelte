<script lang="ts">
  import type { Snippet } from 'svelte';

  let {
    open = $bindable(false),
    title,
    onclose,
    children,
    actions,
  }: {
    open: boolean;
    title: string;
    onclose?: () => void;
    children?: Snippet;
    actions?: Snippet;
  } = $props();

  const id = `sheet-${Math.random().toString(36).slice(2, 8)}`;

  function close() {
    open = false;
    onclose?.();
  }

  function focusFirst(node: HTMLElement) {
    node.querySelector<HTMLElement>('button, [href], [tabindex]:not([tabindex="-1"])')?.focus();
  }
</script>

<svelte:window onkeydown={(e) => open && e.key === 'Escape' && close()} />

{#if open}
  <div class="fixed inset-0 z-40 flex items-end bg-[var(--overlay)]" role="presentation" onclick={close}>
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby={id}
      tabindex="-1"
      class="w-full rounded-t-2xl border-t border-border bg-surface p-4 pb-6"
      onclick={(e) => e.stopPropagation()}
      onkeydown={(e) => e.stopPropagation()}
      {@attach focusFirst}
    >
      <h2 {id} class="mb-2 text-lg font-semibold">{title}</h2>
      {#if children}<div class="mb-4 text-muted">{@render children()}</div>{/if}
      <div class="flex flex-col gap-2">{@render actions?.()}</div>
    </div>
  </div>
{/if}
