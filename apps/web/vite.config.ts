import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { paraglideVitePlugin } from '@inlang/paraglide-js';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

// The web API; in docker compose it is the web-api service.
const api = process.env.INDICA_WEB_API ?? 'http://localhost:8080';

export default defineConfig({
  plugins: [
    tailwindcss(),
    paraglideVitePlugin({
      project: '../../packages/i18n/project.inlang',
      outdir: './src/lib/paraglide',
      // The browser's language, unless the user picked one (kept in localStorage).
      strategy: ['localStorage', 'preferredLanguage', 'baseLocale'],
    }),
    // Static SPA: the web backend serves build/ and falls back to index.html.
    sveltekit({ adapter: adapter({ fallback: 'index.html' }) }),
  ],
  // noVNC uses top-level await.
  build: { target: 'es2022' },
  server: {
    allowedHosts: ['web'],
    proxy: { '/api': { target: api, ws: true } },
  },
});
