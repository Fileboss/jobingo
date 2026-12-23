<script lang="ts">
	import type { HTMLTextareaAttributes } from 'svelte/elements';

	type Props = HTMLTextareaAttributes & {
		value: string;
		label: string;
		element?: HTMLTextAreaElement;
	};
	let {
		value = $bindable(),
		label,
		element = $bindable(),
		class: extra,
		...rest
	}: Props = $props();

	// The line height follows the text's size: the forms plugin fixes it at 24px, too short for
	// a larger text, whose field then scrolls.
	// One line of text that wraps instead of running out of its box: a long company name or
	// role stays readable, and stays inside its card.
	function onkeydown(event: KeyboardEvent) {
		if (event.key === 'Enter') event.preventDefault();
	}

	function oninput(event: Event & { currentTarget: HTMLTextAreaElement }) {
		// A pasted line break would split the field in the text format: it becomes a space.
		if (/[\r\n]/.test(event.currentTarget.value)) {
			value = event.currentTarget.value.replace(/\s*[\r\n]+\s*/g, ' ');
		}
	}
</script>

<textarea
	bind:this={element}
	bind:value
	{onkeydown}
	{oninput}
	aria-label={label}
	rows={1}
	class={[
		'field-sizing-content w-full max-w-full min-w-0 resize-none border-0 border-b border-transparent bg-transparent p-0 leading-normal font-medium wrap-anywhere text-ink placeholder:text-ink-soft hover:border-ink/40 focus:ring-0 focus-visible:border-ink focus-visible:shadow-[0_1px_0_0_var(--color-ink)]',
		extra
	]}
	{...rest}></textarea>
