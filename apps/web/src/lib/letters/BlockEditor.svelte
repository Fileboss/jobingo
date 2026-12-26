<script lang="ts">
	import { untrack } from 'svelte';
	import { api } from '#lib/api/client.ts';
	import type { components } from '#lib/api/schema.d.ts';
	import Button from '#lib/ui/Button.svelte';
	import RestoredNotice from '#lib/unsaved/RestoredNotice.svelte';
	import { Unsaved } from '#lib/unsaved/unsaved.svelte.ts';

	type Block = components['schemas']['LetterBlock'];
	type Props = {
		/** None: a block being written, not stored yet. */
		block: Block | null;
		first?: boolean;
		last?: boolean;
		onsaved: (block: Block) => void;
		onmove?: (delta: number) => void;
		/** Deleted, or given up when it was never stored. */
		onremoved: () => void;
	};
	let { block, first = true, last = true, onsaved, onmove, onremoved }: Props = $props();

	const initial = untrack(() => block);
	let name = $state(initial?.name ?? '');
	let text = $state(initial?.text ?? '');
	let saving = $state(false);
	let failure = $state<string | null>(null);
	let confirming = $state(false);
	let nameField = $state<HTMLInputElement>();
	let title = $derived(name.trim() || 'nouveau bloc');

	const unsaved = new Unsaved({
		key: initial ? `bloc:${initial.id}` : 'bloc:nouveau',
		read: () => ({ name, text }),
		write: (kept) => ({ name, text } = kept)
	});
	unsaved.loaded();

	$effect(() => {
		if (!initial) nameField?.focus();
	});

	async function save(event: SubmitEvent) {
		event.preventDefault();
		if (!name.trim() || !text.trim()) {
			failure = name.trim() ? 'Le bloc est vide.' : 'Donnez un nom à ce bloc.';
			if (!name.trim()) nameField?.focus();
			return;
		}
		saving = true;
		failure = null;
		const sent = unsaved.snapshot();
		try {
			const { data, error } = initial
				? await api.PUT('/api/letter-blocks/{block_id}', {
						params: { path: { block_id: initial.id } },
						body: sent
					})
				: await api.POST('/api/letter-blocks', { body: sent });
			if (!data) {
				failure =
					error && 'message' in error ? String(error.message) : 'L’enregistrement a échoué.';
				return;
			}
			unsaved.saved(sent);
			onsaved(data);
		} catch {
			failure = 'Le serveur ne répond pas. Votre texte est gardé : réessayez.';
		} finally {
			saving = false;
		}
	}

	async function remove() {
		if (initial) {
			try {
				const { response } = await api.DELETE('/api/letter-blocks/{block_id}', {
					params: { path: { block_id: initial.id } }
				});
				if (!response.ok && response.status !== 404) throw new Error('not deleted');
			} catch {
				failure = 'La suppression a échoué. Réessayez.';
				return;
			}
		}
		unsaved.abandon();
		onremoved();
	}
</script>

<form class="grid gap-2 rounded-sm bg-paper px-4 py-3" aria-label="Bloc : {title}" onsubmit={save}>
	{#if unsaved.restored && unsaved.dirty}
		<RestoredNotice blank={!initial} ondiscard={() => unsaved.discard()} />
	{/if}
	<input
		bind:this={nameField}
		bind:value={name}
		aria-label="Nom du bloc"
		placeholder="Nom du bloc : accroche, budget, conclusion…"
		autocomplete="off"
		maxlength="80"
		class="w-full min-w-0 border-0 border-b border-ink/25 bg-transparent p-0 pb-1 text-lg font-extrabold text-ink placeholder:font-medium placeholder:text-ink-soft focus:border-ink focus:ring-0"
	/>
	<textarea
		bind:value={text}
		aria-label="Texte du bloc"
		placeholder="Le paragraphe, tel que vous l’écririez dans une lettre."
		rows="3"
		maxlength="8000"
		class="field-sizing-content min-h-12 w-full min-w-0 resize-none border-0 bg-transparent p-0 leading-relaxed wrap-anywhere focus:ring-0"
	></textarea>
	{#if failure}
		<p role="alert" class="bg-alert px-3 py-2 font-bold text-white">{failure}</p>
	{/if}
	<div class="flex min-h-9 flex-wrap items-center gap-x-4 gap-y-1 text-sm">
		{#if !initial || unsaved.dirty}
			<Button type="submit" disabled={saving}>{saving ? 'Enregistrement…' : 'Enregistrer'}</Button>
		{/if}
		{#if initial && unsaved.dirty}
			<span role="status" class="text-ink-soft">Modifications non enregistrées</span>
		{/if}
		<span class="ml-auto flex flex-wrap gap-x-4">
			{#if !first}
				<Button
					variant="quiet"
					class="!px-0"
					aria-label="Monter : {title}"
					onclick={() => onmove?.(-1)}>Monter</Button
				>
			{/if}
			{#if !last}
				<Button
					variant="quiet"
					class="!px-0"
					aria-label="Descendre : {title}"
					onclick={() => onmove?.(1)}>Descendre</Button
				>
			{/if}
			{#if !initial}
				<Button variant="quiet" class="!px-0" onclick={remove}>Annuler</Button>
			{:else if confirming}
				<span class="font-bold text-ink">Supprimer ce bloc ?</span>
				<Button variant="quiet" class="!px-0" onclick={remove}>Oui</Button>
				<Button variant="quiet" class="!px-0" onclick={() => (confirming = false)}>Non</Button>
			{:else}
				<Button
					variant="quiet"
					class="!px-0"
					aria-label="Supprimer : {title}"
					onclick={() => (confirming = true)}>Supprimer</Button
				>
			{/if}
		</span>
	</div>
</form>
