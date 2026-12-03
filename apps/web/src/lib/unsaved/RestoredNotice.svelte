<script lang="ts">
	type Props = {
		ondiscard: () => void;
		/** A form that starts empty has no saved version to go back to. */
		blank?: boolean;
		class?: string;
	};
	let { ondiscard, blank = false, class: className = '' }: Props = $props();
</script>

<p
	role="status"
	class={['flex flex-wrap items-baseline gap-x-3 gap-y-1 bg-postit px-4 py-2', className]}
>
	<span>Votre saisie non enregistrée a été gardée.</span>
	<button
		type="button"
		onclick={ondiscard}
		class="cursor-pointer text-sm font-bold text-ink underline underline-offset-4"
	>
		{blank ? 'Effacer la saisie' : 'Revenir à la version enregistrée'}
	</button>
</p>
