<script lang="ts">
	import { onMount, tick } from 'svelte';
	import { page } from '$app/state';
	import { api } from '#lib/api/client.ts';
	import type { components } from '#lib/api/schema.d.ts';
	import BristolCard from '#lib/ui/BristolCard.svelte';
	import Button from '#lib/ui/Button.svelte';
	import { has } from '#lib/unsaved/unsaved.svelte.ts';
	import BlockEditor from './BlockEditor.svelte';

	type Block = components['schemas']['LetterBlock'];

	let blocks = $state.raw<Block[]>([]);
	let phase = $state<'loading' | 'ready' | 'unavailable'>('loading');
	// A new block left unsaved reopens, as the user left it.
	let adding = $state(has('bloc:nouveau'));
	let failure = $state<string | null>(null);

	async function load() {
		try {
			const { data } = await api.GET('/api/letter-blocks');
			if (!data) throw new Error('no blocks');
			blocks = data;
			phase = 'ready';
			// The card comes after the CV: the browser had nothing to scroll to yet.
			if (page.url.hash === '#blocs-lettre') {
				await tick();
				document.getElementById('blocs-lettre')?.scrollIntoView();
			}
		} catch {
			phase = 'unavailable';
		}
	}

	onMount(load);

	async function move(index: number, delta: number) {
		const before = blocks;
		const next = [...blocks];
		next.splice(index + delta, 0, ...next.splice(index, 1));
		blocks = next;
		failure = null;
		try {
			const { data } = await api.PUT('/api/letter-blocks/order', {
				body: { ids: next.map((block) => block.id) }
			});
			if (!data) throw new Error('not ordered');
		} catch {
			blocks = before;
			failure = 'Le nouvel ordre n’a pas pu être enregistré. Réessayez.';
		}
	}
</script>

<BristolCard
	title="Blocs de lettre"
	colour="lilac"
	id="blocs-lettre"
	note={blocks.length ? String(blocks.length) : undefined}
>
	<p class="mb-4 max-w-3xl">
		Gardez ici les paragraphes que vous réutilisez, chacun avec son nom. Dans l’atelier de lettre,
		vous les assemblez, puis vous les retouchez : le bloc d’origine ne change pas.
	</p>
	<p class="mb-4 max-w-3xl text-sm text-ink-soft">
		Le modèle peut lire ces textes, pour en prendre le ton. N’y mettez ni adresse e-mail, ni
		téléphone, ni lien : votre signature est ajoutée par le code.
	</p>
	{#if phase === 'loading'}
		<p class="text-ink-soft" role="status">Chargement…</p>
	{:else if phase === 'unavailable'}
		<div role="alert">
			<p class="font-extrabold text-ink">Vos blocs n’ont pas pu être chargés.</p>
			<Button variant="quiet" onclick={load}>Réessayer</Button>
		</div>
	{:else}
		{#if failure}
			<p role="alert" class="mb-3 bg-alert px-4 py-2 font-bold text-white">{failure}</p>
		{/if}
		<div class="grid gap-3">
			{#each blocks as block, index (block.id)}
				<BlockEditor
					{block}
					first={index === 0}
					last={index === blocks.length - 1}
					onmove={(delta) => move(index, delta)}
					onsaved={(saved) => (blocks = blocks.map((b) => (b.id === saved.id ? saved : b)))}
					onremoved={() => (blocks = blocks.filter((b) => b.id !== block.id))}
				/>
			{/each}
			{#if adding}
				<BlockEditor
					block={null}
					onsaved={(saved) => {
						blocks = [...blocks, saved];
						adding = false;
					}}
					onremoved={() => (adding = false)}
				/>
			{:else}
				<div>
					<Button onclick={() => (adding = true)}>Ajouter un bloc</Button>
				</div>
			{/if}
		</div>
	{/if}
</BristolCard>
