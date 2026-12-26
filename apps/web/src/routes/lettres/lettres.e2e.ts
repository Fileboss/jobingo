import { expect, test, type Page } from '@playwright/test';
import type { components } from '#lib/api/schema.d.ts';
import { block, installBlocks } from './blocks-api.fake.ts';

type LetterView = components['schemas']['LetterView'];

const pdf = `%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj
3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]>>endobj
trailer<</Root 1 0 R>>
%%EOF`;

type ParagraphView = LetterView['paragraphs'][number];

const passage = (
	id: string,
	name: string,
	text: string,
	extra: Partial<ParagraphView> = {}
): ParagraphView => ({
	id,
	name,
	text,
	words: 0,
	proposed: text,
	rejected_reason: '',
	unsourced_names: [],
	adaptation: null,
	...extra
});

const drafted = [
	passage('accroche', 'Accroche', 'Votre poste de data engineer m’intéresse.'),
	passage('adequation', 'Adéquation', 'J’ai migré 120 tâches vers Airflow, comme chez Stratus.', {
		unsourced_names: ['Stratus']
	}),
	passage('motivation', 'Motivation', '', {
		proposed: 'Votre plateforme sert 400 collectivités.',
		rejected_reason: 'chiffre absent des sources : 400'
	})
];

async function open(page: Page, paragraphs: ParagraphView[]) {
	let current: LetterView = {
		id: 3,
		application_id: 5,
		llm_call_id: paragraphs.length ? 30 : null,
		created_at: '2026-11-07T09:00:00Z',
		updated_at: '2026-11-07T09:00:00Z',
		application_title: 'Data engineer',
		company_name: 'Plume Énergie',
		recipient: 'Plume Énergie',
		offer_description: 'Vous fiabilisez notre plateforme.',
		offer_url: null,
		paragraphs,
		cited_ids: [],
		warnings: [],
		problems: [],
		max_pages: 1
	};
	const blocks = [
		block(1, 'Accroche énergie', 'Depuis six ans, je suis des parcs solaires.'),
		block(2, 'Fin classique', 'Je serais heureux d’en parler avec vous.')
	];
	const settled: unknown[] = [];
	await installBlocks(page, blocks);
	await page.route('**/api/letters/3', (route) => route.fulfill({ json: current }));
	const serveContent = () =>
		page.route('**/api/letters/3/content', (route) => {
			const body = route.request().postDataJSON() as components['schemas']['LetterContent'];
			current = {
				...current,
				recipient: body.recipient ?? '',
				paragraphs: body.paragraphs.map((p) => ({
					...(paragraphs.find((known) => known.id === p.id) ?? passage(p.id, '', '')),
					...p
				}))
			};
			return route.fulfill({ json: current });
		});
	await serveContent();
	const seen = {
		pages: 1,
		pdfs: 0,
		blocks,
		settled,
		serveContent,
		saved: () => current.paragraphs
	};
	await page.route('**/api/letters/3/text', (route) =>
		route.fulfill({
			json: {
				subject: 'Candidature — Data engineer',
				body: ['Madame, Monsieur,', ...current.paragraphs.map((p) => p.text), 'Alex Moreau'].join(
					'\n\n'
				)
			}
		})
	);
	await page.route('**/api/letters/3/pdf', (route) => {
		seen.pdfs += 1;
		return route.fulfill({
			contentType: 'application/pdf',
			headers: {
				'X-Page-Count': String(seen.pages),
				'Content-Disposition': 'inline; filename="lettre-alex-moreau.pdf"'
			},
			body: pdf
		});
	});
	await page.route('**/api/letters/3/adapt', (route) => {
		const only = route.request().postDataJSON().paragraph_ids as string[] | null;
		current = {
			...current,
			paragraphs: current.paragraphs.map((p, index) => ({
				...p,
				adaptation:
					only && !only.includes(p.id)
						? p.adaptation
						: {
								original: p.text,
								proposed: `${p.text} Comme chez Plume Énergie.`,
								rejected_reason: index === 1 ? 'chiffre absent des sources : 12' : '',
								unsourced_names: [],
								llm_call_id: 40
							}
			}))
		};
		return route.fulfill({ json: current });
	});
	await page.route('**/api/letters/3/adaptations/settle', (route) => {
		settled.push(route.request().postDataJSON());
		return route.fulfill({ status: 204 });
	});
	await page.goto('/lettres/3');
	await expect(page.getByRole('heading', { name: 'Atelier de lettre' })).toBeVisible();
	return seen;
}

test('a letter is composed from blocks and free text, then downloaded', async ({ page }) => {
	const seen = await open(page, []);
	const download = page.getByRole('button', { name: 'Télécharger le PDF' });
	await expect(download).toBeDisabled();

	// The search reads names and texts, accents aside.
	const search = page.getByRole('searchbox', { name: 'Rechercher un bloc' });
	const opening = page.getByRole('button', { name: 'Ajouter à la lettre : Accroche énergie' });
	await search.fill('heureux');
	await page.getByRole('button', { name: 'Ajouter à la lettre : Fin classique' }).click();
	await expect(opening).toHaveCount(0);
	await search.fill('zzz');
	await expect(page.getByText('Aucun bloc ne correspond.')).toBeVisible();
	await search.fill('ENERGIE');
	await opening.click();
	await search.clear();
	await page.getByRole('button', { name: 'Monter : Accroche énergie' }).click();
	await page.getByRole('button', { name: 'Ajouter un paragraphe libre' }).click();
	const free = page.getByLabel('Texte : Paragraphe libre');
	await expect(free).toBeFocused();
	await expect(download).toBeDisabled();
	await free.fill('Votre équipe me plaît.');
	// Changing the copy leaves the block as it is.
	await page.getByLabel('Texte : Fin classique').fill('Parlons-en.');
	await expect
		.poll(() => seen.saved().map((p) => p.text))
		.toEqual([seen.blocks[0].text, 'Parlons-en.', 'Votre équipe me plaît.']);
	expect(seen.blocks[1].text).toBe('Je serais heureux d’en parler avec vous.');

	// A paragraph worth keeping joins the library, under a name.
	await page.getByRole('button', { name: 'Garder comme bloc : Paragraphe libre' }).click();
	await page.getByLabel('Nom du bloc').fill('Équipe');
	await page.getByRole('button', { name: 'Garder', exact: true }).click();
	await expect(page.getByRole('button', { name: 'Ajouter à la lettre : Équipe' })).toBeVisible();

	// No PDF is produced until one is asked for.
	expect(seen.pdfs).toBe(0);
	seen.pages = 2;
	await download.click();
	await expect(page.getByText('La lettre fait 2 pages')).toBeVisible();
	seen.pages = 1;
	const [file] = await Promise.all([page.waitForEvent('download'), download.click()]);
	expect(file.suggestedFilename()).toBe('lettre-alex-moreau.pdf');
});

test('the whole letter shows as text, to copy into an e-mail', async ({ page, context }) => {
	await context.grantPermissions(['clipboard-read', 'clipboard-write']);
	const seen = await open(page, drafted.slice(0, 1));
	const text = page.getByRole('complementary', { name: 'Texte à copier' });
	await page.getByLabel('Texte : Accroche').fill('Un autre début.');
	await expect(text).toContainText('Un autre début.');

	const clipboard = () => page.evaluate(() => navigator.clipboard.readText());
	await text.getByRole('button', { name: 'Copier la lettre' }).click();
	await expect(text.getByText('Lettre copiée.')).toBeVisible();
	expect(await clipboard()).toBe('Madame, Monsieur,\n\nUn autre début.\n\nAlex Moreau');
	await text.getByRole('button', { name: 'Copier l’objet' }).click();
	await expect.poll(clipboard).toBe('Candidature — Data engineer');
	expect(seen.pdfs).toBe(0);
});

test('a change that cannot be saved is neither copied nor lost', async ({ page }) => {
	const seen = await open(page, drafted.slice(0, 1));
	const field = page.getByLabel('Texte : Accroche');
	const copy = page.getByRole('button', { name: 'Copier la lettre' });
	await expect(copy).toBeEnabled();
	await page.route('**/api/letters/3/content', (route) => route.abort());

	await field.fill('Un autre début.');
	await expect(copy).toBeDisabled();
	await expect(page.getByRole('alert')).toContainText('Votre lettre est intacte ici');
	await expect(copy).toBeDisabled();

	// Another screen and back: the text is there, and saved once the server answers.
	await page.getByRole('link', { name: 'Gérer mes blocs' }).click();
	await expect(page.getByRole('heading', { name: 'Blocs de lettre' })).toBeVisible();
	await page.unroute('**/api/letters/3/content', undefined);
	await seen.serveContent();
	await page.goBack();
	await expect(field).toHaveValue('Un autre début.');
	await expect.poll(() => seen.saved()[0].text).toBe('Un autre début.');
	await expect(copy).toBeEnabled();
});

test('coming back at once, the former visit does not overwrite the new text', async ({ page }) => {
	const seen = await open(page, drafted.slice(0, 1));
	const field = page.getByLabel('Texte : Accroche');
	// A PDF that takes its time holds the first visit's queue.
	let release = () => {};
	const held = new Promise<void>((done) => (release = done));
	await page.route('**/api/letters/3/pdf', async (route) => {
		await held;
		await route.fulfill({ contentType: 'application/pdf', body: pdf });
	});
	const rendering = page.waitForRequest('**/api/letters/3/pdf');
	await page.getByRole('button', { name: 'Aperçu du PDF' }).click();
	await rendering;
	await field.fill('Première visite.');
	await page.getByRole('link', { name: 'Gérer mes blocs' }).click();
	await expect(page.getByRole('heading', { name: 'Blocs de lettre' })).toBeVisible();
	await page.goBack();
	await expect(field).toHaveValue('Première visite.');
	await field.fill('Seconde visite.');
	await expect.poll(() => seen.saved()[0].text).toBe('Seconde visite.');

	const rendered = page.waitForResponse('**/api/letters/3/pdf');
	release();
	await rendered;
	await page.waitForTimeout(300);
	expect(seen.saved()[0].text).toBe('Seconde visite.');
});

test('a refused adaptation leaves the letter ready to copy', async ({ page }) => {
	await open(page, drafted.slice(0, 1));
	await page.route('**/api/letters/3/adapt', (route) =>
		route.fulfill({ status: 429, json: { message: 'Le plafond du jour est atteint.' } })
	);
	await page.getByRole('button', { name: 'Adapter à l’offre', exact: true }).click();
	await expect(page.getByRole('alert')).toContainText('Le plafond du jour est atteint.');
	await expect(page.getByRole('button', { name: 'Copier la lettre' })).toBeEnabled();
	await expect(page.getByText('Pas à jour')).toHaveCount(0);
});

test('the preview opens on request and follows the text', async ({ page }) => {
	const seen = await open(page, drafted.slice(0, 1));
	await expect(page.getByRole('complementary', { name: 'Aperçu du PDF' })).toHaveCount(0);
	await page.getByRole('button', { name: 'Aperçu du PDF' }).click();
	await expect(page.getByRole('complementary', { name: 'Aperçu du PDF' })).toBeVisible();
	await expect.poll(() => seen.pdfs).toBe(1);
	await page.getByLabel('Texte : Accroche').fill('Un autre début.');
	await expect.poll(() => seen.pdfs).toBe(2);
});

test('a passage the code refused is empty until the user decides', async ({ page }) => {
	const seen = await open(page, drafted);
	await expect(page.getByText('Proposition refusée par le code')).toBeVisible();
	await expect(page.getByText('À vérifier : Stratus')).toBeVisible();
	await expect(page.getByText('À remplir ou à retirer avant de télécharger')).toBeVisible();

	await page.getByRole('button', { name: 'Utiliser quand même' }).click();

	await expect.poll(() => seen.saved()[2].text).toBe('Votre plateforme sert 400 collectivités.');
	await expect(page.getByRole('button', { name: 'Télécharger le PDF' })).toBeEnabled();
});

test('the model proposes, and nothing changes before the user takes it', async ({ page }) => {
	const seen = await open(page, []);
	const adapt = page.getByRole('button', { name: 'Adapter à l’offre', exact: true });
	await expect(adapt).toBeDisabled();
	for (const name of ['Accroche énergie', 'Fin classique', 'Accroche énergie'])
		await page.getByRole('button', { name: `Ajouter à la lettre : ${name}` }).click();
	const texts = page.getByLabel(/^Texte : /);

	await adapt.click();

	await expect(page.getByText('2 propositions à examiner.')).toBeVisible();
	await expect(page.getByText('Proposition refusée par le code')).toBeVisible();
	await expect(page.locator('mark').first()).toHaveText('Comme chez Plume Énergie.');
	await expect(texts.first()).toHaveValue(seen.blocks[0].text);

	await page
		.getByRole('button', { name: /^Accepter la proposition/ })
		.first()
		.click();
	await page.getByRole('button', { name: /^Garder mon texte/ }).click();
	await expect(texts.first()).toHaveValue(`${seen.blocks[0].text} Comme chez Plume Énergie.`);
	await expect(texts.last()).toHaveValue(seen.blocks[0].text);
	await expect.poll(() => seen.settled.length).toBe(2);
	expect(seen.settled).toMatchObject([{ accepted: true }, { accepted: false }]);
	await expect
		.poll(() => seen.saved()[0]?.text)
		.toBe(`${seen.blocks[0].text} Comme chez Plume Énergie.`);
});

test('the screen fits a phone, with no horizontal scroll', async ({ page }) => {
	await page.setViewportSize({ width: 390, height: 800 });
	await open(page, drafted);
	const width = await page.evaluate(() => document.documentElement.scrollWidth);
	expect(width).toBeLessThanOrEqual(390);
});
