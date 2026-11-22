<script lang="ts">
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
</svelte:head>

{#if page.url.pathname === resolve('/connexion')}
	<div class="flex min-h-dvh flex-col">{@render children()}</div>
{:else}
	<AppShell>
		{@render children()}
	</AppShell>
{/if}
