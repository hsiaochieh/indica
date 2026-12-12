<script lang="ts">
  import { toasts } from './toast.svelte';
</script>

<div class="pointer-events-none fixed inset-x-2 top-14 z-50 flex flex-col gap-2">
  {#each toasts.items as toast (toast.id)}
    <button
      type="button"
      role={toast.tone === 'error' ? 'alert' : 'status'}
      onclick={() => toasts.dismiss(toast.id)}
      class={[
        'pointer-events-auto rounded-xl border px-4 py-3 text-start shadow-lg',
        toast.tone === 'error'
          ? 'border-danger bg-surface text-danger'
          : 'border-border bg-surface text-foreground',
      ]}
    >
      {toast.message}
    </button>
  {/each}
</div>
