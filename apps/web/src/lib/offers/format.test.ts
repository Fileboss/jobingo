import { expect, test } from 'vitest';
import { salaryLabel, salarySortValue } from './format.ts';

const salary = (
	salary_min: number | null,
	salary_max: number | null,
	salary_period: 'an' | 'mois' = 'an'
) => ({ salary_min, salary_max, salary_period });
// Intl writes non-breaking spaces.
const label = (...args: Parameters<typeof salary>) =>
	salaryLabel(salary(...args)).replace(/[\u00a0\u202f]/g, ' ');

test('a salary reads as the offer states it, by the year or the month', () => {
	expect(label(55000, 62000)).toBe('55 k€ – 62 k€');
	expect(label(21600, null)).toBe('dès 21,6 k€');
	expect(label(1400, 1400, 'mois')).toBe('1 400 € / mois');
	expect(label(2100, 2300, 'mois')).toBe('2 100 € – 2 300 € / mois');
	expect(label(null, null)).toBe('—');
	// Compared over a year: 2 300 € a month is under 30 000 € a year.
	expect(salarySortValue(salary(2100, 2300, 'mois'))).toBe(27600);
	expect(salarySortValue(salary(30000, null))).toBe(30000);
});
