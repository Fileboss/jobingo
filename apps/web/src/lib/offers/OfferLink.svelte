<script lang="ts">
	type Props = {
		/** Checked by the server: an http or https address, or nothing. */
		url: string | null | undefined;
		/** What the link is about, for a screen reader going through a table. */
		title: string;
		label?: string;
		class?: string;
	};
	let { url, title, label = 'Voir l’annonce', class: extra }: Props = $props();
</script>

{#if url}
	<!-- eslint-disable svelte/no-navigation-without-resolve -- an external page -->
	<a
		href={url}
		target="_blank"
		rel="noopener noreferrer"
		aria-label="Voir l’annonce d’origine : {title} (nouvel onglet)"
		class={['font-bold whitespace-nowrap text-ink', extra]}
		>{label} <span aria-hidden="true">↗</span></a
	>
	<!-- eslint-enable svelte/no-navigation-without-resolve -->
{/if}
