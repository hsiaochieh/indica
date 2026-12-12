<script lang="ts">
  /**
   * Tone plus a distinct shape, so state is readable in the red theme where hues are all red:
   * ok = filled circle, busy = pulsing ring, warn = triangle, bad = square, off = hollow circle.
   */
  let { tone }: { tone: 'ok' | 'busy' | 'warn' | 'bad' | 'off' } = $props();
</script>

<svg viewBox="0 0 12 12" class="size-3 shrink-0" aria-hidden="true">
  {#if tone === 'ok'}
    <circle cx="6" cy="6" r="5" fill="var(--success)" />
  {:else if tone === 'busy'}
    <circle cx="6" cy="6" r="4" fill="none" stroke="var(--primary)" stroke-width="2" class="animate-pulse" />
  {:else if tone === 'warn'}
    <path d="M6 1 L11 11 H1 Z" fill="var(--warning)" />
  {:else if tone === 'bad'}
    <rect x="1.5" y="1.5" width="9" height="9" fill="var(--danger)" />
  {:else}
    <circle cx="6" cy="6" r="4" fill="none" stroke="var(--muted)" stroke-width="2" />
  {/if}
</svg>
