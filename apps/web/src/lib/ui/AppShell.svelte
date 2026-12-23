<script lang="ts">
	import { onMount, type Snippet } from 'svelte';
	import { resolve } from '$app/paths';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { account } from '#lib/account/account.svelte.ts';
	import { api } from '#lib/api/client.ts';
	import { forgetAll } from '#lib/unsaved/unsaved.svelte.ts';

	let { children }: { children: Snippet } = $props();

	const allScreens = [
		{ href: resolve('/cv'), label: 'Mon CV' },
		{ href: resolve('/blocs'), label: 'Blocs de lettre' },
		{ href: resolve('/identite'), label: 'Identité' },
		{ href: resolve('/objectifs'), label: 'Objectifs' },
		{ href: resolve('/offres'), label: 'Offres' },
		{ href: resolve('/candidatures'), label: 'Candidatures' },
		{ href: resolve('/echanges'), label: 'Échanges', mail: true },
		{ href: resolve('/suivi'), label: 'Suivi de l’IA', observability: true }
	];
	// Échanges only once the server says it reads mail, and Suivi de l'IA only once it says
	// this account sees it: never shown, then taken away.
	let screens = $derived(
		allScreens.filter(
			(s) =>
				(!('mail' in s) || account.mailEnabled === true) &&
				(!('observability' in s) || account.observability === true)
		)
	);

	onMount(() => {
		account.load();
	});

	async function logOut() {
		try {
			await api.DELETE('/api/session');
		} finally {
			account.clear();
			// Even if the server did not answer: the screen leaves the account's data.
			try {
				await goto(resolve('/connexion'), { replaceState: true });
			} finally {
				// Once the screen has gone, since leaving it keeps what it held.
				forgetAll();
			}
		}
	}
</script>

<div class="flex min-h-dvh flex-col">
	<a
		href="#contenu"
		class="sr-only rounded-sm bg-paper px-4 py-2 font-bold text-ink shadow-sm focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50"
	>
		Aller au contenu
	</a>
	<header class="flex flex-wrap items-baseline gap-x-8 gap-y-1 px-4 py-3.5 sm:px-6">
		<a href={resolve('/cv')} class="text-2xl font-extrabold text-ink no-underline">Jobingo</a>
		<nav aria-label="Navigation principale">
			<ul class="flex flex-wrap gap-x-5 gap-y-1">
				{#each screens as screen (screen.href)}
					<li>
						<a
							href={screen.href}
							aria-current={page.url.pathname === screen.href ||
							([
								resolve('/suivi'),
								resolve('/offres'),
								resolve('/candidatures'),
								resolve('/echanges')
							].includes(screen.href) &&
								page.url.pathname.startsWith(screen.href + '/'))
								? 'page'
								: undefined}
							class="font-bold text-ink underline-offset-4 aria-[current=page]:underline"
						>
							{screen.label}
						</a>
					</li>
				{/each}
			</ul>
		</nav>
		<p class="ml-auto flex items-baseline gap-3 text-ink-soft">
			{#if account.username}<span class="font-medium">{account.username}</span>{/if}
			<button
				type="button"
				onclick={logOut}
				class="cursor-pointer font-bold underline-offset-4 hover:text-ink hover:underline"
			>
				Se déconnecter
			</button>
		</p>
	</header>
	<!-- Focusable so that the skip link moves the keyboard here, with no mark of its own. -->
	<main id="contenu" tabindex="-1" class="flex min-w-0 flex-1 flex-col outline-none">
		{@render children()}
	</main>
</div>
