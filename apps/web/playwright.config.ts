import { defineConfig } from '@playwright/test';

// Each worktree has its own port (scripts/worktree.sh).
const port = Number(process.env.PREVIEW_PORT ?? 4173);

export default defineConfig({
	webServer: {
		command: `pnpm run build && pnpm run preview --port ${port} --strictPort`,
		port,
		// A closed port: a request no test answers must not reach the developer's own API.
		env: { API_PORT: '9' }
	},
	testMatch: '**/*.e2e.{ts,js}'
});
