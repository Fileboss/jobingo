<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '#lib/api/client.ts';
	import type { components } from '#lib/api/schema.d.ts';
	import { statusLabels } from '#lib/applications/format.ts';
	import Button from '#lib/ui/Button.svelte';

	type Follower = components['schemas']['OfferFollower'];
	type Props = {
		offer: { id: number; title: string; company_name: string };
		ondeleted: () => void;
		onclose: () => void;
	};
	let { offer, ondeleted, onclose }: Props = $props();

	let dialog = $state<HTMLDialogElement>();
	let followers = $state.raw<Follower[] | null>(null);
	let deleting = $state(false);
	let failure = $state<string | null>(null);

	let many = $derived((followers?.length ?? 0) > 1);
	const count = (n: number, one: string, several: string) =>
		n ? [`${n} ${n > 1 ? several : one}`] : [];
	const contents = (f: Follower) =>
		[
			...count(f.adapted_cvs, 'CV adapté', 'CV adaptés'),
			...count(f.letters, 'lettre', 'lettres'),
			...count(f.waiting_sends, 'envoi en attente, annulé', 'envois en attente, annulés')
		].join(', ');

	async function load() {
		failure = null;
		try {
			const { data, response } = await api.GET('/api/offers/{offer_id}/applications', {
				params: { path: { offer_id: offer.id } }
			});
			if (response.status === 404) return ondeleted();
			if (!data) throw new Error('no applications');
			followers = data;
		} catch {
			failure = 'Les candidatures liées n’ont pas pu être lues : rien n’est supprimé.';
		}
	}

	onMount(() => {
		dialog?.showModal();
		load();
	});

	async function remove() {
		if (!followers) return;
		deleting = true;
		failure = null;
		try {
			const { error, response } = await api.DELETE('/api/offers/{offer_id}', {
				params: {
					path: { offer_id: offer.id },
					// The ones on screen: the server refuses if another one follows the offer.
					query: { applications: followers.map((f) => f.id) }
				}
			});
			if (response.ok || response.status === 404) return ondeleted();
			failure = error && 'message' in error ? String(error.message) : 'La suppression a échoué.';
		} catch {
			failure = 'Le serveur ne répond pas. Réessayez.';
		} finally {
			deleting = false;
		}
	}
</script>

<dialog
	bind:this={dialog}
	{onclose}
	aria-labelledby="supprimer-offre-titre"
	class="m-auto w-[min(36rem,calc(100vw-2rem))] rounded-sm bg-paper p-6 text-ink-deep shadow-xl backdrop:bg-ink-deep/50"
>
	<h2 id="supprimer-offre-titre" class="text-2xl leading-tight font-extrabold text-ink">
		Supprimer l’offre{followers?.length
			? ` et ${many ? 'ses candidatures' : 'sa candidature'}`
			: ''} ?
	</h2>
	<p class="mt-1 font-bold wrap-anywhere text-ink-soft">
		{offer.title}{offer.company_name ? ` · ${offer.company_name}` : ''}
	</p>

	{#if followers?.length}
		<p class="mt-4">
			{many ? 'Ces candidatures suivent' : 'Cette candidature suit'} l’offre et
			{many ? 'seront supprimées' : 'sera supprimée'} avec elle :
		</p>
		<ul class="mt-2 grid gap-2">
			{#each followers as follower (follower.id)}
				<li class="border-l-4 border-alert bg-bristol-salmon/40 px-3 py-2">
					<span class="font-extrabold wrap-anywhere text-ink">{follower.title}</span>
					<span class="block text-sm">
						{follower.company_name || 'Entreprise non nommée'} · {statusLabels[follower.status]}
					</span>
					{#if contents(follower)}<span class="block text-sm">Avec {contents(follower)}</span>{/if}
				</li>
			{/each}
		</ul>
		<p class="mt-3 text-sm">
			C’est définitif : vous ne pourrez pas les retrouver dans Jobingo. Les messages déjà envoyés
			restent archivés.
		</p>
	{:else if followers}
		<p class="mt-4">L’offre et ses notes seront supprimées. C’est définitif.</p>
	{:else if !failure}
		<p class="mt-4 text-ink-soft" role="status">Recherche des candidatures liées…</p>
	{/if}
	{#if failure}
		<p role="alert" class="mt-4 bg-alert px-3 py-2 font-bold text-white">{failure}</p>
	{/if}

	<div class="mt-5 flex flex-wrap items-center justify-end gap-3">
		<!-- A destructive dialog opens on its safe way out. -->
		<Button variant="quiet" autofocus onclick={() => dialog?.close()}>Annuler</Button>
		{#if followers}
			<Button class="!bg-alert" disabled={deleting} onclick={remove}>
				{deleting
					? 'Suppression…'
					: followers.length
						? `Supprimer l’offre et ${many ? 'ses candidatures' : 'sa candidature'}`
						: 'Supprimer l’offre'}
			</Button>
		{:else if failure}
			<Button onclick={load}>Réessayer</Button>
		{/if}
	</div>
</dialog>
