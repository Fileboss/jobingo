import { api } from '#lib/api/client.ts';

/** Who is logged in, and what this server offers. Unknown (null) until `/api/me` answers. */
class Account {
	username = $state<string | null>(null);
	// Off on the hosted release: the screens hide what the server would refuse.
	mailEnabled = $state<boolean | null>(null);

	async load() {
		try {
			const { data } = await api.GET('/api/me');
			this.username = data?.username ?? null;
			this.mailEnabled = data?.mail_enabled ?? null;
		} catch {
			// Unreachable server: each screen says so with its own data.
		}
	}

	clear() {
		this.username = null;
		this.mailEnabled = null;
	}
}

export const account = new Account();
