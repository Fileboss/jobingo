import { goto } from '$app/navigation';
import { resolve } from '$app/paths';
import { api } from '#lib/api/client.ts';

/** Opens the workshop on a new, empty letter for this application. */
export async function composeLetter(applicationId: number) {
	const { data } = await api.POST('/api/applications/{application_id}/letters/empty', {
		params: { path: { application_id: applicationId } }
	});
	if (!data) throw new Error('no letter');
	await goto(resolve('/lettres/[id]', { id: String(data.id) }));
}
