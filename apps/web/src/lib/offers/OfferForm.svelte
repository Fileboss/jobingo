<script lang="ts">
	import { untrack } from 'svelte';
	import { api } from '#lib/api/client.ts';
	import Button from '#lib/ui/Button.svelte';
	import RestoredNotice from '#lib/unsaved/RestoredNotice.svelte';
	import { correctionKey, Unsaved } from '#lib/unsaved/unsaved.svelte.ts';
	import { remoteLabels, type ScoredOffer } from './format.ts';

	type Props = {
		offer: ScoredOffer;
		onsaved: (offer: ScoredOffer) => void;
		oncancel: () => void;
	};
	let { offer, onsaved, oncancel }: Props = $props();

	const CONTRACTS = ['', 'CDI', 'CDD', 'freelance', 'stage', 'alternance', 'interim'] as const;
	const REMOTES = ['', 'sur site', 'hybride', 'remote'] as const;

	// The form starts from the offer as stored, then belongs to the user until saved.
	const initial = untrack(() => offer);
	let title = $state(initial.title);
	let company = $state(initial.company_name);
	let places = $state(initial.locations.join(', '));
	let contract = $state(initial.contract);
	let remote = $state(initial.remote);
	let salaryMin = $state<number | null>(initial.salary_min ?? null);
	let salaryMax = $state<number | null>(initial.salary_max ?? null);
	let salaryPeriod = $state(initial.salary_period);
	let url = $state(initial.url ?? '');
	let description = $state(initial.description_md);

	const unsaved = new Unsaved({
		key: correctionKey(initial.id),
		read: () => ({
			title,
			company,
			places,
			contract,
			remote,
			salaryMin,
			salaryMax,
			salaryPeriod,
			url,
			description
		}),
		write: (kept) => {
			({
				title,
				company,
				places,
				contract,
				remote,
				salaryMin,
				salaryMax,
				salaryPeriod,
				url,
				description
			} = kept);
		}
	});
	unsaved.loaded();

	function cancel() {
		unsaved.abandon();
		oncancel();
	}

	let saving = $state(false);
	let failure = $state<string | null>(null);

	type Field = 'title' | 'salaryMax' | 'url';
	/** What the server would refuse, said before sending, under the field at fault. */
	let problem = $derived.by((): { field: Field; message: string } | null => {
		if (!title.trim()) return { field: 'title', message: 'L’intitulé est obligatoire.' };
		if (salaryMin != null && salaryMax != null && salaryMin > salaryMax)
			return { field: 'salaryMax', message: 'Le salaire minimum dépasse le maximum.' };
		if (url.trim() && !/^https?:\/\/\S+$/i.test(url.trim()))
			return {
				field: 'url',
				message: 'L’adresse de l’annonce doit commencer par http:// ou https://.'
			};
		return null;
	});
	const fields: Partial<Record<Field, HTMLInputElement>> = {};
	const errorId = (field: Field) => `offre-${initial.id}-${field}-erreur`;
	/** The attributes of a field, invalid while it holds the problem. */
	const check = (field: Field) =>
		problem?.field === field
			? { 'aria-invalid': true as const, 'aria-describedby': errorId(field) }
			: {};

	/** An empty number field is `null`, or an empty string in some browsers. */
	const amount = (value: number | null | string) =>
		value === null || value === '' ? null : Math.round(Number(value));

	async function save(event: SubmitEvent) {
		event.preventDefault();
		if (problem) {
			fields[problem.field]?.focus();
			return;
		}
		saving = true;
		failure = null;
		try {
			const { data, error, response } = await api.PUT('/api/offers/{offer_id}', {
				params: { path: { offer_id: offer.id } },
				body: {
					title: title.trim(),
					company_name: company.trim(),
					locations: places
						.split(/[,;\n]/)
						.map((place) => place.trim())
						.filter(Boolean),
					contract,
					remote,
					salary_min: amount(salaryMin),
					salary_max: amount(salaryMax),
					salary_period: salaryPeriod,
					url: url.trim() || null,
					description_md: description
				}
			});
			if (data) {
				unsaved.saved();
				onsaved(data);
				return;
			}
			if (error && 'message' in error) failure = String(error.message);
			else if (response.status === 404) failure = 'Cette offre n’existe plus.';
			else failure = 'La correction a été refusée : vérifiez les champs.';
		} catch {
			failure = 'Le serveur ne répond pas. Vos corrections sont gardées : réessayez.';
		} finally {
			saving = false;
		}
	}

	const input =
		'w-full rounded-sm border-ink/40 bg-paper focus:border-ink focus:ring-ink disabled:opacity-60';
</script>

{#snippet error(field: Field)}
	{#if problem?.field === field}
		<span id={errorId(field)} role="alert" class="text-sm font-bold text-alert">
			{problem.message}
		</span>
	{/if}
{/snippet}

<form
	class="mt-5 grid gap-5 bg-bristol-yellow px-5 py-5"
	onsubmit={save}
	aria-label="Corriger l’offre"
>
	<div>
		<h2 class="text-2xl font-extrabold text-ink">Corriger l’offre</h2>
		<p class="mt-1 max-w-3xl text-sm">
			Vos valeurs remplacent ce que le modèle a lu. Une source reçue plus tard complétera seulement
			les champs vides. La note devient périmée : notez à nouveau l’offre une fois corrigée.
		</p>
	</div>

	{#if unsaved.restored && unsaved.dirty}
		<RestoredNotice ondiscard={() => unsaved.discard()} />
	{/if}

	<div class="grid gap-4 sm:grid-cols-2">
		<div class="grid gap-1">
			<label class="grid gap-1">
				<span class="text-sm font-bold">Intitulé</span>
				<input
					class={input}
					bind:this={fields.title}
					bind:value={title}
					{...check('title')}
					name="title"
					autocomplete="off"
					required
					maxlength="300"
				/>
			</label>
			{@render error('title')}
		</div>
		<label class="grid gap-1">
			<span class="text-sm font-bold">Entreprise</span>
			<input class={input} bind:value={company} name="company" autocomplete="off" maxlength="300" />
		</label>
		<label class="grid gap-1 sm:col-span-2">
			<span class="text-sm font-bold">Lieux</span>
			<input
				class={input}
				bind:value={places}
				name="places"
				autocomplete="off"
				placeholder="Lyon, Grenoble…"
			/>
			<span class="text-sm text-ink-soft"
				>Séparés par des virgules ; le premier sert à reconnaître l’offre.</span
			>
		</label>
		<label class="grid gap-1">
			<span class="text-sm font-bold">Contrat</span>
			<select class={input} bind:value={contract} name="contract">
				{#each CONTRACTS as choice (choice)}
					<option value={choice}>{choice || 'Non précisé'}</option>
				{/each}
			</select>
		</label>
		<label class="grid gap-1">
			<span class="text-sm font-bold">Télétravail</span>
			<select class={input} bind:value={remote} name="remote">
				{#each REMOTES as choice (choice)}
					<option value={choice}>{choice ? remoteLabels[choice] : 'Non précisé'}</option>
				{/each}
			</select>
		</label>
		<label class="grid gap-1">
			<span class="text-sm font-bold">Salaire minimum (€ brut par {salaryPeriod})</span>
			<input
				class={input}
				type="number"
				min="0"
				step="any"
				bind:value={salaryMin}
				name="salary-min"
				autocomplete="off"
				placeholder="55&#8239;000…"
			/>
		</label>
		<div class="grid gap-1">
			<label class="grid gap-1">
				<span class="text-sm font-bold">Salaire maximum (€ brut par {salaryPeriod})</span>
				<input
					class={input}
					type="number"
					min="0"
					step="any"
					bind:this={fields.salaryMax}
					bind:value={salaryMax}
					{...check('salaryMax')}
					name="salary-max"
					autocomplete="off"
					placeholder="62&#8239;000…"
				/>
			</label>
			{@render error('salaryMax')}
		</div>
		<label class="grid gap-1 sm:max-w-xs">
			<span class="text-sm font-bold">Ces montants sont</span>
			<select class={input} bind:value={salaryPeriod} name="salary-period">
				<option value="an">par an</option>
				<option value="mois">par mois</option>
			</select>
		</label>
		<div class="grid gap-1 sm:col-span-2">
			<label class="grid gap-1">
				<span class="text-sm font-bold">Adresse de l’annonce</span>
				<input
					class={input}
					type="url"
					bind:this={fields.url}
					bind:value={url}
					{...check('url')}
					name="url"
					autocomplete="off"
					spellcheck="false"
					placeholder="https://…"
					maxlength="2000"
				/>
			</label>
			{@render error('url')}
		</div>
		<label class="grid gap-1 sm:col-span-2">
			<span class="text-sm font-bold">Annonce</span>
			<textarea
				class={[input, 'leading-relaxed']}
				rows="10"
				name="description"
				bind:value={description}
				maxlength="50000"></textarea>
		</label>
	</div>

	{#if failure}
		<p role="alert" class="bg-alert px-4 py-2 font-bold text-white">{failure}</p>
	{/if}
	<div class="flex flex-wrap items-center gap-3">
		<Button type="submit" disabled={saving}>
			{saving ? 'Enregistrement…' : 'Enregistrer la correction'}
		</Button>
		<Button variant="quiet" onclick={cancel} disabled={saving}>Annuler</Button>
	</div>
</form>
