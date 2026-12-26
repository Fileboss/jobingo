<script lang="ts">
	// The "Classeur" fonts, bundled: the same letters on every system, with no request outside.
	import '@fontsource-variable/ysabeau/wght.css';
	import '@fontsource-variable/jetbrains-mono/wght.css';
	import ysabeauLatin from '@fontsource-variable/ysabeau/files/ysabeau-latin-wght-normal.woff2?url';
	import './layout.css';
	import favicon from '#lib/assets/favicon.svg';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import AppShell from '#lib/ui/AppShell.svelte';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
	<link rel="preload" as="font" type="font/woff2" href={ysabeauLatin} crossorigin="anonymous" />
</svelte:head>

{#if page.url.pathname === resolve('/connexion')}
	<div class="flex min-h-dvh flex-col">{@render children()}</div>
{:else}
	<AppShell>
		{@render children()}
	</AppShell>
{/if}
