<script lang="ts">
  import { Keyboard } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';

  /** The on-screen keyboard with the console's translated key labels. */
  let {
    value = $bindable(''),
    layout = 'text',
    maxlength,
    ondone,
  }: { value: string; layout?: 'text' | 'ip'; maxlength?: number; ondone?: () => void } = $props();
</script>

<Keyboard
  bind:value
  {layout}
  {maxlength}
  {ondone}
  doneLabel={m.done()}
  spaceLabel={m.key_space()}
  backspaceLabel={m.key_backspace()}
  shiftLabel={m.key_shift()}
/>
