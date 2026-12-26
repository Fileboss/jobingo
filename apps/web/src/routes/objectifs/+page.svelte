<script lang="ts">
	import { onMount } from 'svelte';
	import { resolve } from '$app/paths';
	import { api } from '#lib/api/client.ts';
	import type { components } from '#lib/api/schema.d.ts';
	import { formatDateTime } from '#lib/observability/format.ts';
	import { MAX_CRITERIA, PRESETS, type Criterion } from '#lib/objectives/presets.ts';
	import { remoteLabels } from '#lib/offers/format.ts';
	import PlaceReadings from '#lib/objectives/PlaceReadings.svelte';
	import BristolCard from '#lib/ui/BristolCard.svelte';
	import Button from '#lib/ui/Button.svelte';
	import TagInput from '#lib/ui/TagInput.svelte';
	import Tick from '#lib/ui/Tick.svelte';
	import TrashIcon from '#lib/ui/TrashIcon.svelte';
	import RestoredNotice from '#lib/unsaved/RestoredNotice.svelte';
	import { Unsaved } from '#lib/unsaved/unsaved.svelte.ts';

	type Schemas = components['schemas'];
	type ObjectivesView = Schemas['ObjectivesView'];
	type Contract = Schemas['HardFilters']['contracts'][number];
	type Remote = Schemas['HardFilters']['remote'][number];

	const CONTRACTS: Contract[] = ['CDI', 'CDD', 'freelance', 'stage', 'alternance', 'interim'];
	const RADII = [0, 10, 30, 50, 100];
	const REMOTES: Remote[] = ['sur site', 'hybride', 'remote'];

	let view = $state.raw<ObjectivesView | null>(null);
	let phase = $state<'loading' | 'ready' | 'unavailable'>('loading');
	let saving = $state(false);
	let failure = $state<string | null>(null);

	let contracts = $state<Contract[]>([]);
	let remote = $state<Remote[]>([]);
	let locations = $state<string[]>([]);
	let radius = $state(30);
	// A number field binds a number, or null when empty.
	let salary = $state<number | null>(null);
	let keywords = $state<string[]>([]);
	let companies = $state<string[]>([]);
	let criteria = $state<Criterion[]>([]);
	let preferences = $state('');
	let savedKey = $state('');

	const unsaved = new Unsaved({
		key: 'objectifs',
		read: () => ({
			contracts,
			remote,
			locations,
			radius,
			salary,
			keywords,
			companies,
			criteria,
			preferences
		}),
		write: (kept) => {
			({
				contracts,
				remote,
				locations,
				radius,
				salary,
				keywords,
				companies,
				criteria,
				preferences
			} = kept);
		}
	});

	const list = (terms: string[]) => terms.map((term) => term.trim()).filter(Boolean);

	function body() {
		return {
			hard_filters: {
				contracts: [...contracts],
				remote: [...remote],
				locations: list(locations),
				radius_km: radius,
				salary_min_eur: salary,
				excluded_keywords: list(keywords),
				excluded_companies: list(companies)
			},
			criteria: criteria.map((c) => ({
				label: c.label.trim(),
				description: (c.description ?? '').trim(),
				weight: c.weight
			})),
			preferences: preferences.trim()
		};
	}

	function adopt(data: ObjectivesView) {
		view = data;
		const filters = data.objectives.hard_filters;
		contracts = [...(filters.contracts ?? [])];
		remote = [...(filters.remote ?? [])];
		locations = [...(filters.locations ?? [])];
		radius = filters.radius_km ?? 30;
		salary = filters.salary_min_eur ?? null;
		keywords = [...(filters.excluded_keywords ?? [])];
		companies = [...(filters.excluded_companies ?? [])];
		criteria = (data.objectives.criteria ?? []).map((c) => ({ ...c }));
		preferences = data.objectives.preferences ?? '';
		savedKey = JSON.stringify(body());
	}

	async function load() {
		try {
			const { data } = await api.GET('/api/objectives');
			if (!data) throw new Error('no objectives');
			adopt(data);
			unsaved.loaded();
			phase = 'ready';
		} catch {
			phase = 'unavailable';
		}
	}

	onMount(load);

	async function save(event: SubmitEvent) {
		event.preventDefault();
		if (criteriaProblem) {
			criterionFields[criteriaProblem.index]?.focus();
			return;
		}
		saving = true;
		failure = null;
		try {
			const { data } = await api.PUT('/api/objectives', { body: body() });
			if (!data) {
				failure = 'Ces objectifs sont refusés : vérifiez le salaire et les listes.';
				return;
			}
			adopt(data);
			unsaved.saved();
		} catch {
			failure = 'Le serveur ne répond pas. Vos réglages sont gardés : réessayez.';
		} finally {
			saving = false;
		}
	}

	function toggle<T>(values: T[], value: T, on: boolean): T[] {
		return on ? [...values, value] : values.filter((v) => v !== value);
	}

	function usePreset(name: string) {
		const preset = PRESETS.find((p) => p.name === name);
		if (preset) criteria = preset.criteria.map((c) => ({ ...c }));
	}

	function addCriterion() {
		if (criteria.length < MAX_CRITERIA)
			criteria = [...criteria, { label: '', description: '', weight: 1 }];
	}

	/** What the server would refuse, said before sending, on the criterion at fault. */
	let criteriaProblem = $derived.by((): { index: number; message: string } | null => {
		const labels = criteria.map((c) => c.label.trim().toLocaleLowerCase('fr'));
		if (!criteria.length) return { index: -1, message: 'Gardez au moins un critère.' };
		const unnamed = labels.findIndex((label) => !label);
		if (unnamed >= 0) return { index: unnamed, message: 'Chaque critère a besoin d’un nom.' };
		const repeated = labels.findIndex((label, i) => labels.indexOf(label) !== i);
		if (repeated >= 0) return { index: repeated, message: 'Deux critères portent le même nom.' };
		return null;
	});
	/** The name field of each criterion, to put the keyboard on the one at fault. */
	const criterionFields: HTMLInputElement[] = [];
	const criterionErrorId = 'objectifs-critere-erreur';

	let dirty = $derived(phase === 'ready' && JSON.stringify(body()) !== savedKey);
	let passing = $derived(view?.offers.filter((offer) => offer.passed) ?? []);
	let eliminated = $derived(view?.offers.filter((offer) => !offer.passed) ?? []);
</script>

<svelte:head>
	<title>Objectifs | Jobingo</title>
</svelte:head>

<div class="mx-auto w-full max-w-[96rem] flex-1 px-3 pt-2 pb-12 sm:px-6">
	<h1 class="text-5xl leading-tight font-extrabold text-ink">Objectifs</h1>
	<p class="mt-1 mb-6 max-w-3xl text-lg text-ink-soft">
		Ce que vous cherchez. Les filtres et les pondérations sont appliqués par le code ; seules vos
		préférences, en texte libre, sont lues par le modèle pour noter chaque offre.
	</p>

	{#if phase === 'loading'}
		<p class="text-ink-soft" role="status">Chargement…</p>
	{:else if phase === 'unavailable'}
		<div role="alert">
			<p class="text-xl font-extrabold text-ink">Le serveur ne répond pas.</p>
			<Button onclick={load}>Réessayer</Button>
		</div>
	{:else}
		<div class="grid gap-x-8 gap-y-10 xl:grid-cols-[minmax(0,1fr)_28rem]">
			<form class="grid gap-6" onsubmit={save}>
				{#if unsaved.restored && unsaved.dirty}
					<RestoredNotice ondiscard={() => unsaved.discard()} />
				{/if}
				<BristolCard title="Filtres éliminatoires" colour="salmon" tab={0}>
					<p class="mb-4 text-sm">
						Une offre est écartée seulement si elle indique une valeur qui ne passe pas. Si elle ne
						dit rien, elle reste, et l’inconnue est signalée.
					</p>
					<div class="grid gap-5 sm:grid-cols-2">
						<fieldset>
							<legend class="mb-1 font-bold">Contrats acceptés</legend>
							<div class="flex flex-wrap gap-x-5 gap-y-1">
								{#each CONTRACTS as value (value)}
									<Tick
										checked={contracts.includes(value)}
										onchange={(on) => (contracts = toggle(contracts, value, on))}>{value}</Tick
									>
								{/each}
							</div>
						</fieldset>
						<fieldset>
							<legend class="mb-1 font-bold">Télétravail accepté</legend>
							<div class="flex flex-wrap gap-x-5 gap-y-1">
								{#each REMOTES as value (value)}
									<Tick
										checked={remote.includes(value)}
										onchange={(on) => (remote = toggle(remote, value, on))}
										>{remoteLabels[value]}</Tick
									>
								{/each}
							</div>
						</fieldset>
						<div class="grid content-start gap-1">
							<span class="font-bold" aria-hidden="true">Lieux</span>
							<TagInput
								bind:value={locations}
								label="Lieux"
								item="le lieu"
								placeholder="Lyon, Villeurbanne…"
								class="rounded-sm border border-ink/40 bg-paper px-3 py-2 focus-within:border-ink"
							/>
							<label class="mt-1 flex flex-wrap items-center gap-2">
								<span class="text-sm font-bold">Et autour</span>
								<select
									bind:value={radius}
									name="radius"
									class="rounded-sm border-ink/40 bg-paper py-1 text-sm focus:border-ink focus:ring-ink"
								>
									{#each RADII as km (km)}
										<option value={km}>{km ? `jusqu’à ${km} km` : 'ce lieu exactement'}</option>
									{/each}
								</select>
							</label>
							<PlaceReadings places={list(locations)} {radius} />
							<span class="text-sm text-ink-soft"
								>Une virgule sépare deux lieux : des villes, un département ou une région.</span
							>
						</div>
						<label class="grid gap-1">
							<span class="font-bold">Salaire minimum</span>
							<input
								bind:value={salary}
								name="salary-min"
								autocomplete="off"
								type="number"
								min="0"
								step="any"
								inputmode="numeric"
								placeholder="55&#8239;000…"
								class="rounded-sm border-ink/40 bg-paper tabular-nums focus:border-ink focus:ring-ink"
							/>
							<span class="text-sm text-ink-soft"
								>En euros bruts annuels, comparé au haut de la fourchette ; un salaire mensuel
								compte pour douze mois. 0 € accepte tout, stages compris ; vide, rien n’est filtré.</span
							>
						</label>
						<div class="grid content-start gap-1">
							<span class="font-bold" aria-hidden="true">Mots-clés exclus</span>
							<TagInput
								bind:value={keywords}
								label="Mots-clés exclus"
								placeholder="régie, ESN, centre d’appels…"
								class="rounded-sm border border-ink/40 bg-paper px-3 py-2 focus-within:border-ink"
							/>
							<span class="text-sm text-ink-soft"
								>Cherchés dans l’intitulé et l’annonce. Une virgule sépare deux mots-clés, qui
								peuvent avoir plusieurs mots.</span
							>
						</div>
						<div class="grid content-start gap-1">
							<span class="font-bold" aria-hidden="true">Entreprises exclues</span>
							<TagInput
								bind:value={companies}
								label="Entreprises exclues"
								item="l’entreprise"
								class="rounded-sm border border-ink/40 bg-paper px-3 py-2 focus-within:border-ink"
							/>
						</div>
					</div>
				</BristolCard>

				<BristolCard title="Critères" colour="yellow" tab={1}>
					<div class="mb-4 flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
						<p class="max-w-2xl text-sm">
							Ce sur quoi vous voulez juger une offre, avec vos mots : le modèle note chaque critère
							de 0 à 10, et l’adéquation est leur moyenne pondérée, calculée par le code. À 0, un
							critère ne compte pas. Le salaire est noté à part : inutile d’en faire un critère.
						</p>
						<label class="grid gap-1 text-sm">
							<span class="font-bold">Partir d’un modèle</span>
							<select
								value=""
								onchange={(event) => {
									usePreset(event.currentTarget.value);
									event.currentTarget.value = '';
								}}
								class="rounded-sm border-ink/40 bg-paper py-1 text-sm focus:border-ink focus:ring-ink"
							>
								<option value="" disabled>Choisir un profil…</option>
								{#each PRESETS as preset (preset.name)}
									<option value={preset.name}>{preset.label}</option>
								{/each}
							</select>
						</label>
					</div>
					<ol class="@container grid gap-3">
						{#each criteria as criterion, index (index)}
							<li
								class="grid items-end gap-x-4 gap-y-2 rounded-sm bg-paper/70 px-3 py-3 @md:grid-cols-[minmax(0,12rem)_minmax(0,1fr)] @3xl:grid-cols-[minmax(0,12rem)_minmax(0,1fr)_10rem_auto]"
							>
								<label class="grid min-w-0 gap-1">
									<span class="text-sm font-bold">Critère {index + 1}</span>
									<input
										bind:this={criterionFields[index]}
										bind:value={criterion.label}
										aria-invalid={criteriaProblem?.index === index || undefined}
										aria-describedby={criteriaProblem?.index === index
											? criterionErrorId
											: undefined}
										name="criterion-{index + 1}"
										autocomplete="off"
										maxlength="60"
										placeholder="Mission…"
										class="w-full min-w-0 rounded-sm border-ink/40 bg-paper font-bold focus:border-ink focus:ring-ink"
									/>
								</label>
								<label class="grid min-w-0 gap-1">
									<span class="text-sm text-ink-soft">Ce qu’il juge</span>
									<input
										bind:value={criterion.description}
										name="criterion-{index + 1}-description"
										autocomplete="off"
										maxlength="300"
										placeholder="ce que le poste fait faire…"
										class="w-full min-w-0 rounded-sm border-ink/40 bg-paper focus:border-ink focus:ring-ink"
									/>
								</label>
								<label class="grid min-w-0 gap-1">
									<span class="flex items-baseline justify-between text-sm">
										<span class="text-ink-soft">Poids</span>
										<span class="font-extrabold text-ink tabular-nums">× {criterion.weight}</span>
									</span>
									<input
										type="range"
										min="0"
										max="5"
										step="0.5"
										bind:value={criterion.weight}
										aria-label="Poids : {criterion.label || `critère ${index + 1}`}"
										class="w-full min-w-0 accent-ink"
									/>
								</label>
								<button
									type="button"
									onclick={() => (criteria = criteria.filter((_, i) => i !== index))}
									disabled={criteria.length <= 1}
									aria-label="Retirer le critère : {criterion.label || index + 1}"
									title="Retirer le critère"
									class="grid size-9 cursor-pointer place-items-center justify-self-end rounded-sm text-ink-soft hover:bg-bristol-salmon/60 hover:text-alert disabled:cursor-not-allowed disabled:opacity-30 disabled:hover:bg-transparent"
								>
									<TrashIcon />
								</button>
								{#if criteriaProblem?.index === index}
									<p
										id={criterionErrorId}
										role="alert"
										class="col-span-full text-sm font-bold text-alert"
									>
										{criteriaProblem.message}
									</p>
								{/if}
							</li>
						{/each}
					</ol>
					<div class="mt-3 flex flex-wrap items-center gap-4">
						<Button
							variant="quiet"
							onclick={addCriterion}
							disabled={criteria.length >= MAX_CRITERIA}>Ajouter un critère</Button
						>
						<span class="text-sm text-ink-soft">{criteria.length} sur {MAX_CRITERIA} au plus.</span>
					</div>
					{#if criteriaProblem?.index === -1}
						<p role="alert" class="mt-3 bg-paper px-4 py-2 font-bold text-ink">
							{criteriaProblem.message}
						</p>
					{/if}
				</BristolCard>

				<BristolCard title="Ce que vous cherchez" colour="green" tab={2}>
					<label class="grid gap-1">
						<span class="sr-only">Préférences</span>
						<textarea
							bind:value={preferences}
							name="preferences"
							rows="6"
							maxlength="4000"
							placeholder="Le poste, l’équipe, les pratiques qui comptent pour vous, ce que vous évitez…"
							class="rounded-sm border-ink/40 bg-paper focus:border-ink focus:ring-ink"></textarea>
						<span class="text-sm">
							Lu par le modèle pour noter les offres. Votre nom, votre e-mail et votre téléphone y
							sont remplacés par « [CANDIDAT] » avant l’envoi.
						</span>
					</label>
				</BristolCard>

				{#if failure}
					<p role="alert" class="bg-alert px-4 py-2 font-bold text-white">{failure}</p>
				{/if}
				<div class="flex flex-wrap items-center gap-4">
					<Button type="submit" disabled={!dirty || saving}>Enregistrer</Button>
					<p role="status" class="text-ink-soft">
						{#if saving}
							Enregistrement…
						{:else if dirty}
							Modifications non enregistrées.
						{:else if view?.updated_at}
							Enregistrés le {formatDateTime(view.updated_at)}.
						{:else}
							Jamais enregistrés : rien n’est filtré.
						{/if}
					</p>
				</div>
			</form>

			<aside aria-labelledby="preview-title" class="self-start xl:sticky xl:top-3">
				<h2 id="preview-title" class="text-2xl font-extrabold text-ink">
					Vos offres à travers ces filtres
				</h2>
				{#if !view || view.offers.length === 0}
					<p class="mt-2 text-ink-soft">
						Aucune offre reçue pour l’instant. Collez-en dans
						<a href={resolve('/offres')} class="font-bold text-ink">Offres</a>.
					</p>
				{:else}
					<p class="mt-1 mb-3 text-ink-soft">
						{passing.length} sur {view.offers.length} passent{dirty
							? ', avec les filtres enregistrés'
							: ''}.
					</p>
					{#if eliminated.length}
						<h3 class="mb-1 font-extrabold text-alert">Écartées</h3>
						<ul class="mb-4 grid gap-1.5">
							{#each eliminated as offer (offer.offer_id)}
								<li class="bg-paper px-3 py-2">
									<a
										href={resolve('/offres/[id]', { id: String(offer.offer_id) })}
										class="font-bold text-ink">{offer.title}</a
									>
									<span class="text-sm text-ink-soft">{offer.company_name}</span>
									<p class="text-sm">{offer.eliminated_by.join(' · ')}</p>
								</li>
							{/each}
						</ul>
					{/if}
					{#if passing.length}
						<h3 class="mb-1 font-extrabold text-ink">Retenues</h3>
						<ul class="grid gap-1.5">
							{#each passing as offer (offer.offer_id)}
								<li class="bg-paper px-3 py-2">
									<a
										href={resolve('/offres/[id]', { id: String(offer.offer_id) })}
										class="font-bold text-ink">{offer.title}</a
									>
									<span class="text-sm text-ink-soft">{offer.company_name}</span>
									{#if offer.unknown.length}
										<p class="text-sm text-ink-soft">Inconnu : {offer.unknown.join(', ')}</p>
									{/if}
								</li>
							{/each}
						</ul>
					{/if}
				{/if}
			</aside>
		</div>
	{/if}
</div>
