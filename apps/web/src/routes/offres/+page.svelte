<script lang="ts">
	import { onMount } from 'svelte';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { api } from '#lib/api/client.ts';
	import { formatDateTime } from '#lib/observability/format.ts';
	import {
		remoteLabels,
		salaryLabel,
		salarySortValue,
		standing,
		type ScoredOffer
	} from '#lib/offers/format.ts';
	import DeleteOfferDialog from '#lib/offers/DeleteOfferDialog.svelte';
	import OfferLink from '#lib/offers/OfferLink.svelte';
	import ScoreBadge from '#lib/offers/ScoreBadge.svelte';
	import SortHeader from '#lib/tables/SortHeader.svelte';
	import TableControls from '#lib/tables/TableControls.svelte';
	import { changeParams } from '#lib/tables/navigate.ts';
	import {
		matches,
		nextSort,
		orderRows,
		readFilters,
		readSort,
		sortParams,
		type Filter,
		type Level
	} from '#lib/tables/table.ts';
	import BristolCard from '#lib/ui/BristolCard.svelte';
	import Button from '#lib/ui/Button.svelte';
	import TrashIcon from '#lib/ui/TrashIcon.svelte';
	import RestoredNotice from '#lib/unsaved/RestoredNotice.svelte';
	import { OFFER_FILE_TYPES, readOfferFile } from '#lib/offers/files.ts';
	import { Unsaved } from '#lib/unsaved/unsaved.svelte.ts';

	type Standing = ReturnType<typeof standing>;
	const STATUS: Record<Standing, { label: string; colour: string }> = {
		applied: { label: 'Candidature', colour: 'bg-bristol-blue' },
		open: { label: 'À examiner', colour: 'bg-postit' },
		shortlisted: { label: 'Retenue', colour: 'bg-bristol-green' },
		dismissed: { label: 'Écartée', colour: 'bg-bristol-grey' },
		filtered: { label: 'Filtrée', colour: 'bg-bristol-salmon' }
	};

	let offers = $state.raw<ScoredOffer[] | null>(null);
	let stale = $state(0);
	let rescoring = $state(false);
	let unavailable = $state(false);
	let text = $state('');
	let link = $state('');
	let sending = $state(false);
	let failure = $state<string | null>(null);
	let notice = $state<string | null>(null);
	let fresh = $state<Set<number>>(new Set());
	const unsaved = new Unsaved({
		key: 'offres:coller',
		read: () => ({ text, link }),
		write: (kept) => ({ text, link } = kept)
	});
	unsaved.loaded();

	const MAX_CHARS = 50_000;
	let dragging = $state(false);
	let reading = $state<string | null>(null);
	let fileProblems = $state<string[]>([]);
	let picker = $state<HTMLInputElement>();

	/** Each file's text goes into the field, after what is there, for the user to read
	 * before extracting: nothing is sent to the model from here. */
	async function readFiles(files: FileList | File[] | null | undefined) {
		const list = [...(files ?? [])];
		if (!list.length || reading) return;
		fileProblems = [];
		notice = null;
		for (const file of list) {
			reading = file.name;
			const read = await readOfferFile(file);
			if ('problem' in read) {
				fileProblems = [...fileProblems, `${file.name} : ${read.problem}`];
				continue;
			}
			const joined = text.trim() ? `${text.trimEnd()}\n\n---\n\n${read.text}` : read.text;
			if (joined.length > MAX_CHARS) {
				fileProblems = [
					...fileProblems,
					`${file.name} : le texte dépasserait 50 000 caractères. Extrayez d’abord ce qui est là.`
				];
				continue;
			}
			text = joined;
		}
		reading = null;
	}

	function ondrop(event: DragEvent) {
		event.preventDefault();
		dragging = false;
		readFiles(event.dataTransfer?.files);
	}

	function ondragover(event: DragEvent) {
		// Only files: a dragged piece of text is the textarea's own business.
		if (!event.dataTransfer?.types.includes('Files')) return;
		event.preventDefault();
		dragging = true;
	}

	function ondragleave(event: DragEvent) {
		// Leaving the window, not moving between elements of the page.
		if (event.relatedTarget === null) dragging = false;
	}

	async function load() {
		try {
			const [{ data }, { data: count }] = await Promise.all([
				api.GET('/api/offers'),
				api.GET('/api/offers/stale')
			]);
			if (!data) throw new Error('no offers');
			offers = data;
			stale = count?.count ?? 0;
			unavailable = false;
		} catch {
			unavailable = true;
		}
	}

	async function rescore() {
		rescoring = true;
		failure = null;
		try {
			const { data, error } = await api.POST('/api/offers/rescore');
			if (!data) {
				failure = error && 'message' in error ? error.message : 'La notation a échoué.';
				return;
			}
			if (data.error) failure = `Notation interrompue : ${data.error}.`;
			await load();
		} catch {
			failure = 'Le serveur ne répond pas. Réessayez.';
		} finally {
			rescoring = false;
		}
	}

	// What asks for a look first: to examine, kept, applied, then set aside.
	const STANDING_ORDER: Record<Standing, number> = {
		open: 1,
		shortlisted: 2,
		applied: 3,
		dismissed: 4,
		filtered: 5
	};
	const COLUMNS = {
		fit: (o: ScoredOffer) => o.current_score?.fit_score,
		statut: (o: ScoredOffer) => STANDING_ORDER[standing(o)],
		poste: (o: ScoredOffer) => o.title,
		entreprise: (o: ScoredOffer) => o.company_name,
		lieu: (o: ScoredOffer) => o.locations.join(', '),
		contrat: (o: ScoredOffer) => o.contract,
		teletravail: (o: ScoredOffer) => (remoteLabels[o.remote] === '—' ? '' : remoteLabels[o.remote]),
		salaire: (o: ScoredOffer) => salarySortValue(o),
		recue: (o: ScoredOffer) => o.created_at
	};
	/** Fit, then salary, then company and title: the POC's default order, without stars. */
	const DEFAULT_ORDER: Level<ScoredOffer>[] = [
		{ value: (o) => o.current_score?.fit_score, descending: true },
		{ value: (o) => o.current_score?.salary_score, descending: true },
		{ value: (o) => o.company_name },
		{ value: (o) => o.title }
	];
	const CONTRACTS = ['CDI', 'CDD', 'freelance', 'stage', 'alternance', 'interim'];
	const FILTERS: Filter[] = [
		{
			name: 'statut',
			label: 'Statut',
			choices: Object.fromEntries(Object.entries(STATUS).map(([key, { label }]) => [key, label]))
		},
		{
			name: 'contrat',
			label: 'Contrat',
			choices: Object.fromEntries(CONTRACTS.map((contract) => [contract, contract]))
		},
		{
			name: 'teletravail',
			label: 'Télétravail',
			choices: Object.fromEntries(Object.entries(remoteLabels).filter(([key]) => key))
		}
	];

	let params = $derived(page.url.searchParams);
	let sort = $derived(readSort(params, COLUMNS));
	let query = $derived(params.get('q') ?? '');
	let active = $derived(readFilters(params, FILTERS));
	let shown = $derived(
		orderRows(
			(offers ?? []).filter(
				(o) =>
					(!active.statut || standing(o) === active.statut) &&
					(!active.contrat || o.contract === active.contrat) &&
					(!active.teletravail || o.remote === active.teletravail) &&
					matches(query, [o.title, o.company_name, ...o.locations, o.contract])
			),
			DEFAULT_ORDER,
			COLUMNS,
			sort
		)
	);

	function navigate(changes: Record<string, string | null>, replace = false) {
		changeParams(resolve('/offres'), changes, replace);
	}
	const onsort = (column: string) => navigate(sortParams(nextSort(sort, column)));
	const reset = () =>
		navigate({ q: null, ...Object.fromEntries(FILTERS.map((filter) => [filter.name, null])) });

	onMount(load);

	/** The offer waiting for a second click. */
	let doomed = $state<number | null>(null);
	/** One an application follows: the dialog says what goes with it. */
	let followed = $state.raw<ScoredOffer | null>(null);

	async function forget(offerId: number) {
		offers = (offers ?? []).filter((offer) => offer.id !== offerId);
		doomed = null;
		followed = null;
		const { data: count } = await api.GET('/api/offers/stale');
		stale = count?.count ?? stale;
	}

	async function remove(offerId: number) {
		failure = null;
		try {
			const { error, response } = await api.DELETE('/api/offers/{offer_id}', {
				params: { path: { offer_id: offerId } }
			});
			if (!response.ok && response.status !== 404) {
				failure = error && 'message' in error ? String(error.message) : 'La suppression a échoué.';
				return;
			}
			await forget(offerId);
		} catch {
			failure = 'Le serveur ne répond pas. Réessayez.';
		}
	}

	let linkField = $state<HTMLInputElement>();
	let linkProblem = $derived(
		link.trim() && !/^https?:\/\/\S+$/i.test(link.trim())
			? 'Le lien doit commencer par http:// ou https://.'
			: null
	);

	async function intake(event: SubmitEvent) {
		event.preventDefault();
		if (linkProblem) {
			linkField?.focus();
			return;
		}
		sending = true;
		failure = null;
		notice = null;
		try {
			const { data, error } = await api.POST('/api/offers/intake', {
				body: { text: text.trim(), url: link.trim() || null }
			});
			if (!data) {
				failure = error && 'message' in error ? error.message : 'L’extraction a échoué.';
				return;
			}
			const created = data.offers.length - data.merged_ids.length;
			const parts = [
				created ? `${created} offre${created > 1 ? 's' : ''} ajoutée${created > 1 ? 's' : ''}` : '',
				data.merged_ids.length
					? `${data.merged_ids.length} déjà connue${data.merged_ids.length > 1 ? 's' : ''}, complétée${data.merged_ids.length > 1 ? 's' : ''}`
					: ''
			].filter(Boolean);
			notice = parts.join(', ');
			if (data.url_ignored)
				notice += '. Le texte contient plusieurs offres : le lien n’a été attaché à aucune';
			if (data.scoring_error)
				failure = `Offres gardées, mais ${data.unscored_ids.length} non notée${data.unscored_ids.length > 1 ? 's' : ''} : ${data.scoring_error}. Réessayez depuis la liste.`;
			fresh = new Set(data.offers.map((offer) => offer.id));
			text = '';
			link = '';
			unsaved.saved();
			await load();
		} catch {
			failure = 'Le serveur ne répond pas. Le texte est gardé : réessayez.';
		} finally {
			sending = false;
		}
	}
</script>

<svelte:window {ondrop} {ondragover} {ondragleave} />

<svelte:head>
	<title>Offres | Jobingo</title>
</svelte:head>

<div class="mx-auto w-full max-w-[96rem] flex-1 px-3 pt-2 pb-12 sm:px-6">
	<h1 class="text-5xl leading-tight font-extrabold text-ink">Offres</h1>
	<p class="mt-1 mb-6 max-w-3xl text-lg text-ink-soft">
		Collez une offre, une alerte ou un récapitulatif : le modèle en tire chaque poste, et le code
		range. Une offre déjà connue est complétée, jamais dupliquée.
	</p>

	<BristolCard title="Coller des offres" colour="green">
		<form
			class={['grid gap-3 outline-offset-8', dragging && 'outline-3 outline-ink outline-dashed']}
			onsubmit={intake}
		>
			{#if unsaved.restored && unsaved.dirty}
				<RestoredNotice blank ondiscard={() => unsaved.discard()} />
			{/if}
			<label class="grid gap-1">
				<span class="sr-only">Texte des offres</span>
				<textarea
					bind:value={text}
					rows="6"
					maxlength="50000"
					placeholder="Le texte de l’annonce, d’une alerte ou d’un e-mail, tel quel."
					class="rounded-sm border-ink/40 bg-paper focus:border-ink focus:ring-ink"></textarea>
			</label>
			<p class="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-sm">
				<span>
					{dragging
						? 'Déposez le fichier : son texte s’affichera ici.'
						: 'Ou déposez un fichier sur la page'}
					(.txt, .md, .docx, .odt, .pdf, et .doc
					<span class="bg-postit px-1 font-bold">expérimental</span>) : son texte s’ajoute
					ci-dessus, à relire avant d’extraire.
				</span>
				<button
					type="button"
					onclick={() => picker?.click()}
					disabled={reading !== null}
					class="cursor-pointer font-bold text-ink underline underline-offset-4 disabled:opacity-60"
				>
					Choisir un fichier
				</button>
				<input
					bind:this={picker}
					type="file"
					multiple
					accept={OFFER_FILE_TYPES}
					aria-label="Choisir un fichier d’annonce"
					class="sr-only"
					tabindex="-1"
					onchange={async (event) => {
						const input = event.currentTarget;
						await readFiles(input.files);
						// The same file can then be chosen again.
						input.value = '';
					}}
				/>
			</p>
			<div class="grid max-w-3xl gap-1">
				<label class="grid gap-1">
					<span class="font-bold"
						>Lien de l’annonce <span class="font-medium">(facultatif)</span></span
					>
					<input
						bind:this={linkField}
						bind:value={link}
						name="offer-url"
						inputmode="url"
						autocomplete="off"
						spellcheck="false"
						maxlength="2000"
						placeholder="https://…"
						aria-invalid={linkProblem ? true : undefined}
						aria-describedby={linkProblem ? 'offres-lien-erreur' : undefined}
						class="w-full min-w-0 rounded-sm border-ink/40 bg-paper focus:border-ink focus:ring-ink"
					/>
				</label>
				{#if linkProblem}
					<span id="offres-lien-erreur" role="alert" class="text-sm font-bold text-alert"
						>{linkProblem}</span
					>
				{/if}
			</div>
			{#if reading}
				<p role="status" class="text-ink-soft">Lecture de {reading}…</p>
			{/if}
			{#if fileProblems.length}
				<div role="alert" class="bg-alert px-4 py-2 font-bold text-white">
					{#each fileProblems as problem, index (index)}<p>{problem}</p>{/each}
				</div>
			{/if}
			{#if failure}
				<p role="alert" class="bg-alert px-4 py-2 font-bold text-white">{failure}</p>
			{/if}
			<div class="flex flex-wrap items-center gap-4">
				<Button type="submit" disabled={!text.trim() || sending}>Extraire les offres</Button>
				{#if sending}
					<p role="status" class="text-ink-soft">
						Lecture du texte, puis notation de chaque offre, quelques secondes…
					</p>
				{:else if notice}
					<p role="status" class="font-bold text-ink">{notice}.</p>
				{/if}
			</div>
		</form>
	</BristolCard>

	<section aria-labelledby="offers-title" class="mt-10">
		<div class="mb-3 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
			<h2 id="offers-title" class="text-2xl font-extrabold text-ink">
				Offres reçues{#if offers}<span class="ml-2 text-lg text-ink-soft">{offers.length}</span
					>{/if}
			</h2>
			{#if stale > 0}
				<p class="flex flex-wrap items-center gap-3 bg-postit px-3 py-1.5">
					<span>
						<span class="font-bold">{stale} offre{stale > 1 ? 's' : ''} à noter</span>
						: jamais notée{stale > 1 ? 's' : ''}, ou objectifs, CV ou offre changés depuis.
					</span>
					<Button variant="quiet" disabled={rescoring} onclick={rescore}>
						{rescoring ? 'Notation…' : 'Noter maintenant'}
					</Button>
				</p>
			{/if}
		</div>

		{#if unavailable}
			<div role="alert">
				<p class="font-extrabold text-ink">Le serveur ne répond pas.</p>
				<Button onclick={load}>Réessayer</Button>
			</div>
		{:else if offers === null}
			<p class="text-ink-soft" role="status">Chargement…</p>
		{:else if offers.length === 0}
			<p class="text-ink-soft">Aucune offre pour l’instant.</p>
		{:else}
			<TableControls
				searchIn="Poste, entreprise, lieu, contrat"
				{query}
				onsearch={(q) => navigate({ q: q.trim() ? q : null }, true)}
				filters={FILTERS}
				{active}
				onfilter={(name, value) => navigate({ [name]: value })}
				onreset={reset}
				shown={shown.length}
				total={offers.length}
				noun={['offre', 'offres']}
			/>
			{#if shown.length === 0}
				<p class="text-ink-soft">Aucune offre ne correspond.</p>
			{:else}
				<div class="overflow-x-auto bg-paper">
					<table class="w-full min-w-[60rem] text-left">
						<thead>
							<tr class="border-b-2 border-ink text-sm text-ink-soft">
								<SortHeader column="fit" label="Adéquation" {sort} {onsort} class="pr-2 pl-4" />
								<SortHeader column="statut" label="Statut" {sort} {onsort} class="pr-4" />
								<SortHeader column="poste" label="Poste" {sort} {onsort} class="pr-4" />
								<SortHeader column="entreprise" label="Entreprise" {sort} {onsort} class="pr-4" />
								<SortHeader column="lieu" label="Lieu" {sort} {onsort} class="pr-4" />
								<SortHeader column="contrat" label="Contrat" {sort} {onsort} class="pr-4" />
								<SortHeader column="teletravail" label="Télétravail" {sort} {onsort} class="pr-4" />
								<SortHeader column="salaire" label="Salaire" {sort} {onsort} class="pr-4" />
								<SortHeader column="recue" label="Reçue" {sort} {onsort} class="pr-4" />
								<th class="w-0 pr-2" aria-label="Actions"></th>
							</tr>
						</thead>
						<tbody>
							{#each shown as offer (offer.id)}
								{@const status = STATUS[standing(offer)]}
								{@const aside = standing(offer) === 'dismissed' || standing(offer) === 'filtered'}
								<tr
									class={[
										'border-b border-ink/10',
										fresh.has(offer.id) && 'bg-bristol-green/40',
										aside && 'text-ink-soft'
									]}
								>
									<td class="py-2 pr-2 pl-4"><ScoreBadge {offer} /></td>
									<td class="py-2 pr-4">
										{#if offer.application_id}
											<a
												href={resolve('/candidatures/[id]', { id: String(offer.application_id) })}
												title="Voir la candidature"
												class={[
													'px-2 py-0.5 text-sm font-bold whitespace-nowrap text-ink underline-offset-4 hover:underline',
													status.colour
												]}>{status.label} →</a
											>
										{:else}
											<span
												class={['px-2 py-0.5 text-sm font-bold whitespace-nowrap', status.colour]}
												>{status.label}</span
											>
										{/if}
									</td>
									<td class="py-2 pr-4">
										<a
											href={resolve('/offres/[id]', { id: String(offer.id) })}
											class="font-extrabold text-ink">{offer.title}</a
										>
									</td>
									<td class="py-2 pr-4">{offer.company_name || '—'}</td>
									<td class="py-2 pr-4">{offer.locations.join(', ') || '—'}</td>
									<td class="py-2 pr-4">{offer.contract || '—'}</td>
									<td class="py-2 pr-4">{remoteLabels[offer.remote]}</td>
									<td class="py-2 pr-4 whitespace-nowrap tabular-nums">{salaryLabel(offer)}</td>
									<td class="py-2 pr-4 text-sm whitespace-nowrap text-ink-soft">
										{formatDateTime(offer.created_at)}
									</td>
									<td class="py-1 pr-2 text-right whitespace-nowrap">
										<OfferLink
											url={offer.url}
											title={offer.title}
											label="Annonce"
											class="mr-2 align-middle text-sm"
										/>
										{#if doomed === offer.id}
											<span class="inline-flex items-center gap-1 bg-bristol-salmon px-2 py-0.5">
												<span class="text-sm font-bold text-ink">Supprimer ?</span>
												<Button variant="quiet" onclick={() => remove(offer.id)}>Oui</Button>
												<Button variant="quiet" onclick={() => (doomed = null)}>Non</Button>
											</span>
										{:else}
											<button
												type="button"
												onclick={() => {
													if (offer.application_id != null) followed = offer;
													else doomed = offer.id;
												}}
												aria-label="Supprimer l’offre : {offer.title}"
												title={offer.application_id != null
													? 'Supprimer l’offre et sa candidature'
													: 'Supprimer l’offre'}
												class="inline-grid size-8 cursor-pointer place-items-center rounded-sm align-middle text-ink-soft hover:bg-bristol-salmon/60 hover:text-alert"
											>
												<TrashIcon />
											</button>
										{/if}
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{/if}
		{/if}
	</section>
</div>

{#if followed}
	{@const { id } = followed}
	<DeleteOfferDialog
		offer={followed}
		ondeleted={() => forget(id)}
		onclose={() => (followed = null)}
	/>
{/if}
