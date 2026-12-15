<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLButtonAttributes } from 'svelte/elements';
  import LoaderCircle from '@lucide/svelte/icons/loader-circle';

  type Props = HTMLButtonAttributes & {
    variant?: 'primary' | 'secondary' | 'danger' | 'ghost';
    size?: 'md' | 'lg';
    block?: boolean;
    loading?: boolean;
    children?: Snippet;
  };

  let {
    variant = 'secondary',
    size = 'md',
    block = false,
    loading = false,
    type = 'button',
    disabled,
    class: className = '',
    children,
    ...rest
  }: Props = $props();

  const variants = {
    primary: 'bg-primary text-primary-foreground',
    secondary: 'bg-surface-2 text-foreground border border-border',
    danger: 'bg-danger text-danger-foreground',
    ghost: 'text-primary',
  };
  const sizes = { md: 'min-h-12 px-4 text-base', lg: 'min-h-14 px-5 text-lg' };
</script>

<button
  {...rest}
  {type}
  disabled={disabled || loading}
  aria-busy={loading || undefined}
  class={[
    'inline-flex items-center justify-center gap-2 rounded-xl font-medium select-none',
    'transition active:scale-[0.98] disabled:opacity-50 disabled:active:scale-100',
    variants[variant],
    sizes[size],
    block && 'w-full',
    className,
  ]}
>
  {#if loading}<LoaderCircle class="size-5 animate-spin" aria-hidden="true" />{/if}
  {@render children?.()}
</button>
