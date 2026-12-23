import { expect, test, type Page } from '@playwright/test';
import { FakeOffersApi, offer, score } from './offers-api.fake.ts';

async function open(page: Page, path: string, api = new FakeOffersApi()) {
	await api.install(page);
	await page.goto(path);
	return api;
}

test('pasted text becomes offers in the list', async ({ page }) => {
	const api = await open(page, '/offres');
	await expect(
		page.getByRole('link', { name: 'Ingénieur backend senior', exact: true })
	).toBeVisible();
	await expect(page.getByRole('link', { name: 'Offres' })).toHaveAttribute('aria-current', 'page');

	await page.getByLabel('Texte des offres').fill('Nouvelles offres pour vous : …');
	await page.getByRole('button', { name: 'Extraire les offres' }).click();

	await expect(page.getByText('2 offres ajoutées.')).toBeVisible();
	await expect(page.getByRole('cell', { name: 'Développeur Python', exact: true })).toBeVisible();
	await expect(page.getByLabel('Texte des offres')).toHaveValue('');
	expect(api.texts).toEqual(['Nouvelles offres pour vous : …']);
	await expect(page.getByText('60 k€ – 70 k€').first()).toBeVisible();
});

test('a known offer is said to be completed', async ({ page }) => {
	const api = new FakeOffersApi();
	api.intakeAnswer = 'merged';
	await open(page, '/offres', api);
	await page.getByLabel('Texte des offres').fill('Ingénieur backend senior — Stratus');
	await page.getByRole('button', { name: 'Extraire les offres' }).click();
	await expect(page.getByText('1 déjà connue, complétée.')).toBeVisible();
});

test('a text without offer says so and keeps the text', async ({ page }) => {
	const api = new FakeOffersApi();
	api.intakeAnswer = 'none';
	await open(page, '/offres', api);
	await page.getByLabel('Texte des offres').fill('Bonjour');
	await page.getByRole('button', { name: 'Extraire les offres' }).click();
	await expect(page.getByRole('alert')).toContainText('Aucune offre');
	await expect(page.getByLabel('Texte des offres')).toHaveValue('Bonjour');
});

test('an offer shows its details and its call, and adapts no CV', async ({ page }) => {
	await open(page, '/offres/1');
	await expect(page.getByRole('heading', { name: 'Ingénieur backend senior' })).toBeVisible();
	await expect(page.getByRole('link', { name: 'l’appel #12' })).toHaveAttribute(
		'href',
		'/suivi/appels/12'
	);
	await expect(page.getByRole('link', { name: 'Voir l’annonce d’origine' })).toHaveAttribute(
		'rel',
		'noopener noreferrer'
	);

	// An adapted CV belongs to an application: it is made from there.
	await expect(page.getByRole('button', { name: 'Adapter mon CV' })).toHaveCount(0);
	await expect(page.getByText('Le CV adapté se fait depuis la candidature')).toBeVisible();
});

test('an unknown offer says so', async ({ page }) => {
	await open(page, '/offres/99');
	await expect(page.getByText('Cette offre n’existe pas.')).toBeVisible();
});

for (const path of ['/offres', '/offres/1']) {
	test(`${path} fits a phone, with no horizontal scroll`, async ({ page }) => {
		await page.setViewportSize({ width: 390, height: 800 });
		await open(page, path);
		await expect(page.getByText('Ingénieur backend senior').first()).toBeVisible();
		const width = await page.evaluate(() => document.documentElement.scrollWidth);
		expect(width).toBeLessThanOrEqual(390);
	});
}

test('every offer is in one table, sorted by score, with its status', async ({ page }) => {
	const api = await open(page, '/offres');
	await page.getByLabel('Texte des offres').fill('Des offres');
	await page.getByRole('button', { name: 'Extraire les offres' }).click();
	await expect(page.getByText('2 offres ajoutées.')).toBeVisible();

	const titles = page.locator('tbody tr td:nth-child(3) a');
	await expect(titles).toHaveText([
		'Développeur Python',
		'Ingénieur backend senior',
		'Ingénieur plateforme',
		'Développeur Java'
	]);
	const statuses = page.locator('tbody tr td:nth-child(2)');
	await expect(statuses.last()).toHaveText('Filtrée');
	await expect(statuses.first()).toHaveText('À examiner');
	await expect(page.getByRole('button', { name: 'Écartées' })).toHaveCount(0);
	expect(api.texts).toHaveLength(1);
});

test('an offer applied to links to its application', async ({ page }) => {
	const api = new FakeOffersApi();
	api.offers[0] = { ...api.offers[0], application_id: 5 };
	await open(page, '/offres', api);
	await expect(page.getByRole('link', { name: 'Candidature →' })).toHaveAttribute(
		'href',
		'/candidatures/5'
	);
});

test('a letter is composed from an offer, whose application is created first', async ({ page }) => {
	await open(page, '/offres/1');
	const calls: string[] = [];
	await page.route(/\/api\/offers\/1\/application$/, (route) => {
		calls.push('application');
		return route.fulfill({ status: 201, json: { id: 7 } });
	});
	await page.route(/\/api\/applications\/7\/letters\/empty$/, (route) => {
		calls.push('letter');
		return route.fulfill({ status: 201, json: { id: 9 } });
	});
	await expect(page.getByRole('link', { name: 'Gérer mes blocs' })).toHaveAttribute(
		'href',
		'/blocs'
	);
	await page.getByRole('button', { name: 'Composer une lettre' }).click();
	await expect(page).toHaveURL(/\/lettres\/9$/);
	expect(calls).toEqual(['application', 'letter']);
});

test('stale scores are counted and scored again on request', async ({ page }) => {
	const api = new FakeOffersApi();
	api.stale = 2;
	await open(page, '/offres', api);
	await expect(page.getByText('2 offres à noter')).toBeVisible();
	await page.getByRole('button', { name: 'Noter maintenant' }).click();
	await expect(page.getByText('à noter')).toHaveCount(0);
	expect(api.rescoreRequests).toBe(1);
});

test('an offer shows how its score was computed, and the user decides', async ({ page }) => {
	const api = await open(page, '/offres/1');
	await expect(page.getByText('78/100')).toBeVisible();
	await expect(page.getByText('Kubernetes peu pratiqué')).toBeVisible();
	await expect(page.getByRole('link', { name: 'Voir l’appel #21' })).toBeVisible();

	await page.getByRole('button', { name: 'Retenir' }).click();
	await expect(page.getByText('Retenue par vous.')).toBeVisible();
	await page.getByRole('button', { name: 'Annuler' }).click();
	await expect(page.getByRole('button', { name: 'Retenir' })).toBeVisible();
	expect(api.decisions).toEqual(['shortlisted', null]);

	await page.getByRole('button', { name: 'Noter à nouveau' }).click();
	await expect(page.getByText('64/100')).toBeVisible();
	expect(api.scoreRequests).toBe(1);
});

test('a filtered offer says which filter, with no call', async ({ page }) => {
	await open(page, '/offres/4');
	await expect(page.getByText('Écartée par vos filtres, sans appel au modèle.')).toBeVisible();
	await expect(page.getByText('contrat non retenu : CDD')).toBeVisible();
});

test('the table sorts by a header, searches and filters, and keeps it in the address', async ({
	page
}) => {
	const api = new FakeOffersApi();
	api.offers = [
		offer(1, 'Ingénieur backend senior', { company_name: 'Stratus' }),
		offer(2, 'Data engineer', {
			company_name: 'Plume Énergie',
			contract: 'CDD',
			current_score: score(2, 78, { salary_score: 80 })
		}),
		offer(3, 'Développeur Python', {
			company_name: 'Agrimetrics',
			current_score: score(3, 91)
		})
	];
	await open(page, '/offres', api);
	const titles = page.locator('tbody tr td:nth-child(3) a');
	// Fit, then salary, then the company: Plume's salary breaks the tie at 78.
	await expect(titles).toHaveText([
		'Développeur Python',
		'Data engineer',
		'Ingénieur backend senior'
	]);

	const header = page.getByRole('columnheader', { name: 'Entreprise' });
	await header.getByRole('button').click();
	await expect(header).toHaveAttribute('aria-sort', 'ascending');
	await expect(titles).toHaveText([
		'Développeur Python',
		'Data engineer',
		'Ingénieur backend senior'
	]);
	await header.getByRole('button').click();
	await expect(titles).toHaveText([
		'Ingénieur backend senior',
		'Data engineer',
		'Développeur Python'
	]);
	await expect(page).toHaveURL(/tri=entreprise&sens=desc/);
	await header.getByRole('button').click();
	await expect(header).toHaveAttribute('aria-sort', 'none');

	await page.getByLabel('Rechercher').fill('energie');
	await expect(titles).toHaveText(['Data engineer']);
	await expect(page.getByText('1 offre sur 3')).toBeVisible();
	await page.getByLabel('Rechercher').fill('');

	await page.getByLabel('Contrat').selectOption('CDI');
	await expect(titles).toHaveText(['Développeur Python', 'Ingénieur backend senior']);
	await page.reload();
	await expect(titles).toHaveText(['Développeur Python', 'Ingénieur backend senior']);
	await page.getByRole('button', { name: 'Retirer le filtre : Contrat' }).click();
	await expect(titles).toHaveCount(3);
});

test('an offer is deleted from the table after a second click', async ({ page }) => {
	const api = new FakeOffersApi();
	api.offers.push(offer(7, 'Développeur Go', { company_name: 'Nimbus', application_id: 9 }));
	await open(page, '/offres', api);

	await page.getByRole('button', { name: 'Supprimer l’offre : Ingénieur backend senior' }).click();
	expect(api.deleted).toEqual([]);
	await page.getByRole('button', { name: 'Oui' }).click();

	await expect(
		page.getByRole('link', { name: 'Ingénieur backend senior', exact: true })
	).toHaveCount(0);
	await expect(page.getByRole('link', { name: 'Développeur Java', exact: true })).toBeVisible();
	expect(api.deleted).toEqual([1]);

	// One an application follows: the dialog lists what goes with it, and opens on « Annuler ».
	const trash = page.getByRole('button', { name: 'Supprimer l’offre : Développeur Go' });
	const dialog = page.getByRole('dialog', { name: 'Supprimer l’offre et sa candidature ?' });
	await trash.click();
	await expect(dialog.getByRole('listitem')).toContainText('Nimbus · Entretien');
	await expect(dialog.getByRole('listitem')).toContainText('2 CV adaptés, 1 lettre');
	await expect(dialog.getByRole('button', { name: 'Annuler' })).toBeFocused();
	await page.keyboard.press('Enter');
	await expect(dialog).toHaveCount(0);
	expect(api.deleted).toEqual([1]);

	await trash.click();
	await dialog.getByRole('button', { name: 'Supprimer l’offre et sa candidature' }).click();
	await expect(page.getByRole('link', { name: 'Développeur Go', exact: true })).toHaveCount(0);
	expect(api.deleted).toEqual([1, 7]);
});

test('the link given with a text is checked, sent, and shown on the offer', async ({ page }) => {
	const api = await open(page, '/offres');
	await page.getByLabel('Texte des offres').fill('Deux offres.');
	const link = page.getByLabel('Lien de l’annonce');
	await link.fill('agrimetrics.example/jobs');
	await page.getByRole('button', { name: 'Extraire les offres' }).click();
	await expect(link).toBeFocused();
	expect(api.texts).toEqual([]);

	await link.fill('https://agrimetrics.example/jobs');
	await page.getByRole('button', { name: 'Extraire les offres' }).click();
	await expect(page.getByText('le lien n’a été attaché à aucune')).toBeVisible();
	expect(api.urls).toEqual(['https://agrimetrics.example/jobs']);
	await expect(link).toHaveValue('');

	const original = page.getByRole('link', { name: /Voir l’annonce d’origine : Ingénieur backend/ });
	await expect(original).toHaveAttribute('href', 'https://stratus.example/jobs/12');
	await page.getByRole('link', { name: 'Ingénieur backend senior', exact: true }).click();
	await expect(original).toBeVisible();
});

test('a missed salary is corrected on the offer, and its score goes stale', async ({ page }) => {
	const api = new FakeOffersApi();
	api.offers[0] = { ...api.offers[0], salary_min: null, salary_max: null };
	await open(page, '/offres/1', api);
	await expect(page.getByText('Salaire —', { exact: true })).toBeVisible();

	await page.getByRole('button', { name: 'Corriger l’offre' }).click();
	const form = page.getByRole('form', { name: 'Corriger l’offre' });
	await form.getByLabel('Salaire minimum').fill('70000');
	await form.getByLabel('Salaire maximum').fill('60000');
	await expect(form.getByRole('alert')).toHaveText('Le salaire minimum dépasse le maximum.');
	await expect(form.getByLabel('Salaire maximum')).toHaveAttribute('aria-invalid', 'true');
	// The button stays: a click says what is wrong, and puts the keyboard on it.
	await form.getByLabel('Salaire minimum').focus();
	await form.getByRole('button', { name: 'Enregistrer la correction' }).click();
	await expect(form.getByLabel('Salaire maximum')).toBeFocused();
	expect(api.edits).toEqual([]);
	await form.getByLabel('Salaire maximum').fill('80000');
	await form.getByLabel('Lieux').fill('Lyon, Grenoble');
	await form.getByRole('button', { name: 'Enregistrer la correction' }).click();

	await expect(form).toHaveCount(0);
	await expect(page.getByText('70 k€ – 80 k€')).toBeVisible();
	await expect(page.getByText('Lyon, Grenoble')).toBeVisible();
	await expect(page.getByText('Note périmée')).toBeVisible();
	expect(api.edits).toEqual([
		expect.objectContaining({
			salary_min: 70000,
			salary_max: 80000,
			locations: ['Lyon', 'Grenoble']
		})
	]);
});

test('a monthly salary is entered as the offer states it', async ({ page }) => {
	const api = await open(page, '/offres/1');
	await page.getByRole('button', { name: 'Corriger l’offre' }).click();
	const form = page.getByRole('form', { name: 'Corriger l’offre' });
	await form.getByLabel('Ces montants sont').selectOption('mois');
	await form.getByLabel('Salaire minimum (€ brut par mois)').fill('1400');
	await form.getByLabel('Salaire maximum (€ brut par mois)').fill('1450');
	await form.getByRole('button', { name: 'Enregistrer' }).click();
	await expect(page.getByText('1 400 € – 1 450 € / mois')).toBeVisible();
	expect(api.edits[0]).toMatchObject({ salary_min: 1400, salary_max: 1450, salary_period: 'mois' });
});

test('an offer is deleted from its page', async ({ page }) => {
	const api = await open(page, '/offres/1');
	await page.getByRole('button', { name: 'Supprimer', exact: true }).click();
	await expect(page.getByText('C’est définitif.')).toBeVisible();
	await page.getByRole('button', { name: 'Supprimer', exact: true }).click();
	await expect(page).toHaveURL('/offres');
	expect(api.deleted).toEqual([1]);
});

test('a correction left unsaved reopens as it was, and a cancelled one does not', async ({
	page
}) => {
	await open(page, '/offres/1');
	await page.getByRole('button', { name: 'Corriger l’offre' }).click();
	const form = page.getByRole('form', { name: 'Corriger l’offre' });
	await form.getByLabel('Salaire minimum').fill('48000');

	await page.getByRole('link', { name: 'Offres', exact: true }).click();
	await expect(page).toHaveURL(/\/offres$/);
	await page.goBack();
	await expect(form.getByLabel('Salaire minimum')).toHaveValue('48000');
	await expect(form.getByText('Votre saisie non enregistrée a été gardée.')).toBeVisible();

	await form.getByRole('button', { name: 'Annuler' }).click();
	await expect(form).toHaveCount(0);
	await page.getByRole('link', { name: 'Offres', exact: true }).click();
	await expect(page).toHaveURL(/\/offres$/);
	await page.goBack();
	await expect(page.getByRole('button', { name: 'Corriger l’offre' })).toBeVisible();
	await expect(form).toHaveCount(0);
});

/** The file route, reading plain text as the server would, and refusing anything else. */
async function installFileRoute(page: Page) {
	await page.route('**/api/offers/file', async (route) => {
		const { data_base64 } = route.request().postDataJSON() as { data_base64: string };
		const text = Buffer.from(data_base64, 'base64').toString('utf-8');
		if (text.startsWith('{\\rtf'))
			return route.fulfill({
				status: 400,
				json: {
					message: 'Les fichiers RTF ne sont pas lus. Enregistrez l’annonce en .docx ou en PDF.'
				}
			});
		return route.fulfill({ json: { text: text.trim() } });
	});
}

test('an offer chosen as a file fills the field, to read before extracting', async ({ page }) => {
	await open(page, '/offres');
	await installFileRoute(page);
	const intakes: string[] = [];
	page.on('request', (request) => {
		if (request.url().endsWith('/api/offers/intake')) intakes.push(request.url());
	});
	const field = page.getByRole('textbox', { name: 'Texte des offres' });

	await page.getByLabel('Choisir un fichier d’annonce').setInputFiles([
		{ name: 'annonce.txt', mimeType: 'text/plain', buffer: Buffer.from('Data engineer — Plume\n') },
		{ name: 'autre.md', mimeType: 'text/markdown', buffer: Buffer.from('# Développeur Python\n') }
	]);
	await expect(field).toHaveValue('Data engineer — Plume\n\n---\n\n# Développeur Python');
	expect(intakes).toHaveLength(0);

	await page.getByLabel('Choisir un fichier d’annonce').setInputFiles({
		name: 'vieux.rtf',
		mimeType: 'application/rtf',
		buffer: Buffer.from('{\\rtf1 Bonjour}')
	});
	await expect(page.getByRole('alert')).toHaveText(
		'vieux.rtf : Les fichiers RTF ne sont pas lus. Enregistrez l’annonce en .docx ou en PDF.'
	);
	await expect(field).toHaveValue(/Développeur Python$/);
	await expect(page.getByText(/\.doc\s+expérimental/)).toBeVisible();
});

test('an offer dropped anywhere on the page fills the field', async ({ page }) => {
	await open(page, '/offres');
	await installFileRoute(page);
	// A dispatched event does not wait for the page, unlike a click.
	const field = page.getByRole('textbox', { name: 'Texte des offres' });
	await expect(field).toBeVisible();
	const drop = await page.evaluateHandle(() => {
		const transfer = new DataTransfer();
		transfer.items.add(new File(['Ingénieur plateforme — Voltéo'], 'annonce.txt'));
		return transfer;
	});
	await page.dispatchEvent('body', 'dragover', { dataTransfer: drop });
	await expect(page.getByText('Déposez le fichier : son texte s’affichera ici.')).toBeVisible();
	await page.dispatchEvent('body', 'drop', { dataTransfer: drop });
	await expect(field).toHaveValue('Ingénieur plateforme — Voltéo');
});
