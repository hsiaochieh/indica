<script lang="ts">
  import QRCode from 'qrcode';

  let { text, size = 144, label }: { text: string; size?: number; label: string } = $props();

  const margin = 2;
  const qr = $derived(QRCode.create(text, { errorCorrectionLevel: 'M' }));
  const count = $derived(qr.modules.size);
  const path = $derived.by(() => {
    let d = '';
    for (let row = 0; row < count; row++) {
      for (let col = 0; col < count; col++) {
        if (qr.modules.get(row, col)) d += `M${col + margin} ${row + margin}h1v1h-1z`;
      }
    }
    return d;
  });
</script>

<svg
  viewBox={`0 0 ${count + margin * 2} ${count + margin * 2}`}
  width={size}
  height={size}
  role="img"
  aria-label={label}
  shape-rendering="crispEdges"
  class="shrink-0 rounded-md"
>
  <rect width={count + margin * 2} height={count + margin * 2} fill="var(--qr-bg)" />
  <path d={path} fill="var(--qr-fg)" />
</svg>
