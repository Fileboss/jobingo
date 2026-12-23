import { expect, test, type Page } from '@playwright/test';
import type { components } from '#lib/api/schema.d.ts';

type ObjectivesView = components['schemas']['ObjectivesView'];
type Objectives = components['schemas']['Objectives'];

const defaults: ObjectivesView = {
	objectives: {
		hard_filters: {
			contracts: [],
			remote: [],
			locations: [],
			radius_km: 30,
			salary_min_eur: null,
			excluded_keywords: [],
			excluded_companies: []
		},
		criteria: [
			{ label: 'Mission', description: 'ce que le poste fait faire', weight: 1 },
			{ label: 'Stack technique', description: 'les outils et langages', weight: 1 },
			{ label: 'Culture', description: 'l’équipe et ses pratiques', weight: 1 }
		],
		preferences: ''
	},
	updated_at: null,
	offers: [
		{
			offer_id: 1,
			title: 'Ingénieur backend senior',
			company_name: 'Stratus',
			passed: true,
			eliminated_by: [],
			unknown: []
		},
		{
			offer_id: 2,
			title: 'Ingénieur plateforme',
			company_name: 'Voltéo',
			passed: true,
			eliminated_by: [],
			unknown: []
		}
	]
};

async function open(page: Page) {
	const sent: Objectives[] = [];
	await page.route('**/api/objectives', async (route) => {
		if (route.request().method() === 'PUT') {
			const body = route.request().postDataJSON() as Objectives;
			sent.push(body);
			const minimum = body.hard_filters?.salary_min_eur ?? null;
			return route.fulfill({
				json: {
					objectives: body,
					updated_at: '2026-11-07T09:00:00Z',
					offers: defaults.offers.map((offer) =>
						offer.offer_id === 2 && minimum !== null
							? { ...offer, passed: false, eliminated_by: ['salaire sous 55 000 €'] }
							: offer
					)
				}
			});
		}
		return route.fulfill({ json: defaults });
	});
	await page.route('**/api/objectives/places?*', (route) => {
		const query = new URL(route.request().url()).searchParams;
		const wide = query.get('radius_km') !== '0';
		return route.fulfill({
			json: query.getAll('name').map((name) => ({
				name,
				towns: name === 'Toulouse' ? ['Toulouse (31)'] : [],
				whole_area: false,
				covers: name === 'Toulouse' && wide ? ['Colomiers', 'Blagnac'] : [],
				covered: name === 'Toulouse' && wide ? 232 : 0
			}))
		});
	});
	await page.goto('/objectifs');
	return sent;
}

test('saving the filters shows the offers they keep and drop', async ({ page }) => {
	const sent = await open(page);
	await expect(page.getByText('Jamais enregistrés : rien n’est filtré.')).toBeVisible();
	await expect(page.getByText('2 sur 2 passent.')).toBeVisible();
	const save = page.getByRole('button', { name: 'Enregistrer' });
	await expect(save).toBeDisabled();

	await page.getByRole('checkbox', { name: 'CDI' }).check();
	await page.getByLabel('Salaire minimum').fill('55000');
	await page.getByLabel('Lieux').fill('Lyon, Villeurbanne ,');
	await expect(page.getByText('Modifications non enregistrées.')).toBeVisible();
	await save.click();

	await expect(page.getByText('1 sur 2 passent.')).toBeVisible();
	await expect(page.getByText('salaire sous 55 000 €')).toBeVisible();
	expect(sent.at(-1)?.hard_filters).toMatchObject({
		contracts: ['CDI'],
		salary_min_eur: 55000,
		locations: ['Lyon', 'Villeurbanne']
	});
	await expect(save).toBeDisabled();
});

test('a place shows what it covers, and its radius is saved', async ({ page }) => {
	const sent = await open(page);
	await page.getByLabel('Lieux', { exact: true }).fill('Toulouse, Atlantide,');
	const covered = page.getByRole('list', { name: 'Lieux couverts' }).getByRole('listitem');
	await expect(covered).toHaveText([
		/Toulouse \(31\) : avec Colomiers, Blagnac et 230 autres\./,
		/Atlantide : lieu non reconnu/
	]);
	await page.getByLabel('Et autour').selectOption('0');
	await expect(covered.first()).toContainText('ce lieu seulement');
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	await expect
		.poll(() => sent.at(-1)?.hard_filters)
		.toMatchObject({
			locations: ['Toulouse', 'Atlantide'],
			radius_km: 0
		});
});

test('clearing the salary sends no minimum', async ({ page }) => {
	const sent = await open(page);
	await page.getByLabel('Salaire minimum').fill('55000');
	await page.getByLabel('Salaire minimum').fill('');
	await page.getByRole('checkbox', { name: 'CDD' }).check();
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	await expect.poll(() => sent.length).toBe(1);
	expect(sent[0].hard_filters?.salary_min_eur).toBeNull();
});

test('the screen fits a phone, with no horizontal scroll', async ({ page }) => {
	await page.setViewportSize({ width: 390, height: 800 });
	await open(page);
	await expect(page.getByText('Ingénieur backend senior')).toBeVisible();
	const width = await page.evaluate(() => document.documentElement.scrollWidth);
	expect(width).toBeLessThanOrEqual(390);
});

test('a minimum salary of 0 € is sent as such', async ({ page }) => {
	const sent = await open(page);
	await page.getByLabel('Salaire minimum').fill('0');
	await page.getByRole('button', { name: 'Enregistrer' }).click();
	await expect.poll(() => sent.length).toBe(1);
	expect(sent[0].hard_filters?.salary_min_eur).toBe(0);
});

test('the criteria start from a preset, then are the user’s own', async ({ page }) => {
	const sent = await open(page);
	await expect(page.getByRole('textbox', { name: 'Critère 2' })).toHaveValue('Stack technique');

	await page.getByLabel('Partir d’un modèle').selectOption({ label: 'Soin et social' });
	await expect(page.getByRole('textbox', { name: 'Critère 2' })).toHaveValue(
		'Conditions de travail'
	);
	await page.getByRole('button', { name: 'Retirer le critère : Formation' }).click();
	await page.getByRole('button', { name: 'Ajouter un critère' }).click();
	const save = page.getByRole('button', { name: 'Enregistrer' });
	await expect(page.getByText('Chaque critère a besoin d’un nom.')).toBeVisible();
	// The button stays: a click puts the keyboard on the criterion to name.
	await save.click();
	await expect(page.getByRole('textbox', { name: 'Critère 4' })).toBeFocused();
	await expect(page.getByRole('textbox', { name: 'Critère 4' })).toHaveAttribute(
		'aria-invalid',
		'true'
	);
	expect(sent).toEqual([]);
	await page.getByRole('textbox', { name: 'Critère 4' }).fill('Mission');
	await expect(page.getByText('Deux critères portent le même nom.')).toBeVisible();
	await page.getByRole('textbox', { name: 'Critère 4' }).fill('Trajet');
	await page.getByLabel('Poids : Trajet').fill('2.5');
	await save.click();

	await expect.poll(() => sent.length).toBe(1);
	expect(sent[0].criteria?.map((c) => [c.label, c.weight])).toEqual([
		['Mission', 2],
		['Conditions de travail', 2],
		['Équipe', 1],
		['Trajet', 2.5]
	]);
});

test('the parts of a criterion never overlap, at any width', async ({ page }) => {
	await open(page);
	await expect(page.getByRole('slider').first()).toBeVisible();
	// A wide font, as on a machine where the app's own font is missing.
	await page.addStyleTag({ content: '* { font-family: Verdana, sans-serif !important; }' });
	for (const width of [360, 640, 800, 1024, 1280, 1600]) {
		await page.setViewportSize({ width, height: 900 });
		const overlaps = await page
			.locator('ol > li')
			.first()
			.evaluate((row) => {
				const box = (el: Element) => el.getBoundingClientRect();
				const parts = [...row.querySelectorAll('input, button')].map((el) => ({
					name: el.getAttribute('aria-label') ?? (el as HTMLInputElement).placeholder,
					rect: box(el)
				}));
				const found: string[] = [];
				const outer = box(row);
				for (const [i, a] of parts.entries()) {
					if (a.rect.right > outer.right + 0.5) found.push(`${a.name} leaves its row`);
					for (const b of parts.slice(i + 1)) {
						const apart =
							a.rect.right <= b.rect.left + 0.5 ||
							b.rect.right <= a.rect.left + 0.5 ||
							a.rect.bottom <= b.rect.top + 0.5 ||
							b.rect.bottom <= a.rect.top + 0.5;
						if (!apart) found.push(`${a.name} over ${b.name}`);
					}
				}
				return found;
			});
		expect(overlaps, `at ${width}px`).toEqual([]);
	}
});
