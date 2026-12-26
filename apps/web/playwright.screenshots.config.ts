import { defineConfig } from '@playwright/test';

// The README's screenshots, apart from the tests: `make screenshots`.
const port = Number(process.env.PREVIEW_PORT ?? 4173);

export default defineConfig({
	webServer: {
		command: `pnpm run build && pnpm run preview --port ${port} --strictPort`,
		port,
		// A closed port: a request no test answers must not reach the developer's own API.
		env: { API_PORT: '9' }
	},
	testDir: 'screenshots',
	testMatch: '**/*.shots.ts',
	// Chrome, not Playwright's Chromium, which has no PDF viewer for the CV and the letter.
	use: {
		baseURL: `http://localhost:${port}`,
		channel: 'chrome',
		// The screenshots' scale for the whole browser: with the page's alone, the PDF viewer
		// draws at half its frame's width.
		launchOptions: { args: ['--force-device-scale-factor=2'] }
	}
});
