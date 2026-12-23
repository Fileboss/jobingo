import { expect, test, type Page } from '@playwright/test';
import { installMe } from '../me-api.fake.ts';
import { FakeDraftsApi } from './drafts-api.fake.ts';

async function open(page: Page, path: string, api = new FakeDraftsApi()) {
	await api.install(page);
	await page.goto(path);
	return api;
}

test('the review leads back to its application, and to the call', async ({ page }) => {
	await open(page, '/adapter/7');
	await expect(page.getByRole('link', { name: '← La candidature' })).toHaveAttribute(
		'href',
		'/candidatures/5'
	);
	await expect(page.getByRole('link', { name: 'Voir l’appel #42' })).toHaveAttribute(
		'href',
		'/suivi/appels/42'
	);
});

test('the review shows what the model did and the user decides', async ({ page }) => {
	const api = await open(page, '/adapter/7');
	await expect(page.getByRole('heading', { name: 'Ingénieur data plateforme' })).toBeVisible();
	await expect(page.getByText('Reformulé par le modèle.')).toBeVisible();
	await expect(page.getByText('Reformulation refusée')).toBeVisible();
	await expect(page.getByText('Écarté par le modèle :')).toBeVisible();
	await expect.poll(() => api.pdfRequests).toBe(1);

	await page.getByRole('button', { name: 'Utiliser quand même' }).click();
	await expect
		.poll(() => api.choicesSent.at(-1)?.texts['nordlys-02'])
		.toBe('Réduction de 60 % du coût de l’entrepôt');
	await expect(page.getByText('adoptée par vous')).toBeVisible();

	await page.getByRole('checkbox', { name: /Colibri Conseil/ }).check();
	await expect.poll(() => api.choicesSent.at(-1)?.kept_ids).toContain('colibri');
	await expect(page.getByText('ajouté par vous')).toBeVisible();
	await expect.poll(() => api.pdfRequests).toBeGreaterThanOrEqual(3);
});

test('a line can be rewritten by hand', async ({ page }) => {
	const api = await open(page, '/adapter/7');
	await page.getByRole('button', { name: 'Modifier : Python' }).click();
	await page.getByLabel('Texte de la ligne').fill('Python 3.12');
	await page.getByRole('button', { name: 'Valider' }).click();

	await expect.poll(() => api.choicesSent.at(-1)?.texts['skill-python']).toBe('Python 3.12');
	await expect(page.getByText('Votre texte.')).toBeVisible();
});

test('without the preview no PDF is produced while editing, and a download still works', async ({
	page,
	context
}) => {
	await context.grantPermissions(['clipboard-read', 'clipboard-write']);
	await installMe(page);
	const api = await open(page, '/adapter/7');
	const panel = page.getByRole('complementary', { name: 'Aperçu du PDF' });
	await expect(panel).toBeVisible();
	await expect.poll(() => api.pdfRequests).toBe(1);

	await page.getByRole('checkbox', { name: 'Aperçu du PDF' }).uncheck();
	await expect(panel).toHaveCount(0);
	// The choice is the account's: it holds after a reload.
	await page.reload();
	await page.getByRole('checkbox', { name: /Colibri Conseil/ }).check();
	await expect.poll(() => api.choicesSent.at(-1)?.kept_ids).toContain('colibri');
	await expect(panel).toHaveCount(0);
	expect(api.pdfRequests).toBe(1);

	await page.getByRole('button', { name: 'Copier : Python' }).click();
	await expect(page.getByText('Copié', { exact: true })).toBeVisible();
	expect(await page.evaluate(() => navigator.clipboard.readText())).toBe('Python');

	const download = page.getByRole('button', { name: 'Télécharger le PDF' });
	api.pages = 2;
	await download.click();
	await expect(page.getByText('Le CV fait 2 pages')).toBeVisible();
	api.pages = 1;
	const [file] = await Promise.all([page.waitForEvent('download'), download.click()]);
	expect(file.suggestedFilename()).toBe('cv-alex-moreau.pdf');
});

test('an unknown draft says so', async ({ page }) => {
	await open(page, '/adapter/99');
	await expect(page.getByText('Ce CV adapté n’existe pas.')).toBeVisible();
});

for (const path of ['/adapter/7']) {
	test(`${path} fits a phone, with no horizontal scroll`, async ({ page }) => {
		await page.setViewportSize({ width: 390, height: 800 });
		await open(page, path);
		await expect(page.getByText('Ingénieur data plateforme').first()).toBeVisible();
		const width = await page.evaluate(() => document.documentElement.scrollWidth);
		expect(width).toBeLessThanOrEqual(390);
	});
}
