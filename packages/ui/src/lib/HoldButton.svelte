<script lang="ts">
  import type { Snippet } from 'svelte';

  /** A button that only acts after being held, so a brushed screen does nothing. */
  let {
    label,
    hint,
    duration = 2000,
    variant = 'danger',
    disabled = false,
    onconfirm,
    icon,
  }: {
    label: string;
    hint?: string;
    duration?: number;
    variant?: 'danger' | 'secondary';
    disabled?: boolean;
    onconfirm: () => void;
    icon?: Snippet;
  } = $props();

  const hintId = `hold-${Math.random().toString(36).slice(2, 8)}`;
  let holding = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;

  function start() {
    if (disabled || holding) return;
    holding = true;
    timer = setTimeout(() => {
      holding = false;
      onconfirm();
    }, duration);
  }

  function cancel() {
    clearTimeout(timer);
    holding = false;
  }

  function onkeydown(event: KeyboardEvent) {
    if ((event.key === ' ' || event.key === 'Enter') && !event.repeat) {
      event.preventDefault();
      start();
    }
  }
</script>

<button
  type="button"
  {disabled}
  aria-describedby={hint ? hintId : undefined}
  onpointerdown={start}
  onpointerup={cancel}
  onpointerleave={cancel}
  onpointercancel={cancel}
  {onkeydown}
  onkeyup={cancel}
  onblur={cancel}
  oncontextmenu={(e) => e.preventDefault()}
  class={[
    'relative flex min-h-14 w-full touch-none flex-col items-center justify-center overflow-hidden rounded-xl border px-3 select-none disabled:opacity-50',
    variant === 'danger' ? 'border-danger text-danger' : 'border-border text-foreground',
    'bg-surface-2',
  ]}
>
  <span
    aria-hidden="true"
    class={['absolute inset-0 origin-left', variant === 'danger' ? 'bg-danger/25' : 'bg-primary/25']}
    style:transform={holding ? 'scaleX(1)' : 'scaleX(0)'}
    style:transition={`transform ${holding ? duration : 150}ms linear`}
  ></span>
  <span class="relative flex items-center gap-2 font-medium">{@render icon?.()}{label}</span>
  {#if hint}<span id={hintId} class="relative text-xs text-muted">{hint}</span>{/if}
</button>
