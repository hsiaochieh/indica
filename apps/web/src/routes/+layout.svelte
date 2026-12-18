<script lang="ts">
  import '../app.css';
  import type { Snippet } from 'svelte';
  import { Toaster } from '@indica/ui';
  import { getLocale } from '#lib/paraglide/runtime.js';
  import Header from '#lib/components/Header.svelte';
  import { theme } from '#lib/theme.svelte.ts';

  let { children }: { children: Snippet } = $props();

  $effect(() => {
    document.documentElement.dataset.theme = theme.applied;
  });
  $effect(() => {
    document.documentElement.lang = getLocale();
  });
</script>

<div class="flex h-dvh flex-col bg-background text-foreground">
  <Header />
  <main class="min-h-0 flex-1 overflow-y-auto">{@render children()}</main>
</div>
<Toaster />
