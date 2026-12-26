<script lang="ts">
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { api, returnPath } from '#lib/api/client.ts';
	import BristolCard from '#lib/ui/BristolCard.svelte';
	import Button from '#lib/ui/Button.svelte';
	import { loggedInAs } from '#lib/unsaved/unsaved.svelte.ts';

	let username = $state('');
	let password = $state('');
	let busy = $state(false);
	let refusal = $state('');

	async function onsubmit(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		refusal = '';
		try {
			const { data, error } = await api.POST('/api/session', { body: { username, password } });
			if (data) {
				// Back after an expired session: the same account finds what it had typed.
				loggedInAs(username.trim());
				// Logged in: a return the router refuses still lands somewhere, not on an error.
				// eslint-disable-next-line svelte/no-navigation-without-resolve -- returnPath keeps to this app's paths
				await goto(returnPath(page.url.searchParams.get('suite')), { replaceState: true }).catch(
					() => goto(resolve('/cv'), { replaceState: true })
				);
				return;
			}
			refusal =
				error && 'message' in error
					? error.message
					: 'La connexion a échoué. Réessayez dans un instant.';
		} catch {
			refusal = 'Le serveur ne répond pas. Vérifiez votre connexion à Internet, puis réessayez.';
		} finally {
			busy = false;
		}
		password = '';
	}
</script>

<svelte:head>
	<title>Connexion | Jobingo</title>
</svelte:head>

<main class="flex flex-1 items-center justify-center px-4 py-12">
	<div class="w-full max-w-md">
		<h1 class="mb-8 text-center text-5xl font-extrabold text-ink">Jobingo</h1>
		<BristolCard title="Connexion" colour="blue">
			<form class="flex flex-col gap-5" {onsubmit}>
				<label class="flex flex-col gap-1 font-bold text-ink">
					Identifiant
					<input
						bind:value={username}
						name="username"
						autocomplete="username"
						autocapitalize="none"
						spellcheck="false"
						required
						class="rounded-sm border-0 border-b-2 border-ink/30 bg-white/70 px-3 py-2 font-medium text-ink-deep focus:border-ink focus:ring-0"
					/>
				</label>
				<label class="flex flex-col gap-1 font-bold text-ink">
					Mot de passe
					<input
						bind:value={password}
						name="password"
						type="password"
						autocomplete="current-password"
						required
						class="rounded-sm border-0 border-b-2 border-ink/30 bg-white/70 px-3 py-2 font-medium text-ink-deep focus:border-ink focus:ring-0"
					/>
				</label>
				{#if refusal}
					<p role="alert" class="font-bold text-alert">{refusal}</p>
				{/if}
				<Button type="submit" disabled={busy} class="self-start">
					{busy ? 'Connexion…' : 'Se connecter'}
				</Button>
			</form>
		</BristolCard>
		<p class="mt-5 text-center text-ink-soft">
			Pas encore de compte, ou mot de passe oublié ? Demandez à la personne qui vous a invité.
		</p>
	</div>
</main>
