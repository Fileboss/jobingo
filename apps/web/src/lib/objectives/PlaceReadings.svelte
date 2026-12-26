<script lang="ts">
	import { api } from '#lib/api/client.ts';
	import type { components } from '#lib/api/schema.d.ts';

	type Reading = components['schemas']['PlaceReading'];
	/** How the server understands each place, and what it covers, before anything is saved. */
	let { places, radius }: { places: string[]; radius: number } = $props();

	let readings = $state.raw<Reading[]>([]);
	let key = $derived(JSON.stringify([places, radius]));

	$effect(() => {
		const [name, radius_km] = JSON.parse(key) as [string[], number];
		if (!name.length) {
			readings = [];
			return;
		}
		let current = true;
		const timer = setTimeout(async () => {
			try {
				const { data } = await api.GET('/api/objectives/places', {
					params: { query: { name, radius_km } }
				});
				if (current) readings = data ?? [];
			} catch {
				// A help, not a condition: the filter works without it.
				if (current) readings = [];
			}
		}, 300);
		return () => {
			current = false;
			clearTimeout(timer);
		};
	});

	function covered(reading: Reading): string {
		if (!reading.covered) return 'ce lieu seulement';
		const shown = reading.covers.join(', ');
		const others = reading.covered - reading.covers.length;
		return `avec ${shown}${others > 0 ? ` et ${others} autre${others > 1 ? 's' : ''}` : ''}`;
	}
</script>

{#if readings.length}
	<ul class="grid gap-0.5 text-sm" aria-label="Lieux couverts">
		{#each readings as reading (reading.name)}
			<li class="wrap-anywhere">
				{#if reading.towns.length || reading.whole_area}
					<span class="font-bold"
						>{reading.towns.length ? reading.towns.join(', ') : `${reading.name}, en entier`}</span
					>
					: {covered(reading)}.
					{#if reading.towns.length > 1}
						Précisez au besoin : « {reading.towns[0]} ».
					{/if}
				{:else}
					<span class="font-bold">{reading.name}</span> : lieu non reconnu, comparé par son nom.
				{/if}
			</li>
		{/each}
	</ul>
{/if}
