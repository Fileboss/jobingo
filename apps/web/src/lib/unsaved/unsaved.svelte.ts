import { onDestroy } from 'svelte';
import { account } from '#lib/account/account.svelte.ts';

/**
 * What the user typed and did not save, kept when they leave a screen and put back when
 * they return to it. In memory only: it lasts as long as the browser tab, never reaches
 * the server or the browser's storage, and is forgotten on logout or when another
 * account logs in.
 */
// Read once when a screen opens, never rendered: it need not be reactive.
// eslint-disable-next-line svelte/prefer-svelte-reactivity
const kept = new Map<string, unknown>();
let owner: string | null = null;

export function keep(key: string, value: unknown) {
	owner = account.username ?? owner;
	kept.set(key, structuredClone(value));
}

export function take<T>(key: string): T | undefined {
	const value = kept.get(key) as T | undefined;
	kept.delete(key);
	return value;
}

/** Whether a screen left input under `key`, to reopen the form that holds it. */
export function has(key: string): boolean {
	return kept.has(key);
}

export function drop(key: string) {
	kept.delete(key);
}

/** Logout: nothing typed under this account stays in the tab. */
export function forgetAll() {
	kept.clear();
	owner = null;
}

/** A login, possibly after an expired session: another account finds nothing. */
export function loggedInAs(username: string) {
	if (owner !== null && owner !== username) kept.clear();
	owner = username;
}

/** The correction of an offer, which its page reopens when the user comes back. */
export const correctionKey = (offerId: number) => `offre:${offerId}:correction`;

/** A message being written: a reply to a received message, or one to an application's contact. */
export const composerKey = (applicationId: number | null, messageId: number | null) =>
	messageId !== null ? `message:reponse:${messageId}` : `message:candidature:${applicationId}`;

type Options<T> = {
	/** One per screen and per item it edits, such as `candidature:12`. */
	key: string;
	read: () => T;
	write: (value: T) => void;
};

/**
 * A form's unsaved input, for a component. Create it during the component's setup: it is
 * kept when the component goes, and the browser asks before a reload or a close loses it.
 * Call `loaded()` once the stored values are in the form, and `saved()` after a save.
 */
export class Unsaved<T> {
	/** The form shows input kept from an earlier visit, still unsaved. */
	restored = $state(false);
	#baseline = $state<string | null>(null);
	// The same, for the component's end: there, a `$state` changed in the same update still
	// reads as it was before, so a form closed by its own save would look unsaved.
	#stored: string | null = null;
	#read: () => T;
	#write: (value: T) => void;
	#key: string;
	#abandoned = false;

	dirty = $derived(this.#baseline !== null && this.#current() !== this.#baseline);

	constructor({ key, read, write }: Options<T>) {
		this.#key = key;
		this.#read = read;
		this.#write = write;
		onDestroy(() => {
			// Compared here, not read from `dirty`: while a component goes, a derived nothing
			// read since its last change can still hold its old value.
			const value = this.#snapshot();
			if (!this.#abandoned && this.#stored !== null && JSON.stringify(value) !== this.#stored)
				keep(this.#key, value);
			else drop(this.#key);
		});
		$effect(() => {
			const warn = (event: BeforeUnloadEvent) => {
				if (this.dirty) event.preventDefault();
			};
			window.addEventListener('beforeunload', warn);
			return () => window.removeEventListener('beforeunload', warn);
		});
	}

	#snapshot(): T {
		return $state.snapshot(this.#read()) as T;
	}

	#current() {
		return JSON.stringify(this.#snapshot());
	}

	#refer(stored: string) {
		this.#baseline = stored;
		this.#stored = stored;
	}

	/** The form holds what is stored: it becomes the reference, then any kept input returns. */
	loaded() {
		this.#refer(this.#current());
		const before = take<T>(this.#key);
		if (before !== undefined && JSON.stringify(before) !== this.#baseline) {
			this.#write(before);
			this.restored = true;
		} else {
			this.restored = false;
		}
	}

	/** After a save: `sent` is what went to the server, so input typed meanwhile stays unsaved. */
	saved(sent: T = this.#snapshot()) {
		this.#refer(JSON.stringify(sent));
		this.restored = false;
		drop(this.#key);
	}

	/** What a later `saved(sent)` needs: the form's values now. */
	snapshot(): T {
		return this.#snapshot();
	}

	/** The user closes the form without saving: nothing is kept when it goes. Writing the
	 * stored values back is not enough, since a bound field can hand its text back on the
	 * way out. */
	abandon() {
		this.#abandoned = true;
		this.restored = false;
		drop(this.#key);
	}

	/** Back to what is stored, with the form still open. */
	discard() {
		if (this.#baseline !== null) this.#write(JSON.parse(this.#baseline) as T);
		this.restored = false;
		drop(this.#key);
	}
}
