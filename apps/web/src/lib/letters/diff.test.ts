import { expect, test } from 'vitest';
import { added } from './diff.ts';

test('only the new words are marked, and the pieces join back into the text', () => {
	const after = 'Je suis prête à rejoindre votre équipe dès mai.';
	const pieces = added('Je suis prête dès mai.', after);
	expect(pieces.filter((p) => p.added).map((p) => p.text.trim())).toEqual([
		'à rejoindre votre équipe'
	]);
	expect(pieces.map((p) => p.text).join('')).toBe(after);
	expect(added('Tout autre', 'chose ici')).toEqual([{ text: 'chose ici', added: true }]);
	expect(added('Pareil.', 'Pareil.')).toEqual([{ text: 'Pareil.', added: false }]);
});
