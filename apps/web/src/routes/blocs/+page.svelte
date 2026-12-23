<script lang="ts">
	import { onMount } from 'svelte';
	import { resolve } from '$app/paths';
	import { api } from '#lib/api/client.ts';
	import type { components } from '#lib/api/schema.d.ts';
	import BristolCard from '#lib/ui/BristolCard.svelte';
	import Button from '#lib/ui/Button.svelte';
	import { has } from '#lib/unsaved/unsaved.svelte.ts';
	import BlockEditor from '#lib/letters/BlockEditor.svelte';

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

<svelte:head>
	<title>Blocs de lettre | Jobingo</title>
</svelte:head>

<div class="flex-1 px-3 pt-2 pb-12 sm:px-6">
	<div class="mx-auto max-w-232">
		<h1 class="text-5xl leading-tight font-extrabold text-ink">Blocs de lettre</h1>
		<p class="mt-1 mb-6 max-w-3xl">
			Gardez ici les paragraphes que vous réutilisez, chacun avec son nom. Pour en faire une lettre,
			ouvrez
			<a href={resolve('/offres')} class="font-bold text-ink">une offre</a> ou
			<a href={resolve('/candidatures')} class="font-bold text-ink">une candidature</a>, puis «
			Composer une lettre » : vous y assemblez vos blocs et les retouchez, sans changer ceux d’ici.
		</p>
		<BristolCard
			title="Mes blocs"
			colour="lilac"
			note={blocks.length ? String(blocks.length) : undefined}
		>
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
	</div>
</div>
