import { expect, test, type Page } from '@playwright/test';
import type { components } from '#lib/api/schema.d.ts';
import { FakeCvApi, fictionalCv } from './cv/cv-api.fake.ts';
import { FakeIdentityApi, fictionalIdentity } from './identite/identity-api.fake.ts';

type ObjectivesView = components['schemas']['ObjectivesView'];

const go = (page: Page, screen: string) =>
	page.getByRole('navigation', { name: 'Navigation principale' }).getByRole('link', {
		name: screen,
		exact: true
	});
const notice = (page: Page) => page.getByText('Votre saisie non enregistrée a été gardée.');
const resume = (page: Page) => page.getByRole('textbox', { name: 'Résumé' });

async function open(page: Page) {
	const cv = new FakeCvApi();
	cv.store(fictionalCv);
	await cv.install(page);
	const identity = new FakeIdentityApi();
	await identity.install(page);
	const objectives: ObjectivesView = {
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
			criteria: [{ label: 'Mission', description: '', weight: 1 }],
			preferences: ''
		},
		updated_at: null,
		offers: []
	};
	await page.route('**/api/objectives', (route) => route.fulfill({ json: objectives }));
	await page.route('**/api/offers*', (route) => route.fulfill({ json: [] }));
	await page.route('**/api/offers/stale', (route) => route.fulfill({ json: { count: 0 } }));
	await page.goto('/cv');
	await expect(resume(page)).toHaveValue(/huit ans/);
	return { cv, identity };
}

test('unsaved input stays as it was when the user changes screens', async ({ page }) => {
	await open(page);
	await resume(page).fill('Un résumé pas encore enregistré.');
	await go(page, 'Identité').click();
	await page.getByLabel('Nom complet').fill(fictionalIdentity.name);
	await go(page, 'Objectifs').click();
	await page.getByLabel('Lieux', { exact: true }).fill('Nantes');
	await go(page, 'Offres').click();
	await page.getByRole('textbox', { name: 'Texte des offres' }).fill('Une annonce collée.');

	await go(page, 'Mon CV').click();
	await expect(resume(page)).toHaveValue('Un résumé pas encore enregistré.');
	await expect(notice(page)).toBeVisible();
	await expect(page.getByText('Modifications non enregistrées')).toBeVisible();
	await go(page, 'Identité').click();
	await expect(page.getByLabel('Nom complet')).toHaveValue(fictionalIdentity.name);
	await go(page, 'Objectifs').click();
	// What was being typed comes back as a bubble.
	await expect(page.getByRole('button', { name: 'Retirer le lieu : Nantes' })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Enregistrer' })).toBeEnabled();
	await go(page, 'Offres').click();
	await expect(page.getByRole('textbox', { name: 'Texte des offres' })).toHaveValue(
		'Une annonce collée.'
	);
});

test('the text mode comes back in the text mode', async ({ page }) => {
	await open(page);
	await page.getByRole('button', { name: 'Texte', exact: true }).click();
	const text = page.getByRole('textbox', { name: 'Texte du CV' });
	await text.fill('## Résumé\n\nÉcrit en texte, non enregistré.\n');
	await go(page, 'Identité').click();
	await go(page, 'Mon CV').click();
	await expect(text).toHaveValue('## Résumé\n\nÉcrit en texte, non enregistré.\n');
});

test('the user can go back to the saved version, and then nothing is kept', async ({ page }) => {
	await open(page);
	await go(page, 'Objectifs').click();
	await page.getByLabel('Lieux', { exact: true }).fill('Nantes');
	await go(page, 'Offres').click();
	await go(page, 'Objectifs').click();

	await page.getByRole('button', { name: 'Revenir à la version enregistrée' }).click();
	await expect(page.getByLabel('Lieux', { exact: true })).toHaveValue('');
	await expect(notice(page)).toBeHidden();
	await go(page, 'Offres').click();
	await go(page, 'Objectifs').click();
	await expect(page.getByLabel('Lieux', { exact: true })).toHaveValue('');
	await expect(notice(page)).toBeHidden();
});

test('saved input is not brought back as unsaved', async ({ page }) => {
	const { identity } = await open(page);
	await go(page, 'Identité').click();
	await page.getByLabel('Nom complet').fill(fictionalIdentity.name);
	await page.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect(page.getByText('Identité enregistrée')).toBeVisible();
	expect(identity.identity.name).toBe(fictionalIdentity.name);

	await go(page, 'Mon CV').click();
	await go(page, 'Identité').click();
	await expect(page.getByLabel('Nom complet')).toHaveValue(fictionalIdentity.name);
	await expect(notice(page)).toBeHidden();
});

test('a kept CV saved over a change made elsewhere meets the conflict screen', async ({ page }) => {
	const { cv } = await open(page);
	await resume(page).fill('Ma saisie.');
	await go(page, 'Identité').click();
	cv.store(fictionalCv.replace('huit ans', 'neuf ans'));
	await go(page, 'Mon CV').click();

	await expect(resume(page)).toHaveValue('Ma saisie.');
	await page.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	await expect(page.getByRole('alert')).toContainText('modifié ailleurs');
	expect(cv.document.text).toContain('neuf ans');
});

test('logging out forgets what was typed', async ({ page }) => {
	await open(page);
	await page.route('**/api/session', (route) =>
		route.request().method() === 'DELETE'
			? route.fulfill({ status: 204 })
			: route.fulfill({
					json: { id: 1, username: 'alex', mail_enabled: true, observability: true }
				})
	);
	await go(page, 'Identité').click();
	await page.getByLabel('Nom complet').fill(fictionalIdentity.name);
	await page.getByRole('button', { name: 'Se déconnecter' }).click();

	await page.getByLabel('Identifiant').fill('alex');
	await page.getByLabel('Mot de passe').fill('alex-moreau-demo');
	await page.getByRole('button', { name: 'Se connecter' }).click();
	await expect(resume(page)).toHaveValue(/huit ans/);
	await go(page, 'Identité').click();
	await expect(page.getByLabel('Nom complet')).toHaveValue('');
	await expect(notice(page)).toBeHidden();
});
