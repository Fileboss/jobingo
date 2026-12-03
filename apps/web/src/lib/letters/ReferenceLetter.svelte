<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '#lib/api/client.ts';
	import { formatDateTime } from '#lib/observability/format.ts';
	import BristolCard from '#lib/ui/BristolCard.svelte';
	import Button from '#lib/ui/Button.svelte';
	import RestoredNotice from '#lib/unsaved/RestoredNotice.svelte';
	import { Unsaved } from '#lib/unsaved/unsaved.svelte.ts';

	const MAX_CHARS = 8000;

	let stored = $state('');
	let text = $state('');
	let updatedAt = $state<string | null>(null);
	let phase = $state<'loading' | 'ready' | 'unavailable'>('loading');
	let saving = $state(false);
	let failure = $state<string | null>(null);
	let saved = $state(false);

	let dirty = $derived(text.trim() !== stored);
	const unsaved = new Unsaved({
		key: 'lettre-reference',
		read: () => text,
		write: (kept) => (text = kept)
	});

	async function load() {
		try {
			const { data } = await api.GET('/api/letter-example');
			if (!data) throw new Error('no letter example');
			stored = text = data.text;
			updatedAt = data.updated_at ?? null;
			unsaved.loaded();
			phase = 'ready';
		} catch {
			phase = 'unavailable';
		}
	}

	onMount(load);

	async function save() {
		saving = true;
		failure = null;
		saved = false;
		try {
			const { data, error } = await api.PUT('/api/letter-example', { body: { text } });
			if (!data) {
				failure =
					error && 'message' in error ? String(error.message) : 'L’enregistrement a échoué.';
				return;
			}
			stored = text = data.text;
			updatedAt = data.updated_at ?? null;
			unsaved.saved();
			saved = true;
		} catch {
			failure = 'Le serveur ne répond pas. Votre texte est gardé : réessayez.';
		} finally {
			saving = false;
		}
	}
</script>

<BristolCard title="Lettre de référence" colour="lilac" id="lettre-reference">
	<p class="mb-4 max-w-3xl">
		Collez une lettre de motivation que vous avez écrite. Le modèle s’en inspire pour le ton, le
		registre et la forme de vos nouvelles lettres, sans en reprendre ni les faits, ni les chiffres,
		ni les phrases : le code refuse tout passage qui en serait recopié.
	</p>
	<p class="mb-4 max-w-3xl text-sm text-ink-soft">
		Le modèle lit ce texte. Collez seulement le corps de la lettre, sans en-tête ni signature : un
		texte avec une adresse e-mail, un téléphone ou un lien est refusé, et votre nom est masqué avant
		l’envoi.
	</p>
	{#if phase === 'loading'}
		<p class="text-ink-soft" role="status">Chargement…</p>
	{:else if phase === 'unavailable'}
		<div role="alert">
			<p class="font-extrabold text-ink">La lettre de référence n’a pas pu être chargée.</p>
			<Button variant="quiet" onclick={load}>Réessayer</Button>
		</div>
	{:else}
		{#if unsaved.restored && unsaved.dirty}
			<RestoredNotice class="mb-3" ondiscard={() => unsaved.discard()} />
		{/if}
		<label class="grid gap-1">
			<span class="sr-only">Texte de la lettre de référence</span>
			<textarea
				bind:value={text}
				rows="10"
				maxlength={MAX_CHARS}
				placeholder="Madame, Monsieur, …"
				class="rounded-sm border-ink/40 bg-paper leading-relaxed focus:border-ink focus:ring-ink"
			></textarea>
		</label>
		{#if failure}
			<p role="alert" class="mt-3 bg-alert px-4 py-2 font-bold text-white">{failure}</p>
		{/if}
		<div class="mt-3 flex flex-wrap items-center gap-4">
			<Button disabled={!dirty || saving} onclick={save}>
				{saving
					? 'Enregistrement…'
					: text.trim() || !stored
						? 'Enregistrer la lettre'
						: 'Retirer la lettre'}
			</Button>
			<p role="status" class="text-sm text-ink-soft">
				{#if dirty}
					Modifications non enregistrées
				{:else if saved && !stored}
					Lettre retirée : les lettres suivantes s’écriront sans elle.
				{:else if updatedAt}
					Enregistrée le {formatDateTime(updatedAt)}
				{:else}
					Aucune lettre de référence.
				{/if}
			</p>
			<span class="ml-auto text-sm text-ink-soft tabular-nums">{text.length} / {MAX_CHARS}</span>
		</div>
	{/if}
</BristolCard>
