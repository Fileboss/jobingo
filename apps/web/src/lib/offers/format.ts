import type { components } from '#lib/api/schema.d.ts';

export type Offer = components['schemas']['Offer'];
export type ScoredOffer = components['schemas']['ScoredOffer'];
export type OfferScore = components['schemas']['OfferScore'];

type Salary = {
	salary_min: number | null;
	salary_max: number | null;
	/** Null for an application without an offer. */
	salary_period: Offer['salary_period'] | null;
};

const number = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 });

/** The salary as the offer states it: thousands of euros a year, or euros a month. A dash
 * when it states none. */
export function salaryLabel(offer: Salary): string {
	const { salary_min: low, salary_max: high, salary_period: period } = offer;
	const amount = (euros: number) =>
		period === 'mois' ? `${number.format(euros)} €` : `${number.format(euros / 1000)} k€`;
	const each = period === 'mois' ? ' / mois' : '';
	if (low != null && high != null && low !== high) return `${amount(low)} – ${amount(high)}${each}`;
	if (low != null) return (high == null ? `dès ${amount(low)}` : amount(low)) + each;
	if (high != null) return `jusqu’à ${amount(high)}${each}`;
	return '—';
}

export const remoteLabels: Record<string, string> = {
	remote: 'Télétravail complet',
	hybride: 'Hybride',
	'sur site': 'Sur site',
	'': '—'
};

/** Where an offer stands: the user's decision first, then what scoring found. */
export function standing(
	offer: ScoredOffer
): 'applied' | 'shortlisted' | 'dismissed' | 'filtered' | 'open' {
	if (offer.application_id) return 'applied';
	if (offer.decision) return offer.decision;
	if (offer.state === 'filtered') return 'filtered';
	return 'open';
}

/** What the « Salaire » column sorts on: the top of the range, for a year, as the objectives read it. */
export function salarySortValue(offer: Salary): number | null {
	const top = offer.salary_max ?? offer.salary_min;
	return top != null && offer.salary_period === 'mois' ? top * 12 : top;
}
