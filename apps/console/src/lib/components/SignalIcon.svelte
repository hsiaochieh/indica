<script lang="ts">
  import Wifi from '@lucide/svelte/icons/wifi';
  import WifiHigh from '@lucide/svelte/icons/wifi-high';
  import WifiLow from '@lucide/svelte/icons/wifi-low';
  import WifiZero from '@lucide/svelte/icons/wifi-zero';

  let { signal }: { signal: number } = $props();
  const Icon = $derived(signal >= 70 ? Wifi : signal >= 45 ? WifiHigh : signal >= 20 ? WifiLow : WifiZero);
</script>

<Icon class="size-4 shrink-0" aria-hidden="true" />
