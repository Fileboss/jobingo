import { api } from '#lib/api/client.ts';

/** Who is logged in, and what this server offers. Unknown (null) until `/api/me` answers. */
class Account {
	username = $state<string | null>(null);
	// Off on the hosted release: the screens hide what the server would refuse.
	mailEnabled = $state<boolean | null>(null);
	// Whether this account sees « Suivi de l'IA » (OBSERVABILITY_USERS on the server).
	observability = $state<boolean | null>(null);

	// The PDF beside an adapted CV while it is edited: this account's own setting.
	cvPreview = $state<boolean | null>(null);

	async load() {
		try {
			const { data } = await api.GET('/api/me');
			this.username = data?.username ?? null;
			this.mailEnabled = data?.mail_enabled ?? null;
			this.observability = data?.observability ?? null;
			this.cvPreview = data?.cv_preview ?? true;
		} catch {
			this.cvPreview ??= true;
			// Unreachable server: each screen says so with its own data.
		}
	}

	/** False when the server did not keep it: the choice then lasts as long as the tab. */
	async setCvPreview(on: boolean): Promise<boolean> {
		this.cvPreview = on;
		try {
			const { response } = await api.PUT('/api/me/preferences', { body: { cv_preview: on } });
			return response.ok;
		} catch {
			return false;
		}
	}

	clear() {
		this.username = null;
		this.mailEnabled = null;
		this.observability = null;
		this.cvPreview = null;
	}
}

export const account = new Account();
