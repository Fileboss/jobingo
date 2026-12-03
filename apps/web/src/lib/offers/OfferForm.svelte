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
			url,
			description
		}),
		write: (kept) => {
			({ title, company, places, contract, remote, salaryMin, salaryMax, url, description } = kept);
		}
	});
	unsaved.loaded();

	function cancel() {
		unsaved.abandon();
		oncancel();
	}

	let saving = $state(false);
	let failure = $state<string | null>(null);

	/** What the server would refuse, said before sending. */
	let problem = $derived.by(() => {
		if (!title.trim()) return 'L’intitulé est obligatoire.';
		if (salaryMin != null && salaryMax != null && salaryMin > salaryMax)
			return 'Le salaire minimum dépasse le maximum.';
		if (url.trim() && !/^https?:\/\/\S+$/i.test(url.trim()))
			return 'L’adresse de l’annonce doit commencer par http:// ou https://.';
		return null;
	});

	/** An empty number field is `null`, or an empty string in some browsers. */
	const amount = (value: number | null | string) =>
		value === null || value === '' ? null : Math.round(Number(value));

	async function save(event: SubmitEvent) {
		event.preventDefault();
		if (problem) return;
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
		<label class="grid gap-1">
			<span class="text-sm font-bold">Intitulé</span>
			<input class={input} bind:value={title} required maxlength="300" />
		</label>
		<label class="grid gap-1">
			<span class="text-sm font-bold">Entreprise</span>
			<input class={input} bind:value={company} maxlength="300" />
		</label>
		<label class="grid gap-1 sm:col-span-2">
			<span class="text-sm font-bold">Lieux</span>
			<input class={input} bind:value={places} placeholder="Lyon, Grenoble" />
			<span class="text-sm text-ink-soft"
				>Séparés par des virgules ; le premier sert à reconnaître l’offre.</span
			>
		</label>
		<label class="grid gap-1">
			<span class="text-sm font-bold">Contrat</span>
			<select class={input} bind:value={contract}>
				{#each CONTRACTS as choice (choice)}
					<option value={choice}>{choice || 'Non précisé'}</option>
				{/each}
			</select>
		</label>
		<label class="grid gap-1">
			<span class="text-sm font-bold">Télétravail</span>
			<select class={input} bind:value={remote}>
				{#each REMOTES as choice (choice)}
					<option value={choice}>{choice ? remoteLabels[choice] : 'Non précisé'}</option>
				{/each}
			</select>
		</label>
		<label class="grid gap-1">
			<span class="text-sm font-bold">Salaire minimum (€ brut par an)</span>
			<input
				class={input}
				type="number"
				min="0"
				step="1000"
				bind:value={salaryMin}
				placeholder="55000"
			/>
		</label>
		<label class="grid gap-1">
			<span class="text-sm font-bold">Salaire maximum (€ brut par an)</span>
			<input
				class={input}
				type="number"
				min="0"
				step="1000"
				bind:value={salaryMax}
				placeholder="62000"
			/>
		</label>
		<label class="grid gap-1 sm:col-span-2">
			<span class="text-sm font-bold">Adresse de l’annonce</span>
			<input class={input} type="url" bind:value={url} placeholder="https://…" maxlength="2000" />
		</label>
		<label class="grid gap-1 sm:col-span-2">
			<span class="text-sm font-bold">Annonce</span>
			<textarea
				class={[input, 'leading-relaxed']}
				rows="10"
				bind:value={description}
				maxlength="50000"></textarea>
		</label>
	</div>

	{#if failure || problem}
		<p
			role="alert"
			class={['px-4 py-2 font-bold', failure ? 'bg-alert text-white' : 'bg-paper text-ink']}
		>
			{failure ?? problem}
		</p>
	{/if}
	<div class="flex flex-wrap items-center gap-3">
		<Button type="submit" disabled={saving || problem !== null}>
			{saving ? 'Enregistrement…' : 'Enregistrer la correction'}
		</Button>
		<Button variant="quiet" onclick={cancel} disabled={saving}>Annuler</Button>
	</div>
</form>
