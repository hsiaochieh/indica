<script lang="ts">
  import Minus from '@lucide/svelte/icons/minus';
  import Moon from '@lucide/svelte/icons/moon';
  import Plus from '@lucide/svelte/icons/plus';
  import Sun from '@lucide/svelte/icons/sun';
  import { Button, ListRow, Section, Segmented, Sheet } from '@indica/ui';
  import { m } from '#lib/paraglide/messages.js';
  import { updateDisplay } from '#lib/display.ts';
  import { consoleState as app } from '#lib/state.svelte.ts';
  import type { Language, Orientation, Theme } from '#lib/types.ts';
  import RedIcon from './RedIcon.svelte';

  const display = $derived(app.display);
  const brightness = $derived(
    display ? (display.theme === 'red' ? display.redBrightness : display.brightness) : 60,
  );

  // Languages are listed in their own names and never translated.
  const languages: { value: Language; label: string }[] = [
    { value: 'en', label: 'English' },
    { value: 'zh-TW', label: '繁體中文' },
  ];
  let choosingLanguage = $state(false);

  // The slider sends its value when released; the steppers send immediately.
  let sliding = $state<number | null>(null);
  function step(delta: number) {
    void updateDisplay({ brightness: Math.min(100, Math.max(5, brightness + delta)) });
  }
</script>

{#if display}
  <div class="flex flex-col gap-4 p-3">
    <Section title={m.display_theme()} plain>
      <Segmented
        label={m.display_theme()}
        value={display.theme}
        options={[
          { value: 'light' as Theme, label: m.theme_light(), icon: Sun },
          { value: 'dark' as Theme, label: m.theme_dark(), icon: Moon },
          { value: 'red' as Theme, label: m.theme_red(), icon: RedIcon },
        ]}
        onchange={(theme) => updateDisplay({ theme })}
      />
      <p class="px-1 text-sm text-muted">{m.display_red_note()}</p>
    </Section>

    <Section title={m.display_brightness()} plain>
      <div class="flex items-center gap-3">
        <Button aria-label={m.brightness_down()} class="min-w-12 px-0" onclick={() => step(-5)}>
          <Minus class="size-5" />
        </Button>
        <div class="flex flex-1 flex-col items-center">
          <input
            type="range"
            min="5"
            max="100"
            step="1"
            value={sliding ?? brightness}
            aria-label={m.display_brightness()}
            class="h-12 w-full accent-[var(--primary)]"
            oninput={(e) => (sliding = Number(e.currentTarget.value))}
            onchange={(e) => {
              sliding = null;
              void updateDisplay({ brightness: Number(e.currentTarget.value) });
            }}
          />
          <span class="text-sm tabular-nums">{sliding ?? brightness} %</span>
        </div>
        <Button aria-label={m.brightness_up()} class="min-w-12 px-0" onclick={() => step(5)}>
          <Plus class="size-5" />
        </Button>
      </div>
    </Section>

    <Section title={m.display_timeout()} plain>
      <Segmented
        label={m.display_timeout()}
        value={display.timeoutS}
        options={[
          { value: 0, label: m.timeout_never() },
          { value: 60, label: m.timeout_min({ n: '1' }) },
          { value: 300, label: m.timeout_min({ n: '5' }) },
          { value: 900, label: m.timeout_min({ n: '15' }) },
        ]}
        onchange={(timeoutS) => updateDisplay({ timeoutS })}
      />
      <p class="px-1 text-sm text-muted">{m.display_timeout_note()}</p>
    </Section>

    <Section title={m.display_orientation()} plain>
      <Segmented
        label={m.display_orientation()}
        value={display.orientation}
        options={[
          { value: 'portrait' as Orientation, label: m.orientation_portrait() },
          { value: 'portrait-flipped' as Orientation, label: m.orientation_flipped() },
        ]}
        onchange={(orientation) => updateDisplay({ orientation })}
      />
    </Section>

    <Section title={m.display_language()}>
      <ListRow
        label={languages.find((l) => l.value === display.language)?.label ?? display.language}
        onclick={() => (choosingLanguage = true)}
      />
    </Section>
  </div>

  <Sheet bind:open={choosingLanguage} title={m.display_language()}>
    {#snippet actions()}
      {#each languages as language (language.value)}
        <Button
          size="lg"
          block
          variant={language.value === display.language ? 'primary' : 'secondary'}
          lang={language.value}
          onclick={() => {
            choosingLanguage = false;
            void updateDisplay({ language: language.value });
          }}
        >
          {language.label}
        </Button>
      {/each}
    {/snippet}
  </Sheet>
{/if}
