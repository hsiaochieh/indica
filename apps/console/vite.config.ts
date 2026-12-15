import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { paraglideVitePlugin } from '@inlang/paraglide-js';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

// The console API; in docker compose it is the console-api service.
const api = process.env.INDICA_CONSOLE_API ?? 'http://localhost:8081';

export default defineConfig({
  plugins: [
    tailwindcss(),
    paraglideVitePlugin({
      project: '../../packages/i18n/project.inlang',
      outdir: './src/lib/paraglide',
      // The console's language comes from its display settings (the console API), not the browser.
      strategy: ['globalVariable', 'baseLocale'],
    }),
    // Static SPA: the console API serves build/ and falls back to index.html.
    sveltekit({ adapter: adapter({ fallback: 'index.html' }) }),
  ],
  server: {
    // "console" is this dev server's hostname inside docker compose (used by tools/console_screenshots.py).
    allowedHosts: ['console'],
    proxy: { '/api': { target: api, ws: true } },
  },
});
