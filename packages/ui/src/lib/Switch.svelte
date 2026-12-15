<script lang="ts">
  /**
   * Use with bind:checked, or set `controlled` to only report taps through `onchange` and show
   * exactly what `checked` says (for changes that are confirmed or applied elsewhere).
   */
  let {
    checked = $bindable(false),
    label,
    onchange,
    disabled = false,
    controlled = false,
  }: {
    checked: boolean;
    label: string;
    onchange?: (checked: boolean) => void;
    disabled?: boolean;
    controlled?: boolean;
  } = $props();

  function toggle() {
    if (disabled) return;
    const next = !checked;
    if (!controlled) checked = next;
    onchange?.(next);
  }
</script>

<button
  type="button"
  role="switch"
  aria-checked={checked}
  aria-label={label}
  {disabled}
  onclick={toggle}
  class="flex min-h-12 min-w-16 shrink-0 items-center justify-center disabled:opacity-50"
>
  <span
    class={[
      'relative h-8 w-14 rounded-full border transition-colors',
      checked ? 'border-primary bg-primary' : 'border-border bg-surface-2',
    ]}
  >
    <span
      class={[
        'absolute top-0.5 size-6 rounded-full transition-[left]',
        checked ? 'left-[1.625rem] bg-primary-foreground' : 'left-0.5 bg-muted',
      ]}
    ></span>
  </span>
</button>
