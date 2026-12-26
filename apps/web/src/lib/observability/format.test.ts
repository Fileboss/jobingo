import { describe, expect, it } from 'vitest';
import { formatDetail, formatMs } from './format.ts';

describe('an eval run’s detail', () => {
	it('reads a tally and a list as text, and says when they are empty', () => {
		expect(formatDetail({ 'interview -> recruiter_other': 1 })).toBe(
			'interview -> recruiter_other : 1'
		);
		expect(formatDetail(['fit-01', 'fit-04'])).toBe('fit-01, fit-04');
		expect(formatDetail([])).toBe('aucun');
		expect(formatDetail({})).toBe('aucune');
		expect(formatDetail('13/14')).toBe('13/14');
	});
});

describe('formatMs', () => {
	it('writes a duration the French way, through Intl', () => {
		const plain = (text: string) => text.replace(/\s/g, ' ');
		expect(formatMs(null)).toBe('—');
		expect(plain(formatMs(850))).toBe('850 ms');
		expect(plain(formatMs(1534))).toBe('1,5 s');
		expect(plain(formatMs(12_345))).toBe('12 s');
	});
});
