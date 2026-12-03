<script lang="ts">
	import Button from '#lib/ui/Button.svelte';
	import RuledArea from '#lib/ui/RuledArea.svelte';
	import TagInput from '#lib/ui/TagInput.svelte';
	import TextField from '#lib/ui/TextField.svelte';
	import type { ExperienceFields } from './editor.svelte.ts';

	type Props = {
		experience: ExperienceFields;
		flagged: boolean;
		first: boolean;
		last: boolean;
		onmove: (delta: number) => void;
		onremove: () => void;
		autofocus?: boolean;
	};
	let { experience, flagged, first, last, onmove, onremove, autofocus = false }: Props = $props();

	let name = $derived(experience.structured ? experience.company : experience.title);
	let heading = $derived(name.trim() || 'nouvelle expérience');
	let titleField = $state<HTMLTextAreaElement>();

	$effect(() => {
		if (autofocus) titleField?.focus();
	});

	// A free title that the server could not split: the user can turn it into a company.
	function detail() {
		experience.company = experience.title;
		experience.title = '';
		experience.structured = true;
	}
</script>

<article class="grid gap-x-6 gap-y-2 py-4 sm:grid-cols-[15rem_minmax(0,1fr)]">
	<div class="grid content-start gap-1">
		{#if experience.structured}
			<TextField
				bind:value={experience.company}
				bind:element={titleField}
				label="Entreprise"
				placeholder="Entreprise"
				class="text-[1.375rem] font-extrabold"
			/>
			<TextField bind:value={experience.role} label="Poste de {heading}" placeholder="Poste" />
			<!-- Each date is as wide as its text, so the dash sits right after the start. -->
			<div class="flex flex-wrap items-baseline gap-x-2">
				<TextField
					bind:value={experience.start}
					label="Début de {heading}"
					placeholder="Début"
					class="field-sizing-content !w-auto min-w-12"
				/>
				<span aria-hidden="true">–</span>
				<TextField
					bind:value={experience.end}
					label="Fin de {heading}"
					placeholder="Fin"
					class="field-sizing-content !w-auto min-w-12"
				/>
			</div>
		{:else}
			<TextField
				bind:value={experience.title}
				bind:element={titleField}
				label="Intitulé"
				placeholder="Intitulé"
				class="text-[1.375rem] font-extrabold"
			/>
			<Button variant="quiet" class="w-fit !px-0 text-sm" onclick={detail}>
				Détailler l’intitulé
			</Button>
		{/if}
		<TagInput
			bind:value={experience.tags}
			label="Mots-clés de {heading}"
			placeholder="Mots-clés, avec des virgules"
			class="text-[0.9375rem]"
		/>
		{#if flagged}
			<p class="w-fit bg-postit px-2 text-sm font-bold">À vérifier</p>
		{/if}
		<!-- Only the moves that apply are shown, so the row starts at the edge, on one line. -->
		<div class="mt-1 flex flex-wrap gap-x-4 text-sm">
			{#if !first}
				<Button
					variant="quiet"
					aria-label="Monter {heading}"
					class="!px-0"
					onclick={() => onmove(-1)}>Monter</Button
				>
			{/if}
			{#if !last}
				<Button
					variant="quiet"
					aria-label="Descendre {heading}"
					class="!px-0"
					onclick={() => onmove(1)}>Descendre</Button
				>
			{/if}
			<Button variant="quiet" aria-label="Retirer {heading}" class="!px-0" onclick={onremove}
				>Retirer</Button
			>
		</div>
	</div>
	<RuledArea
		bind:value={
			() => experience.bullets.join('\n'), (value) => (experience.bullets = value.split('\n'))
		}
		label="Réalisations de {heading}, une par ligne"
		placeholder="Une réalisation par ligne, avec #mot-clé ou #&quot;plusieurs mots&quot; à la fin si besoin"
		rows={3}
	/>
</article>
