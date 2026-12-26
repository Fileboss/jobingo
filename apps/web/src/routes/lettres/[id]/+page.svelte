<script lang="ts">
	import { onDestroy, onMount, tick } from 'svelte';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { api } from '#lib/api/client.ts';
	import { LetterEditor, type LetterBlock } from '#lib/letters/letter.svelte.ts';
	import LetterText from '#lib/letters/LetterText.svelte';
	import ParagraphCard from '#lib/letters/ParagraphCard.svelte';
	import { matches } from '#lib/tables/table.ts';
	import OfferLink from '#lib/offers/OfferLink.svelte';
	import PdfSheet from '#lib/preview/PdfSheet.svelte';
	import BristolCard from '#lib/ui/BristolCard.svelte';
	import Button from '#lib/ui/Button.svelte';

	const editor = new LetterEditor(Number(page.params.id));
	editor.load();
	onDestroy(() => editor.leave());

	let letter = $derived(editor.letter);
	let blocks = $state.raw<LetterBlock[] | null>(null);
	let blocksFailed = $state(false);
	let search = $state('');
	let found = $derived((blocks ?? []).filter((b) => matches(search, [b.name, b.text])));
	/** Said to a screen reader: the block lands in another part of the screen. */
	let announced = $state('');

	async function loadBlocks() {
		blocksFailed = false;
		try {
			const { data } = await api.GET('/api/letter-blocks');
			if (!data) throw new Error('no blocks');
			blocks = data;
		} catch {
			blocksFailed = true;
		}
	}
	onMount(loadBlocks);

	let empty = $derived(editor.paragraphs.filter((p) => !p.text.trim()).map((p) => p.name));
	let waiting = $derived(
		editor.paragraphs.filter((p) => editor.proposal(p)?.rejected_reason === '').length
	);
	let written = $derived(editor.paragraphs.some((p) => p.text.trim()));
	let overflow = $derived(letter !== null && editor.pages > letter.max_pages);

	function addBlock(block: LetterBlock) {
		editor.add(block.name, block.text);
		announced = `« ${block.name} » ajouté à la lettre.`;
	}

	let adapted = $state(false);
	async function adaptAll() {
		await editor.adapt();
		adapted = !editor.failure;
	}

	async function addFree() {
		const id = editor.add('Paragraphe libre', '');
		await tick();
		document.querySelector<HTMLTextAreaElement>(`[data-paragraph="${id}"]`)?.focus();
	}
</script>

<svelte:window
	onbeforeunload={(event) => {
		if (editor.dirty) event.preventDefault();
	}}
/>

<svelte:head>
	<title>Atelier de lettre | Jobingo</title>
</svelte:head>

<div class="flex-1 px-3 pt-2 pb-12 sm:px-6">
	{#if editor.status === 'loading'}
		<p class="text-ink-soft" role="status">Chargement…</p>
	{:else if editor.status === 'missing'}
		<p class="text-xl font-extrabold text-ink">Cette lettre n’existe pas.</p>
	{:else if editor.status === 'unavailable'}
		<div role="alert">
			<p class="text-xl font-extrabold text-ink">Le serveur ne répond pas.</p>
			<Button onclick={() => editor.load()}>Réessayer</Button>
		</div>
	{:else if letter}
		<div class="mx-auto max-w-[110rem]">
			<p class="mb-2">
				<a
					href={resolve('/candidatures/[id]', { id: String(letter.application_id) })}
					class="font-bold text-ink">← La candidature</a
				>
			</p>
			<h1 class="text-4xl leading-tight font-extrabold text-ink sm:text-5xl">Atelier de lettre</h1>
			<p class="text-xl font-bold wrap-anywhere text-ink-soft">
				{letter.application_title}{letter.company_name ? ` · ${letter.company_name}` : ''}
				<OfferLink url={letter.offer_url} title={letter.application_title} class="ml-2 text-base" />
			</p>
			{#if letter.offer_description}
				<details class="mt-3 max-w-4xl">
					<summary class="cursor-pointer font-bold text-ink">Lire l’annonce ici</summary>
					<p class="mt-2 max-h-96 overflow-y-auto bg-paper px-4 py-3 whitespace-pre-line">
						{letter.offer_description}
					</p>
				</details>
			{/if}
			{#if letter.llm_call_id}
				<p class="mt-3 max-w-4xl text-ink-soft">
					Le modèle a rédigé trois passages. Un passage refusé par le code reste vide : écrivez-le,
					retirez-le, ou reprenez la proposition en connaissance de cause.
					<a
						href={resolve('/suivi/appels/[id]', { id: String(letter.llm_call_id) })}
						class="font-bold text-ink">Voir l’appel #{letter.llm_call_id}</a
					>
				</p>
			{/if}
			{#if letter.warnings.length}
				<ul class="mt-3 max-w-4xl list-disc bg-postit py-2 pr-4 pl-8">
					{#each letter.warnings as warning (warning)}<li>{warning}</li>{/each}
				</ul>
			{/if}

			<!-- One column after the blocks: the letter, its text, the PDF. On a wide screen, the text
			     or the PDF stands beside the letter. -->
			<div
				class={[
					'mt-6 grid items-start gap-6 lg:grid-cols-[17rem_minmax(0,1fr)] lg:grid-rows-[auto_auto_auto_1fr] xl:grid-rows-[auto_1fr]',
					editor.previewing
						? 'xl:grid-cols-[17rem_minmax(0,1fr)_auto]'
						: 'xl:grid-cols-[17rem_minmax(0,1fr)_minmax(0,26rem)]'
				]}
			>
				<aside aria-label="Mes blocs" class="lg:sticky lg:top-3 lg:row-span-4 xl:row-span-2">
					<BristolCard title="Mes blocs" colour="lilac">
						{#if blocksFailed}
							<p role="alert" class="font-bold text-ink">Vos blocs n’ont pas pu être chargés.</p>
							<Button variant="quiet" class="!px-0" onclick={loadBlocks}>Réessayer</Button>
						{:else if blocks === null}
							<p class="text-ink-soft" role="status">Chargement…</p>
						{:else}
							{#if blocks.length === 0}
								<p class="mb-3 text-sm">
									Pas encore de bloc. Écrivez un paragraphe libre, puis « Garder comme bloc » pour
									le réutiliser dans vos prochaines lettres.
								</p>
							{/if}
							{#if blocks.length > 1}
								<input
									type="search"
									bind:value={search}
									aria-label="Rechercher un bloc"
									placeholder="Rechercher un bloc"
									autocomplete="off"
									class="-mx-2 mb-2 w-[calc(100%+1rem)] rounded-sm border-ink/40 bg-paper px-3 py-1 text-sm focus:border-ink focus:ring-ink sm:-mx-4 sm:w-[calc(100%+2rem)]"
								/>
								<p role="status" class={['text-sm', !found.length && 'mb-3']}>
									{found.length ? '' : 'Aucun bloc ne correspond.'}
								</p>
							{/if}
							<ul class="-mx-2 mb-3 grid max-h-[60dvh] gap-2 overflow-y-auto sm:-mx-4">
								{#each found as block (block.id)}
									<li>
										<button
											type="button"
											onclick={() => addBlock(block)}
											aria-label="Ajouter à la lettre : {block.name}"
											class="grid w-full cursor-pointer grid-cols-[minmax(0,1fr)_auto] gap-x-2 rounded-sm bg-paper px-3 py-2 text-left hover:shadow-[inset_0_0_0_2px_var(--color-ink)] focus-visible:-outline-offset-2"
										>
											<span class="font-extrabold wrap-anywhere text-ink">{block.name}</span>
											<span aria-hidden="true" class="font-extrabold text-ink">+</span>
											<span class="col-span-2 line-clamp-2 text-sm text-ink-soft">{block.text}</span
											>
										</button>
									</li>
								{/each}
							</ul>
							<a href={resolve('/blocs')} class="text-sm font-bold text-ink">Gérer mes blocs</a>
						{/if}
					</BristolCard>
					<p class="sr-only" role="status">{announced}</p>
				</aside>

				<div class="min-w-0">
					<div class="mb-3 flex min-h-10 flex-wrap items-center gap-x-4 gap-y-1">
						<Button disabled={!written || editor.adapting !== null} onclick={adaptAll}>
							{editor.adapting === 'all' ? 'Adaptation…' : 'Adapter à l’offre'}
						</Button>
						<p role="status" class="min-w-0 flex-1 basis-60 text-sm">
							{#if editor.adapting}
								Le modèle lit la lettre et l’annonce, une dizaine de secondes…
							{:else if waiting}
								<span class="font-bold text-ink"
									>{waiting} proposition{waiting > 1 ? 's' : ''} à examiner.</span
								> Rien ne change sans votre accord.
							{:else if adapted}
								Rien d’autre à proposer.
							{:else}
								<span class="text-ink-soft"
									>Facultatif : l’IA propose, paragraphe par paragraphe, et vous choisissez.</span
								>
							{/if}
						</p>
					</div>
					<div class="rounded-sm bg-paper px-5 py-5 sm:px-8 sm:py-7">
						<label class="flex flex-wrap items-baseline gap-x-2 text-sm">
							<span class="font-bold text-ink-soft">Destinataire</span>
							<input
								bind:value={editor.recipient}
								oninput={() => editor.changed()}
								autocomplete="off"
								maxlength="300"
								class="min-w-0 flex-1 basis-56 border-0 border-b border-ink/25 bg-transparent p-0 font-bold text-ink focus:border-ink focus:ring-0"
							/>
						</label>
						<p class="mt-2 mb-5 text-sm text-ink-soft">
							La date, l’objet et « Madame, Monsieur, » sont ajoutés ici par le modèle de lettre.
						</p>
						<div class="grid gap-6">
							{#each editor.paragraphs as paragraph, index (paragraph.id)}
								<ParagraphCard
									{editor}
									{paragraph}
									{index}
									stored={blocks?.some((block) => block.text === paragraph.text.trim()) ?? false}
									onblock={(block) => (blocks = [...(blocks ?? []), block])}
								/>
							{:else}
								<p
									class="border-2 border-dashed border-ink/20 px-4 py-10 text-center text-ink-soft"
								>
									Cliquez sur un bloc, ou ajoutez un paragraphe libre, pour commencer la lettre.
								</p>
							{/each}
						</div>
						<div class="mt-5">
							<Button variant="quiet" class="!px-0" onclick={addFree}
								>+ Ajouter un paragraphe libre</Button
							>
						</div>
						<p class="mt-5 text-sm text-ink-soft">
							La formule de politesse et votre signature ferment la lettre.
						</p>
					</div>
				</div>

				<aside
					aria-label="Texte à copier"
					class={[
						'min-w-0 lg:col-start-2 xl:sticky xl:top-3 xl:col-start-3 xl:row-span-2 xl:row-start-1 xl:max-h-[calc(100dvh-1.5rem)] xl:overflow-y-auto',
						editor.previewing && 'xl:hidden'
					]}
				>
					<LetterText
						text={editor.text}
						waiting={editor.textFailed
							? editor.dirty
								? 'Pas à jour : la lettre n’est pas enregistrée.'
								: 'Pas à jour : le texte n’a pas pu être relu.'
							: editor.dirty || editor.busy
								? 'Mise à jour…'
								: ''}
					/>
				</aside>

				<div class="grid min-w-0 gap-3 lg:col-start-2 xl:row-start-2">
					{#if editor.failure}
						<div
							role="alert"
							class="flex flex-wrap items-center gap-x-3 bg-alert px-4 py-2 text-white"
						>
							<p class="min-w-0 flex-1 basis-48 font-bold">{editor.failure}</p>
							<Button variant="inverse" onclick={() => editor.refresh()}>Réessayer</Button>
						</div>
					{/if}
					{#if overflow}
						<p role="alert" class="bg-postit px-4 py-2 font-bold">
							La lettre fait {editor.pages} pages : raccourcissez-la pour la télécharger.
						</p>
					{/if}
					{#if empty.length}
						<p class="bg-postit px-4 py-2">
							<span class="font-bold">À remplir ou à retirer avant de télécharger :</span>
							{empty.join(', ')}.
						</p>
					{/if}
					<div class="flex flex-wrap items-center gap-x-5 gap-y-2">
						<Button
							disabled={!editor.paragraphs.length || empty.length > 0 || editor.downloading}
							onclick={() => editor.download()}
						>
							{editor.downloading ? 'Production du PDF…' : 'Télécharger le PDF'}
						</Button>
						<Button
							variant="quiet"
							aria-expanded={editor.previewing}
							onclick={() => editor.togglePreview()}
						>
							{editor.previewing ? 'Fermer l’aperçu' : 'Aperçu du PDF'}
						</Button>
						<p role="status" class="ml-auto text-sm text-ink-soft">
							{#if editor.busy}Enregistrement…{:else if !editor.failure}Enregistrée{/if}
						</p>
					</div>
				</div>

				{#if editor.previewing}
					<aside
						aria-label="Aperçu du PDF"
						class="lg:col-start-2 xl:sticky xl:top-3 xl:col-start-3 xl:row-span-2 xl:row-start-1 xl:w-[calc((100dvh-5rem)*210/297*0.8)]"
					>
						<PdfSheet
							url={editor.preview?.url ?? null}
							placeholder={editor.busy ? 'Production du PDF…' : 'Pas encore d’aperçu.'}
						/>
					</aside>
				{/if}
			</div>
		</div>
	{/if}
</div>
