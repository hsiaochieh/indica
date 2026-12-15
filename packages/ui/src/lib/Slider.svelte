<script lang="ts">
  /**
   * A range slider styled entirely with theme tokens (no browser default colors, so the red theme
   * stays red). `oninput` fires while dragging, `onchange` when released.
   */
  let {
    value,
    min = 0,
    max = 100,
    step = 1,
    label,
    oninput,
    onchange,
  }: {
    value: number;
    min?: number;
    max?: number;
    step?: number;
    label: string;
    oninput?: (value: number) => void;
    onchange?: (value: number) => void;
  } = $props();

  const percent = $derived(((value - min) / (max - min)) * 100);
</script>

<input
  type="range"
  class="indica-slider"
  {min}
  {max}
  {step}
  {value}
  aria-label={label}
  style:--fill={`${percent}%`}
  oninput={(e) => oninput?.(Number(e.currentTarget.value))}
  onchange={(e) => onchange?.(Number(e.currentTarget.value))}
/>

<style>
  .indica-slider {
    appearance: none;
    -webkit-appearance: none;
    width: 100%;
    height: 3rem; /* touch target */
    background: transparent;
    cursor: pointer;
    touch-action: pan-y;
  }
  .indica-slider:focus-visible {
    outline: 2px solid var(--focus);
    outline-offset: 2px;
    border-radius: 0.75rem;
  }

  .indica-slider::-webkit-slider-runnable-track {
    height: 0.5rem;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: linear-gradient(to right, var(--primary) var(--fill), var(--surface-2) var(--fill));
  }
  .indica-slider::-webkit-slider-thumb {
    -webkit-appearance: none;
    width: 1.75rem;
    height: 1.75rem;
    margin-top: calc(0.25rem - 0.875rem - 1px);
    border-radius: 999px;
    background: var(--primary);
    border: 3px solid var(--background);
    box-shadow: 0 0 0 1px var(--border);
  }

  .indica-slider::-moz-range-track {
    height: 0.5rem;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface-2);
  }
  .indica-slider::-moz-range-progress {
    height: 0.5rem;
    border-radius: 999px;
    background: var(--primary);
  }
  .indica-slider::-moz-range-thumb {
    width: 1.75rem;
    height: 1.75rem;
    border-radius: 999px;
    background: var(--primary);
    border: 3px solid var(--background);
  }
</style>
