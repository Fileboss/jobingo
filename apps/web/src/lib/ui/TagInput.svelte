<script lang="ts">
	type Props = {
		/** The keywords. What is being typed is already its last one, so a save never loses it. */
		value: string[];
		label: string;
		placeholder?: string;
		/** What one bubble is, for its remove button: « le mot-clé », « le lieu »… */
		item?: string;
		class?: string;
	};
	let {
		value = $bindable(),
		label,
		placeholder = '',
		item = 'le mot-clé',
		class: extra
	}: Props = $props();

	/** The keyword being typed, not yet a bubble. */
	let draft = $state('');
	let field = $state<HTMLInputElement>();

	const clean = (text: string) => text.replace(/^[\s#"]+|[\s"]+$/g, '').replace(/\s+/g, ' ');
	const same = (a: string, b: string) => a.toLocaleLowerCase('fr') === b.toLocaleLowerCase('fr');

	let bubbles = $derived(clean(draft) ? value.slice(0, -1) : value);

	function withDraft(kept: string[], typed: string) {
		const word = clean(typed);
		return word ? [...kept, word] : kept;
	}

	function add(kept: string[], words: string[]) {
		const next = [...kept];
		for (const word of words.map(clean)) {
			if (word && !next.some((known) => same(known, word))) next.push(word);
		}
		return next;
	}

	function oninput(event: Event & { currentTarget: HTMLInputElement }) {
		// A comma closes a bubble, also in a pasted list.
		const parts = event.currentTarget.value.split(',');
		const rest = parts.pop() ?? '';
		const kept = add(bubbles, parts);
		draft = parts.length ? rest.trimStart() : rest;
		value = withDraft(kept, draft);
		if (parts.length) event.currentTarget.value = draft;
	}

	/** The draft becomes a bubble of its own, unless it repeats one. */
	function close() {
		if (!clean(draft)) return;
		const kept = add(bubbles, [draft]);
		draft = '';
		value = kept;
	}

	function onkeydown(event: KeyboardEvent) {
		if (event.key === 'Enter') {
			event.preventDefault();
			close();
		} else if (event.key === 'Backspace' && draft === '' && value.length) {
			// The last bubble comes back as text, to correct it.
			event.preventDefault();
			draft = value.at(-1) ?? '';
		}
	}

	function remove(index: number) {
		value = withDraft(
			bubbles.filter((_, i) => i !== index),
			draft
		);
		field?.focus();
	}
</script>

<!-- The field carries the label; each bubble's button names its keyword. -->
<div class={['flex flex-wrap items-center gap-1.5', extra]}>
	{#each bubbles as word, index (index)}
		<span
			class="inline-flex max-w-full min-w-0 items-center gap-1 rounded-full border border-ink/30 bg-paper py-0.5 pr-1 pl-2.5 text-sm leading-tight font-semibold wrap-anywhere text-ink"
		>
			{word}
			<button
				type="button"
				onclick={() => remove(index)}
				aria-label="Retirer {item} : {word}"
				class="grid size-4 cursor-pointer place-items-center rounded-full text-ink-soft hover:bg-ink hover:text-paper"
			>
				<svg viewBox="0 0 10 10" class="size-2" aria-hidden="true">
					<path d="M1 1l8 8M9 1l-8 8" stroke="currentColor" stroke-width="1.6" fill="none" />
				</svg>
			</button>
		</span>
	{/each}
	<input
		bind:this={field}
		value={draft}
		{oninput}
		{onkeydown}
		onblur={close}
		aria-label={label}
		placeholder={bubbles.length ? '' : placeholder}
		type="text"
		class="min-w-32 flex-1 border-0 border-b border-transparent bg-transparent p-0 font-medium text-ink placeholder:text-ink-soft hover:border-ink/40 focus:ring-0 focus-visible:border-ink focus-visible:shadow-[0_1px_0_0_var(--color-ink)]"
	/>
</div>
