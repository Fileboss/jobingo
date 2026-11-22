import createClient from 'openapi-fetch';
import { goto } from '$app/navigation';
import { resolve } from '$app/paths';
import type { paths } from './schema';

// Same origin as the page: in development, Vite proxies /api to FastAPI.
export const api = createClient<paths>();

/** The login screen, which brings the user back to `from` once logged in. */
export function loginPath(from: string): string {
	return `${resolve('/connexion')}?suite=${encodeURIComponent(from)}`;
}

/** Where a login may return to: a path of this app only, never another site. */
export function returnPath(suite: string | null): string {
	// Parsed as the browser would: `/\\evil.example` is another site, like `//evil.example`.
	const target = suite?.startsWith('/') ? new URL(suite, location.origin) : null;
	return target?.origin === location.origin
		? target.pathname + target.search + target.hash
		: resolve('/cv');
}

// A session that ends (expired, logged out elsewhere, new password) sends any screen to
// the login, which then returns to it. The login's own refusal is the screen's to show.
api.use({
	onResponse({ request, response }) {
		const { pathname } = new URL(request.url);
		if (response.status === 401 && pathname !== '/api/session') {
			const here = location.pathname + location.search;
			// eslint-disable-next-line svelte/no-navigation-without-resolve -- loginPath resolves it
			if (location.pathname !== resolve('/connexion')) goto(loginPath(here));
		}
	}
});
