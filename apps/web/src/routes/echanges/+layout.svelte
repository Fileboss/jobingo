<script lang="ts">
	import { resolve } from '$app/paths';
	import { account } from '#lib/account/account.svelte.ts';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();
</script>

{#if account.mailEnabled === false}
	<div class="flex-1 px-3 pt-2 pb-12 sm:px-6">
		<div class="mx-auto max-w-232">
			<h1 class="mb-5 text-5xl leading-tight font-extrabold text-ink">Échanges</h1>
			<div class="bg-paper px-5 py-8">
				<p class="text-xl font-extrabold text-ink">La messagerie est désactivée ici.</p>
				<p class="mt-1">
					Jobingo ne lit pas vos mails et n’envoie rien sur ce serveur. Téléchargez le CV adapté et
					la lettre depuis
					<a href={resolve('/candidatures')} class="font-bold text-ink">vos candidatures</a>, puis
					envoyez-les depuis votre propre messagerie.
				</p>
			</div>
		</div>
	</div>
{:else}
	{@render children()}
{/if}
