import { expect, test, type Page } from '@playwright/test';
import { FakeCvApi, fictionalCv } from './cv-api.fake.ts';

const textMode = (page: Page) => page.getByRole('button', { name: 'Texte', exact: true });
const formMode = (page: Page) => page.getByRole('button', { name: 'Fiches', exact: true });
const textEditor = (page: Page) => page.getByRole('textbox', { name: 'Texte du CV' });
const resume = (page: Page) => page.getByRole('textbox', { name: 'Résumé' });
const save = (page: Page) => page.getByRole('button', { name: 'Enregistrer', exact: true });

async function open(page: Page, stored: string | null = fictionalCv) {
	const api = new FakeCvApi();
	if (stored) api.store(stored);
	await api.install(page);
	await page.goto('/cv');
	return api;
}

test('the home leads to the CV, with no CSP violation', async ({ page }) => {
	const errors: string[] = [];
	page.on('console', (message) => {
		if (message.type() === 'error') errors.push(message.text());
	});
	await new FakeCvApi().install(page);

	await page.goto('/');

	await expect(page).toHaveURL(/\/cv$/);
	await expect(page.getByRole('heading', { level: 1, name: 'Mon CV' })).toBeVisible();
	await expect(page.getByRole('link', { name: 'Mon CV' })).toHaveAttribute('aria-current', 'page');
	expect(errors).toEqual([]);
});

test('a new account sees an inviting empty state, then can write', async ({ page }) => {
	await open(page, null);

	await expect(page.getByRole('heading', { name: 'Un classeur neuf' })).toBeVisible();
	await expect(save(page)).toBeHidden();

	await page.getByRole('button', { name: 'Remplir les fiches' }).click();
	await expect(resume(page)).toBeVisible();
	await expect(save(page)).toBeDisabled();
});

test('the tabs of the empty binder never overlap, even in a wide font', async ({ page }) => {
	await page.setViewportSize({ width: 1280, height: 900 });
	await open(page, null);
	await expect(page.getByRole('heading', { name: 'Un classeur neuf' })).toBeVisible();
	// A font far wider than the app's, as on a machine that falls back to another one.
	await page.addStyleTag({
		content: '* { font-family: Verdana, sans-serif !important; letter-spacing: 0.08em; }'
	});

	const tabs = await page
		.locator('[data-divider]')
		.evaluateAll((items) =>
			items.map((item) => item.getBoundingClientRect()).map(({ left, right }) => ({ left, right }))
		);
	expect(tabs).toHaveLength(6);
	for (let index = 1; index < tabs.length; index++) {
		expect(tabs[index].left, `tab ${index + 1}`).toBeGreaterThanOrEqual(tabs[index - 1].right);
	}
});

test('the page says so when the API is down, and offers a retry', async ({ page }) => {
	const api = new FakeCvApi();
	api.failing = true;
	await api.install(page);

	await page.goto('/cv');
	await expect(page.getByRole('alert')).toContainText('Le serveur ne répond pas');

	api.failing = false;
	await page.getByRole('button', { name: 'Réessayer' }).click();
	await expect(page.getByRole('heading', { name: 'Un classeur neuf' })).toBeVisible();
});

test('typing in the form then saving survives a reload', async ({ page }) => {
	await open(page);

	await resume(page).fill('Ingénieure données, dix ans de métier.');
	await expect(page.getByText('Modifications non enregistrées')).toBeVisible();
	await save(page).click();

	await expect(page.getByText(/Version 2, enregistrée/)).toBeVisible();
	await page.reload();
	await expect(resume(page)).toHaveValue('Ingénieure données, dix ans de métier.');
});

test('a CV waiting for its ids can be saved with no edit', async ({ page }) => {
	const api = new FakeCvApi();
	api.store(fictionalCv);
	api.document = { ...api.document, needs_save: true };
	await api.install(page);
	await page.goto('/cv');

	await expect(page.getByText('attend un enregistrement')).toBeVisible();
	await save(page).click();

	await expect(page.getByText(/Version 2, enregistrée/)).toBeVisible();
});

test('typing in the text mode then saving survives a reload', async ({ page }) => {
	await open(page);
	await textMode(page).click();

	await textEditor(page).fill('## Résumé\n\nÉcrit en texte.\n');
	await save(page).click();
	await expect(page.getByText(/Version 2, enregistrée/)).toBeVisible();

	await page.reload();
	await expect(resume(page)).toHaveValue('Écrit en texte.');
});

test('switching modes keeps unsaved input, both ways', async ({ page }) => {
	await open(page);

	await resume(page).fill('Saisie du formulaire, non enregistrée.');
	await textMode(page).click();
	await expect(textEditor(page)).toHaveValue(/Saisie du formulaire, non enregistrée\./);
	await expect(page.getByText('Modifications non enregistrées')).toBeVisible();

	await textEditor(page).fill('## Résumé\n\nSaisie du texte, non enregistrée.\n');
	await formMode(page).click();
	await expect(resume(page)).toHaveValue('Saisie du texte, non enregistrée.');
	await expect(page.getByText('Modifications non enregistrées')).toBeVisible();
});

test('a failed switch keeps the mode and the input', async ({ page }) => {
	const api = await open(page);

	await resume(page).fill('Ne pas perdre ceci.');
	api.failing = true;
	await textMode(page).click();

	await expect(page.getByRole('alert')).toContainText('Votre saisie est intacte');
	await expect(resume(page)).toHaveValue('Ne pas perdre ceci.');
});

test('personal data is flagged without blocking the save', async ({ page }) => {
	await open(page);

	await resume(page).fill('Écrivez-moi : alex.moreau@example.fr');
	await expect(
		page.getByText('Adresse e-mail détectée : « alex.moreau@example.fr »')
	).toBeVisible();

	await save(page).click();
	await expect(page.getByText(/Version 2, enregistrée/)).toBeVisible();
});

test('a save over a change made elsewhere is explained, and overwrites only on request', async ({
	page
}) => {
	const api = await open(page);

	await resume(page).fill('Ma saisie.');
	api.store(fictionalCv.replace('huit ans', 'neuf ans'));
	await save(page).click();

	const alert = page.getByRole('alert');
	await expect(alert).toContainText('modifié ailleurs');
	await expect(alert).toContainText('version 2');
	await expect(resume(page)).toHaveValue('Ma saisie.');
	expect(api.document.version).toBe(2);

	await page.getByRole('button', { name: 'Remplacer par ma saisie' }).click();
	await expect(page.getByRole('alert')).toBeHidden();
	await expect(page.getByText(/Version 3, enregistrée/)).toBeVisible();
	expect(api.document.text).toContain('Ma saisie.');
});

test('in a conflict the user can drop their input for the stored version', async ({ page }) => {
	const api = await open(page);

	await resume(page).fill('Ma saisie.');
	api.store(fictionalCv.replace('huit ans', 'neuf ans'));
	await save(page).click();

	await page.getByRole('button', { name: 'Abandonner ma saisie' }).click();
	await expect(resume(page)).toHaveValue(/neuf ans/);
	await expect(page.getByRole('alert')).toBeHidden();
});

test('every ruled field keeps its text on the rules, a kept block in monospace too', async ({
	page
}) => {
	const api = new FakeCvApi();
	api.store(fictionalCv);
	api.document.fields.others = ['## Notes pour l’oral\n\n- Une réponse à garder.'];
	await api.install(page);
	await page.goto('/cv');
	await expect(page.getByRole('textbox', { name: 'Bloc conservé 1' })).toBeVisible();

	const heights = await page
		.locator('textarea.ruled')
		.evaluateAll((areas) => areas.map((area) => getComputedStyle(area).lineHeight));
	expect(heights.length).toBeGreaterThan(3);
	expect(new Set(heights)).toEqual(new Set(['32px']));
});

test('letter blocks are named, edited, ordered and deleted beside the CV', async ({ page }) => {
	const api = await open(page);
	const forms = page.locator('#blocs-lettre form');
	const add = async (name: string, text: string) => {
		await page.getByRole('button', { name: 'Ajouter un bloc' }).click();
		await forms.last().getByLabel('Nom du bloc').fill(name);
		await forms.last().getByLabel('Texte du bloc').fill(text);
		await forms.last().getByRole('button', { name: 'Enregistrer' }).click();
	};
	await add('Accroche', 'Écrivez-moi : alex@example.org');
	await expect(page.getByRole('alert')).toContainText('une adresse e-mail');
	await forms.last().getByLabel('Texte du bloc').fill('J’aime les tournages de nuit.');
	await forms.last().getByRole('button', { name: 'Enregistrer' }).click();
	await expect(page.getByRole('button', { name: 'Ajouter un bloc' })).toBeVisible();
	await add('Fin', 'Je serais heureux d’en parler.');
	await expect.poll(() => api.blocks.map((b) => b.name)).toEqual(['Accroche', 'Fin']);

	await page.getByRole('button', { name: 'Monter : Fin' }).click();
	await expect.poll(() => api.blocks.map((b) => b.name)).toEqual(['Fin', 'Accroche']);
	await page.getByRole('button', { name: 'Supprimer : Accroche' }).click();
	await page.getByRole('button', { name: 'Oui' }).click();
	await expect(forms).toHaveCount(1);
	expect(api.blocks.map((b) => b.name)).toEqual(['Fin']);
	// The CV's own save is untouched by the blocks'.
	await expect(save(page)).toBeDisabled();
});

test('keywords are bubbles: a comma closes one, and one may hold several words', async ({
	page
}) => {
	await open(page);
	const sent: string[][] = [];
	page.on('request', (request) => {
		if (request.method() === 'PUT' && request.url().endsWith('/api/cv/fr'))
			sent.push(request.postDataJSON().draft.fields.experiences[0].tags);
	});
	const keywords = page.getByRole('textbox', { name: /^Mots-clés de/ });

	await keywords.pressSequentially('Gestion de projet, Agile,');
	await expect(
		page.getByRole('button', { name: 'Retirer le mot-clé : Gestion de projet' })
	).toBeVisible();
	await expect(page.getByRole('button', { name: 'Retirer le mot-clé : Agile' })).toBeVisible();
	await expect(keywords).toHaveValue('');

	// Backspace in an empty field brings the last bubble back, to correct it.
	await keywords.press('Backspace');
	await expect(keywords).toHaveValue('Agile');
	await keywords.fill('');
	await keywords.pressSequentially('Scrum');
	await page.getByRole('button', { name: 'Retirer le mot-clé : Gestion de projet' }).click();

	// What is still being typed is saved too.
	await keywords.pressSequentially(', Conduite du changement');
	await save(page).click();
	await expect.poll(() => sent.at(-1)).toEqual(['Scrum', 'Conduite du changement']);
});

test('no field of the form scrolls, with a short name or one that wraps', async ({ page }) => {
	const api = new FakeCvApi();
	api.store(
		fictionalCv.replace(
			'## Compétences',
			'### Studio Plume et les Images du Nord — Productrice — 2020 – 2021\n\n- Un film\n\n## Compétences'
		)
	);
	await api.install(page);
	await page.goto('/cv');
	await expect(page.getByRole('textbox', { name: 'Entreprise' })).toHaveCount(2);
	const scrolling = await page.evaluate(async () => {
		await document.fonts.ready;
		return [...document.querySelectorAll('main textarea')]
			.filter((field) => field.scrollHeight > field.clientHeight)
			.map((field) => `${field.ariaLabel}: ${field.scrollHeight} > ${field.clientHeight}`);
	});
	expect(scrolling).toEqual([]);
});

test('long texts wrap inside their cards, on a phone and on a wide screen', async ({ page }) => {
	const api = new FakeCvApi();
	api.store(fictionalCv);
	const fields = api.document.fields;
	fields.resume =
		'Mon site : https://exemple.fr/un/chemin/tres/long/sans/aucune/espace/' + 'a'.repeat(60);
	fields.experiences[0] = {
		...fields.experiences[0],
		company: 'Groupe Hospitalier Universitaire Nord-Ouest',
		role: 'Responsable de la transformation numérique et de l’accompagnement au changement',
		start: 'septembre 2019',
		end: 'aujourd’hui',
		tags: ['conduite du changement et accompagnement des équipes', 'x'.repeat(50)],
		bullets: ['Pilotage ' + 'y'.repeat(150)]
	};
	await api.install(page);

	for (const width of [360, 1280]) {
		await page.setViewportSize({ width, height: 900 });
		await page.goto('/cv');
		await expect(resume(page)).toHaveValue(/exemple\.fr/);
		const overflow = await page.evaluate(() => {
			const found: string[] = [];
			const page = document.documentElement;
			if (page.scrollWidth > page.clientWidth) found.push(`page ${page.scrollWidth}px wide`);
			for (const field of document.querySelectorAll<HTMLElement>('main textarea, main input')) {
				if (field.scrollWidth > field.clientWidth + 1) found.push(field.ariaLabel ?? '?');
			}
			return found;
		});
		expect(overflow, `at ${width}px`).toEqual([]);
	}
	// A line break pasted in a one-line field becomes a space.
	await page.getByRole('textbox', { name: 'Entreprise' }).fill('Nordlys\nOslo');
	await expect(page.getByRole('textbox', { name: 'Entreprise' })).toHaveValue('Nordlys Oslo');
});

test('every field shows where the keyboard is, in both modes', async ({ page }) => {
	await open(page);
	// @tailwindcss/forms makes a focused field's outline transparent: each field brings its own mark.
	const marked = (field: ReturnType<Page['getByRole']>) =>
		field.evaluate((element) => {
			const style = getComputedStyle(element);
			const outline =
				style.outlineStyle !== 'none' &&
				parseFloat(style.outlineWidth) > 0 &&
				!/rgba\(.*,\s*0\)|transparent/.test(style.outlineColor);
			// A shadow counts when one of its layers has a colour and a size: a ring of 0 does not.
			const shadow = style.boxShadow
				.split(/,(?![^(]*\))/)
				.some(
					(layer) =>
						!/rgba\([^)]*,\s*0\)|transparent/.test(layer) &&
						/(^|\s)-?[1-9][\d.]*px/.test(layer.replace(/rgba?\([^)]*\)/g, ''))
				);
			return outline || shadow;
		});
	const fields = [
		resume(page),
		page.getByRole('textbox', { name: /^Poste de/ }),
		page.getByRole('textbox', { name: /^Mots-clés de/ })
	];
	for (const field of fields) {
		await field.focus();
		expect(await marked(field)).toBe(true);
	}

	await textMode(page).click();
	await textEditor(page).focus();
	expect(await marked(textEditor(page))).toBe(true);
});

test('the interface shows its own fonts, whatever the system has', async ({ page }) => {
	await open(page);
	await textMode(page).click();
	await expect(textEditor(page)).toBeVisible();
	const loaded = await page.evaluate(async () => {
		await document.fonts.ready;
		return [...document.fonts]
			.filter((font) => font.status === 'loaded')
			.map((font) => font.family.replace(/"/g, ''));
	});
	expect(loaded).toContain('Ysabeau Variable');
	expect(loaded).toContain('JetBrains Mono Variable');
});

test('the first Tab offers to skip the navigation, straight to the one main area', async ({
	page
}) => {
	await open(page);
	await expect(resume(page)).toBeVisible();
	await expect(page.getByRole('main')).toHaveCount(1);

	await page.keyboard.press('Tab');
	const skip = page.getByRole('link', { name: 'Aller au contenu' });
	await expect(skip).toBeFocused();
	await expect(skip).toBeInViewport();
	await page.keyboard.press('Enter');
	await expect(page.getByRole('main')).toBeFocused();
	// The next Tab goes into the page, past the navigation.
	await page.keyboard.press('Tab');
	const inMain = await page.evaluate(() =>
		document.querySelector('main')?.contains(document.activeElement)
	);
	expect(inMain).toBe(true);
});
