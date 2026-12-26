import { api } from '#lib/api/client.ts';
import type { components } from '#lib/api/schema.d.ts';
import { drop, keep, take } from '#lib/unsaved/unsaved.svelte.ts';

export type LetterView = components['schemas']['LetterView'];
export type Paragraph = components['schemas']['LetterParagraph'];
export type LetterBlock = components['schemas']['LetterBlock'];
type LetterText = components['schemas']['LetterText'];
type Content = { paragraphs: Paragraph[]; recipient: string };
type Pdf = { url: string; pages: number; filename: string };

const SAVE_DELAY_MS = 500;

/** The last save of a screen the user left, by letter: a new visit waits for it, or it would
 * land after the new visit's own. */
// eslint-disable-next-line svelte/prefer-svelte-reactivity -- never shown
const departures = new Map<number, Promise<boolean>>();

const keyOf = (content: Content) => JSON.stringify([content.paragraphs, content.recipient]);

function filenameOf(response: Response) {
	const header = response.headers.get('Content-Disposition') ?? '';
	return /filename="([^"]+)"/.exec(header)?.[1] ?? 'lettre.pdf';
}

/** One letter: its paragraphs, saved as the user composes them, the whole of it as text to
 * copy, and its real PDF, produced only while the preview is open or for a download. */
export class LetterEditor {
	status = $state<'loading' | 'ready' | 'missing' | 'unavailable'>('loading');
	letter = $state.raw<LetterView | null>(null);
	paragraphs = $state<Paragraph[]>([]);
	recipient = $state('');
	previewing = $state(false);
	preview = $state.raw<Pdf | null>(null);
	/** The stored letter, whole, from the greeting to the signature. */
	text = $state.raw<LetterText | null>(null);
	/** Pages of the last PDF produced, 0 before any. */
	pages = $state(0);
	busy = $state(false);
	downloading = $state(false);
	/** The paragraph being adapted, `all` for the whole letter. */
	adapting = $state<string | null>(null);
	failure = $state<string | null>(null);
	/** `text` may not be the letter's: the last save, or the reading that follows, failed. */
	textFailed = $state(false);

	#id: number;
	#timer: ReturnType<typeof setTimeout> | undefined;
	#tail: Promise<void> = Promise.resolve();
	#queued: Promise<void> | undefined;
	#storing: Promise<unknown> = Promise.resolve();
	/** Set once the screen is gone: its last save, the only one it still makes. */
	#departure: Promise<boolean> | undefined;
	#savedKey = $state('');
	/** What is on screen is not stored yet. */
	dirty = $derived(this.status === 'ready' && this.#key() !== this.#savedKey);

	constructor(id: number) {
		this.#id = id;
	}

	get #unsavedKey() {
		return `lettre:${this.#id}`;
	}

	#key() {
		return keyOf({ paragraphs: this.paragraphs, recipient: this.recipient });
	}

	async load() {
		this.status = 'loading';
		await departures.get(this.#id);
		try {
			const { data, response } = await api.GET('/api/letters/{letter_id}', {
				params: { path: { letter_id: this.#id } }
			});
			if (response.status === 404) {
				this.status = 'missing';
				return;
			}
			if (!data) throw new Error('no letter');
			this.letter = data;
			this.paragraphs = data.paragraphs.map(({ id, name, text }) => ({ id, name, text }));
			this.recipient = data.recipient;
			this.#savedKey = this.#key();
			// Left before it could be saved: back on screen, and saved below.
			const kept = take<Content>(this.#unsavedKey);
			if (kept) ({ paragraphs: this.paragraphs, recipient: this.recipient } = kept);
			this.status = 'ready';
			void this.refresh();
		} catch {
			this.status = 'unavailable';
		}
	}

	/** What the model wrote for a paragraph, and what the checks said, if it wrote it. */
	trail(id: string) {
		return this.letter?.paragraphs.find((p) => p.id === id && p.proposed);
	}

	/** What the model proposes for a paragraph, while it still has the text it was made from. */
	proposal(paragraph: Paragraph) {
		const found = this.letter?.paragraphs.find((p) => p.id === paragraph.id)?.adaptation;
		return found && found.original === paragraph.text.trim() ? found : null;
	}

	/** Asks the model to adapt one paragraph, or all of them. Nothing changes in the letter:
	 * each proposal waits for the user. */
	async adapt(id?: string) {
		this.adapting = id ?? 'all';
		try {
			// The server adapts what is stored.
			await this.refresh();
			if (this.failure) return;
			const { data, error } = await api.POST('/api/letters/{letter_id}/adapt', {
				params: { path: { letter_id: this.#id } },
				body: { paragraph_ids: id ? [id] : null }
			});
			if (data) this.letter = data;
			else
				this.failure =
					error && 'message' in error ? String(error.message) : 'L’adaptation a échoué.';
		} catch {
			this.failure = 'Le serveur ne répond pas. Votre lettre est intacte ici : réessayez.';
		} finally {
			this.adapting = null;
		}
	}

	/** The user takes the proposal, or keeps their text: either way, it goes. */
	async settle(paragraph: Paragraph, accepted: boolean) {
		const proposal = this.proposal(paragraph);
		if (!proposal || !this.letter) return;
		this.letter = {
			...this.letter,
			paragraphs: this.letter.paragraphs.map((p) =>
				p.id === paragraph.id ? { ...p, adaptation: null } : p
			)
		};
		if (accepted) {
			paragraph.text = proposal.proposed;
			this.changed();
		}
		// Failing to record it only shows the proposal again next time.
		await api
			.POST('/api/letters/{letter_id}/adaptations/settle', {
				params: { path: { letter_id: this.#id } },
				body: { paragraph: paragraph.id, accepted }
			})
			.catch(() => {});
	}

	/** A copy: changing it later leaves the block as it is. */
	add(name: string, text: string): string {
		const id = crypto.randomUUID();
		this.paragraphs.push({ id, name, text });
		this.changed();
		return id;
	}

	move(index: number, delta: number) {
		this.paragraphs.splice(index + delta, 0, ...this.paragraphs.splice(index, 1));
		this.changed();
	}

	remove(index: number) {
		this.paragraphs.splice(index, 1);
		this.changed();
	}

	changed() {
		// The page count was that of another text.
		this.pages = 0;
		clearTimeout(this.#timer);
		this.#timer = setTimeout(() => this.refresh(), SAVE_DELAY_MS);
	}

	togglePreview() {
		this.previewing = !this.previewing;
		if (this.previewing) this.refresh();
		else this.preview = null;
	}

	/** Saves, then shows the letter as text, and as its PDF if the preview is open. One at a time: a change made meanwhile
	 * waits for its turn. */
	refresh(): Promise<void> {
		clearTimeout(this.#timer);
		this.#timer = undefined;
		if (this.#queued) return this.#queued;
		this.busy = true;
		const run = this.#tail.then(async () => {
			this.#queued = undefined;
			let read = false;
			try {
				if (this.#departure) {
					if (!(await this.#departure)) throw new Error('not saved');
					return;
				}
				const storing = this.#store();
				this.#storing = storing.catch(() => {});
				if (await storing) {
					await this.#readText();
					read = true;
					if (this.previewing) this.preview = await this.#render();
				}
			} catch {
				this.failure = 'Le serveur ne répond pas. Votre lettre est intacte ici : réessayez.';
			} finally {
				this.textFailed = !read;
				if (!this.#queued) this.busy = false;
			}
		});
		this.#queued = this.#tail = run;
		return run;
	}

	async #store() {
		const key = this.#key();
		if (key !== this.#savedKey) {
			const { data } = await api.PUT('/api/letters/{letter_id}/content', {
				params: { path: { letter_id: this.#id } },
				body: { paragraphs: $state.snapshot(this.paragraphs), recipient: this.recipient }
			});
			if (!data) {
				this.failure = 'Cette lettre est refusée : un paragraphe est sans doute trop long.';
				return false;
			}
			// Keep what is typed: only the server's checks are taken from the answer.
			this.letter = data;
			this.#savedKey = key;
		}
		this.failure = null;
		return true;
	}

	async #readText() {
		const { data } = await api.GET('/api/letters/{letter_id}/text', {
			params: { path: { letter_id: this.#id } }
		});
		if (!data) throw new Error('no text');
		this.text = data;
	}

	async #render(): Promise<Pdf | null> {
		const { data, error, response } = await api.GET('/api/letters/{letter_id}/pdf', {
			params: { path: { letter_id: this.#id } },
			parseAs: 'blob'
		});
		if (!data) {
			this.failure =
				error && 'message' in error ? error.message : 'Le PDF n’a pas pu être produit.';
			return this.preview;
		}
		this.pages = Number(response.headers.get('X-Page-Count') ?? 0);
		return { url: URL.createObjectURL(data), pages: this.pages, filename: filenameOf(response) };
	}

	/** The PDF of what is on screen, unless it runs over its page: `pages` then says so. */
	async download() {
		this.downloading = true;
		try {
			await this.refresh();
			if (this.failure || !this.letter) return;
			const before = this.preview;
			const pdf = await this.#render();
			if (!pdf || pdf === before || pdf.pages > this.letter.max_pages) return;
			const link = document.createElement('a');
			link.href = pdf.url;
			link.download = pdf.filename;
			link.click();
			setTimeout(() => URL.revokeObjectURL(pdf.url), 10_000);
		} catch {
			this.failure = 'Le serveur ne répond pas. Réessayez.';
		} finally {
			this.downloading = false;
		}
	}

	/** The screen goes, maybe before the last change is stored: it is kept until it is, for
	 * the user to find it again if the save fails. */
	leave() {
		clearTimeout(this.#timer);
		this.#timer = undefined;
		// Before the load ends, the empty letter is not the user's.
		if (this.status !== 'ready' || this.#key() === this.#savedKey) return;
		const left = $state.snapshot({ paragraphs: this.paragraphs, recipient: this.recipient });
		keep(this.#unsavedKey, left);
		// After the save in progress, which must not land last, but not after its PDF.
		const departure = this.#storing
			.then(() => this.#store())
			.catch(() => false)
			.then((stored) => {
				if (stored) drop(this.#unsavedKey);
				if (departures.get(this.#id) === departure) departures.delete(this.#id);
				return stored;
			});
		this.#departure = departure;
		departures.set(this.#id, departure);
	}
}
