<script lang="ts">
	import { api } from '#lib/api/client.ts';
	import Button from '#lib/ui/Button.svelte';
	import { added } from './diff.ts';
	import type { LetterBlock, LetterEditor, Paragraph } from './letter.svelte.ts';

	type Props = {
		editor: LetterEditor;
		paragraph: Paragraph;
		index: number;
		/** Already in the library, word for word. */
		stored: boolean;
		onblock: (block: LetterBlock) => void;
	};
	let { editor, paragraph, index, stored, onblock }: Props = $props();

	let trail = $derived(editor.trail(paragraph.id));
	let proposal = $derived(editor.proposal(paragraph));
	let naming = $state(false);
	let name = $state('');
	let failure = $state<string | null>(null);
	let nameField = $state<HTMLInputElement>();

	function askName() {
		name = paragraph.id === trail?.id ? '' : paragraph.name;
		failure = null;
		naming = true;
	}

	$effect(() => {
		if (naming) nameField?.focus();
	});

	async function keep(event: SubmitEvent) {
		event.preventDefault();
		if (!name.trim()) return nameField?.focus();
		failure = null;
		try {
			const { data, error } = await api.POST('/api/letter-blocks', {
				body: { name, text: paragraph.text }
			});
			if (!data) {
				failure =
					error && 'message' in error ? String(error.message) : 'Le bloc n’a pas pu être gardé.';
				return;
			}
			paragraph.name = data.name;
			editor.changed();
			naming = false;
			onblock(data);
		} catch {
			failure = 'Le serveur ne répond pas. Réessayez.';
		}
	}
</script>

<article class="border-l-3 border-bristol-yellow py-1 pl-4" aria-label={paragraph.name}>
	<header class="flex flex-wrap items-baseline gap-x-4 gap-y-0.5 text-sm">
		<h2 class="mr-auto text-base font-extrabold wrap-anywhere text-ink">{paragraph.name}</h2>
		{#if index > 0}
			<Button
				variant="quiet"
				class="!px-0"
				aria-label="Monter : {paragraph.name}"
				onclick={() => editor.move(index, -1)}>Monter</Button
			>
		{/if}
		{#if index < editor.paragraphs.length - 1}
			<Button
				variant="quiet"
				class="!px-0"
				aria-label="Descendre : {paragraph.name}"
				onclick={() => editor.move(index, 1)}>Descendre</Button
			>
		{/if}
		{#if paragraph.text.trim() && !proposal}
			<Button
				variant="quiet"
				class="!px-0"
				disabled={editor.adapting !== null}
				aria-label="Adapter à l’offre : {paragraph.name}"
				onclick={() => editor.adapt(paragraph.id)}
				>{editor.adapting === paragraph.id ? 'Adaptation…' : 'Adapter'}</Button
			>
		{/if}
		{#if paragraph.text.trim() && !stored && !naming}
			<Button
				variant="quiet"
				class="!px-0"
				aria-label="Garder comme bloc : {paragraph.name}"
				onclick={askName}>Garder comme bloc</Button
			>
		{/if}
		<Button
			variant="quiet"
			class="!px-0"
			aria-label="Retirer : {paragraph.name}"
			onclick={() => editor.remove(index)}>Retirer</Button
		>
	</header>
	<textarea
		bind:value={paragraph.text}
		oninput={() => editor.changed()}
		data-paragraph={paragraph.id}
		aria-label="Texte : {paragraph.name}"
		placeholder="Écrivez ce paragraphe…"
		rows="2"
		maxlength="8000"
		class="mt-1 field-sizing-content min-h-8 w-full min-w-0 resize-none border-0 bg-transparent p-0 leading-relaxed wrap-anywhere focus:ring-0 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ink"
	></textarea>

	{#if proposal?.rejected_reason}
		<div class="mt-2 bg-postit px-3 py-2 text-sm">
			<p>
				<span class="font-bold">Proposition refusée par le code</span>
				({proposal.rejected_reason}) : votre texte est gardé.
			</p>
			<details class="mt-1">
				<summary class="cursor-pointer font-bold text-ink">Voir ce que l’IA proposait</summary>
				<p class="mt-1 wrap-anywhere whitespace-pre-line">{proposal.proposed}</p>
			</details>
			<Button variant="quiet" class="!px-0" onclick={() => editor.settle(paragraph, false)}
				>Fermer</Button
			>
		</div>
	{:else if proposal}
		<div class="mt-2 bg-bristol-green px-4 py-3">
			<p class="text-sm font-extrabold text-ink">Proposition de l’IA</p>
			<p class="mt-1 leading-relaxed wrap-anywhere whitespace-pre-line">
				{#each added(proposal.original, proposal.proposed) as piece, i (i)}{#if piece.added}<mark
							class="bg-paper font-bold text-ink-deep">{piece.text}</mark
						>{:else}{piece.text}{/if}{/each}
			</p>
			{#if proposal.unsourced_names.length}
				<p class="mt-1 text-sm font-bold text-alert">
					À vérifier : {proposal.unsourced_names.join(', ')}, absent{proposal.unsourced_names
						.length > 1
						? 's'
						: ''} de l’offre, de votre CV et de vos notes.
				</p>
			{/if}
			<div class="mt-2 flex flex-wrap items-center gap-4">
				<Button
					aria-label="Accepter la proposition : {paragraph.name}"
					onclick={() => editor.settle(paragraph, true)}>Accepter</Button
				>
				<Button
					variant="quiet"
					aria-label="Garder mon texte : {paragraph.name}"
					onclick={() => editor.settle(paragraph, false)}>Garder mon texte</Button
				>
			</div>
		</div>
	{/if}
	{#if naming}
		<form class="mt-2 flex flex-wrap items-center gap-3 bg-bristol-lilac px-3 py-2" onsubmit={keep}>
			<label class="flex min-w-0 flex-1 basis-56 items-center gap-2 text-sm font-bold">
				Nom du bloc
				<input
					bind:this={nameField}
					bind:value={name}
					autocomplete="off"
					maxlength="80"
					class="w-full min-w-0 rounded-sm border-ink/40 bg-paper py-1 font-medium focus:border-ink focus:ring-ink"
				/>
			</label>
			<Button type="submit">Garder</Button>
			<Button variant="quiet" onclick={() => (naming = false)}>Annuler</Button>
			{#if failure}<p role="alert" class="w-full text-sm font-bold text-alert">{failure}</p>{/if}
		</form>
	{/if}
	{#if trail?.rejected_reason && paragraph.text !== trail.proposed}
		<p class="mt-2 bg-postit px-3 py-2 text-sm">
			<span class="font-bold">Proposition refusée par le code</span>
			({trail.rejected_reason}) : « {trail.proposed} »
			<button
				type="button"
				onclick={() => {
					paragraph.text = trail.proposed;
					editor.changed();
				}}
				class="ml-1 cursor-pointer font-bold text-ink underline underline-offset-4"
			>
				Utiliser quand même
			</button>
		</p>
	{/if}
	{#if trail?.unsourced_names.length && paragraph.text === trail.proposed}
		<p class="mt-1 text-sm font-bold text-alert">
			À vérifier : {trail.unsourced_names.join(', ')}, absent{trail.unsourced_names.length > 1
				? 's'
				: ''} des sources.
		</p>
	{/if}
</article>
