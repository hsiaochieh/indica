<script lang="ts">
  import type { Snippet } from 'svelte';

  let {
    title,
    action,
    plain = false,
    children,
  }: { title?: string; action?: Snippet; plain?: boolean; children: Snippet } = $props();
</script>

<section class="flex flex-col gap-2">
  {#if title || action}
    <div class="flex min-h-8 items-center justify-between px-1">
      {#if title}
        <h2 class="text-xs font-semibold tracking-wider text-muted uppercase">{title}</h2>
      {/if}
      {@render action?.()}
    </div>
  {/if}
  {#if plain}
    {@render children()}
  {:else}
    <div class="rounded-2xl border border-border bg-surface">{@render children()}</div>
  {/if}
</section>
