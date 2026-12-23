export type Piece = { text: string; added: boolean };

/** `after`, word by word, with what `before` did not have marked as added: enough for the
 * eye to find what a proposal changes. The words follow the longest common sequence. */
export function added(before: string, after: string): Piece[] {
	const a = before.split(/\s+/).filter(Boolean);
	// Each word keeps the space after it, so that the pieces join back into the text.
	const b = after.match(/\S+\s*/g) ?? [];
	const words = b.map((word) => word.trimEnd());
	const common = Array.from({ length: a.length + 1 }, () =>
		new Array<number>(b.length + 1).fill(0)
	);
	for (let i = a.length - 1; i >= 0; i--)
		for (let j = b.length - 1; j >= 0; j--)
			common[i][j] =
				a[i] === words[j] ? common[i + 1][j + 1] + 1 : Math.max(common[i + 1][j], common[i][j + 1]);

	const pieces: Piece[] = [];
	const push = (text: string, isAdded: boolean) => {
		const last = pieces.at(-1);
		if (last?.added === isAdded) last.text += text;
		else pieces.push({ text, added: isAdded });
	};
	let i = 0;
	for (let j = 0; j < b.length; j++) {
		while (i < a.length && a[i] !== words[j] && common[i + 1][j] >= common[i][j + 1]) i++;
		const same = i < a.length && a[i] === words[j];
		push(b[j], !same);
		if (same) i++;
	}
	return pieces;
}
