declare const process: {env: Record<string, string | undefined>};
import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
export default defineConfig({base: process.env.GITHUB_PAGES === 'true' ? '/poe2-patch-notes/' : '/',plugins:[react(),tailwindcss()]});
