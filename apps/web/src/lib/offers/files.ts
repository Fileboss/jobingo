import { api } from '#lib/api/client.ts';
import { readBase64 } from '#lib/files.ts';

/** What the file picker offers. A dropped file of another kind is still sent: the server
 * reads its kind from its bytes, and says why when it cannot read it. */
export const OFFER_FILE_TYPES = '.txt,.md,.markdown,.doc,.docx,.odt,.pdf';
const MAX_BYTES = 10 * 1024 * 1024;

/** The text of an offer given as a file, or why it could not be read, in French. */
export async function readOfferFile(file: File): Promise<{ text: string } | { problem: string }> {
	if (file.size > MAX_BYTES) return { problem: 'fichier trop lourd (10 Mo au maximum).' };
	try {
		const { data, error, response } = await api.POST('/api/offers/file', {
			body: { data_base64: await readBase64(file) }
		});
		if (data) return { text: data.text };
		// The old Word format is read by a program not yet tried on real files: say so.
		if (/\.doc$/i.test(file.name) && response.status === 400 && error && 'message' in error)
			return { problem: `${error.message} (format .doc expérimental)` };
		return { problem: error && 'message' in error ? error.message : 'lecture refusée.' };
	} catch {
		return { problem: 'le serveur ne répond pas. Réessayez.' };
	}
}
