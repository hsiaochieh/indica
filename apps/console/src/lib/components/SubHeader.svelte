<script lang="ts">
  import ChevronLeft from '@lucide/svelte/icons/chevron-left';
  import { m } from '#lib/paraglide/messages.js';

  let { title, back }: { title: string; back: string } = $props();
</script>

<div class="flex h-14 shrink-0 items-center gap-1 border-b border-border px-1">
  <a href={back} class="flex min-h-12 items-center gap-1 rounded-xl px-2 text-primary active:bg-surface-2">
    <ChevronLeft class="size-6" aria-hidden="true" />
    <span>{m.back()}</span>
  </a>
  <h1 class="min-w-0 flex-1 truncate pe-3 text-center font-semibold">{title}</h1>
  <span class="w-16 shrink-0"></span>
</div>
