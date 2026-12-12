<script lang="ts">
  let {
    checked = $bindable(false),
    label,
    onchange,
    disabled = false,
  }: { checked: boolean; label: string; onchange?: (checked: boolean) => void; disabled?: boolean } =
    $props();

  function toggle() {
    if (disabled) return;
    checked = !checked;
    onchange?.(checked);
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
