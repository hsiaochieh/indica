<script lang="ts">
  import ArrowBigUp from '@lucide/svelte/icons/arrow-big-up';
  import Delete from '@lucide/svelte/icons/delete';

  /**
   * On-screen keyboard for the kiosk, which has no system keyboard.
   * Edits `value` directly. Also accepts a physical keyboard while `active`, for development.
   */
  let {
    value = $bindable(''),
    layout = 'text',
    maxlength,
    active = true,
    doneLabel,
    spaceLabel,
    backspaceLabel,
    shiftLabel,
    ondone,
  }: {
    value: string;
    layout?: 'text' | 'ip';
    maxlength?: number;
    active?: boolean;
    doneLabel: string;
    spaceLabel: string;
    backspaceLabel: string;
    shiftLabel: string;
    ondone?: () => void;
  } = $props();

  type Page = 'lower' | 'upper' | 'sym1' | 'sym2' | 'ip';
  const letters = [
    ['q', 'w', 'e', 'r', 't', 'y', 'u', 'i', 'o', 'p'],
    ['a', 's', 'd', 'f', 'g', 'h', 'j', 'k', 'l'],
    ['shift', 'z', 'x', 'c', 'v', 'b', 'n', 'm', 'backspace'],
    ['sym1', 'space', '.', 'done'],
  ];
  const pages: Record<Page, string[][]> = {
    lower: letters,
    upper: letters.map((row) => row.map((k) => (k.length === 1 ? k.toUpperCase() : k))),
    sym1: [
      ['1', '2', '3', '4', '5', '6', '7', '8', '9', '0'],
      ['-', '_', '@', '#', '$', '%', '&', '*', '(', ')'],
      ['sym2', '.', ',', '?', '!', "'", '"', 'backspace'],
      ['abc', 'space', '/', 'done'],
    ],
    sym2: [
      ['[', ']', '{', '}', '<', '>', '^', '`', '~', '|'],
      ['\\', ':', ';', '+', '='],
      ['sym1', '.', ',', '?', '!', 'backspace'],
      ['abc', 'space', '/', 'done'],
    ],
    ip: [
      ['1', '2', '3'],
      ['4', '5', '6'],
      ['7', '8', '9'],
      ['.', '0', 'backspace'],
      ['done'],
    ],
  };

  let page = $state<Page>('lower');
  $effect.pre(() => {
    page = layout === 'ip' ? 'ip' : 'lower';
  });

  const labels: Record<string, string> = { sym1: '?123', sym2: '#+=', abc: 'ABC' };

  function type(ch: string) {
    if (maxlength !== undefined && value.length >= maxlength) return;
    if (layout === 'ip' && !/[0-9.]/.test(ch)) return;
    value += ch;
    if (page === 'upper') page = 'lower';
  }

  function press(key: string) {
    switch (key) {
      case 'shift':
        page = page === 'upper' ? 'lower' : 'upper';
        break;
      case 'backspace':
        value = value.slice(0, -1);
        break;
      case 'space':
        type(' ');
        break;
      case 'done':
        ondone?.();
        break;
      case 'sym1':
      case 'sym2':
        page = key;
        break;
      case 'abc':
        page = 'lower';
        break;
      default:
        type(key);
    }
  }

  function onkeydown(event: KeyboardEvent) {
    if (!active || event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) return;
    if (event.key === 'Backspace') press('backspace');
    else if (event.key === 'Enter') press('done');
    else if (event.key.length === 1) type(event.key);
    else return;
    event.preventDefault();
  }

  function width(key: string) {
    if (key === 'space') return 'flex-[4]';
    if (key === 'done') return layout === 'ip' ? 'flex-1' : 'flex-[2]';
    if (key === 'shift' || key === 'backspace' || key in labels) return 'flex-[1.5]';
    return 'flex-1';
  }
</script>

<svelte:window {onkeydown} />

<div class="flex flex-col gap-1.5 border-t border-border bg-surface p-1.5 select-none" role="group">
  {#each pages[page] as row, r (`${page}-${r}`)}
    <div class="flex gap-1.5">
      {#each row as key, k (`${page}-${r}-${k}`)}
        <button
          type="button"
          onclick={() => press(key)}
          aria-label={key === 'space'
            ? spaceLabel
            : key === 'backspace'
              ? backspaceLabel
              : key === 'shift'
                ? shiftLabel
                : undefined}
          aria-pressed={key === 'shift' ? page === 'upper' : undefined}
          class={[
            'flex h-12 min-w-0 items-center justify-center rounded-lg text-lg active:brightness-125',
            width(key),
            key === 'done'
              ? 'bg-primary font-medium text-primary-foreground'
              : key.length === 1
                ? 'bg-surface-2 text-foreground'
                : 'bg-background text-foreground',
          ]}
        >
          {#if key === 'shift'}
            <ArrowBigUp class={['size-5', page === 'upper' && 'fill-current']} />
          {:else if key === 'backspace'}
            <Delete class="size-5" />
          {:else if key === 'space'}
            <span class="text-sm text-muted">{spaceLabel}</span>
          {:else if key === 'done'}
            {doneLabel}
          {:else if key in labels}
            <span class="text-sm">{labels[key]}</span>
          {:else}
            {key}
          {/if}
        </button>
      {/each}
    </div>
  {/each}
</div>
