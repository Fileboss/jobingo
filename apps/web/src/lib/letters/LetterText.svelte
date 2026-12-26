<script lang="ts">
	import type { components } from '#lib/api/schema.d.ts';
	import Button from '#lib/ui/Button.svelte';

	type Props = {
		text: components['schemas']['LetterText'] | null;
		/** Why the text shown is not the letter on screen yet; empty when it is. */
		waiting: string;
	};
	let { text, waiting }: Props = $props();

	let said = $state('');
	let timer: ReturnType<typeof setTimeout> | undefined;

	async function copy(value: string, done: string) {
		clearTimeout(timer);
		try {
			await navigator.clipboard.writeText(value);
			said = done;
		} catch {
			said = 'La copie a échoué : sélectionnez le texte.';
		}
		timer = setTimeout(() => (said = ''), 2500);
	}
</script>

<div class="rounded-sm bg-paper px-5 py-5">
	<div class="mb-4 flex flex-wrap items-center gap-x-4 gap-y-1">
		<Button
			disabled={!text || waiting !== ''}
			onclick={() => text && copy(text.body, 'Lettre copiée.')}
		>
			Copier la lettre
		</Button>
		<p role="status" class="text-sm font-bold text-ink">{waiting || said}</p>
	</div>
	{#if text}
		<div class="mb-4 flex items-baseline gap-x-3 border-b border-ink/25 pb-2 text-sm">
			<p class="min-w-0 flex-1 wrap-anywhere">
				<span class="font-bold text-ink-soft">Objet</span>
				<span class="ml-1 font-bold text-ink">{text.subject}</span>
			</p>
			<Button
				variant="quiet"
				class="!px-0"
				aria-label="Copier l’objet"
				onclick={() => copy(text.subject, 'Objet copié.')}>Copier</Button
			>
		</div>
		<p class="leading-relaxed wrap-anywhere whitespace-pre-line">{text.body}</p>
	{:else}
		<p class="text-ink-soft">Le texte de la lettre s’affichera ici.</p>
	{/if}
</div>
