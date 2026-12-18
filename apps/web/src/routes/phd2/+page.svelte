<script lang="ts">
  import Phd2Desktop from '#lib/components/Phd2Desktop.svelte';
  import { theme } from '#lib/theme.svelte.ts';
</script>

<Phd2Desktop red={theme.applied === 'red'} />
