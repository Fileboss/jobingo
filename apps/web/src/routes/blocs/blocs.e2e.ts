import { expect, test } from '@playwright/test';
import { block, installBlocks } from '../lettres/blocks-api.fake.ts';

test('letter blocks have their screen: named, edited, ordered and deleted', async ({ page }) => {
	const blocks: ReturnType<typeof block>[] = [];
	await installBlocks(page, blocks);
	await page.goto('/blocs');
	await expect(page.getByRole('link', { name: 'Blocs de lettre' })).toHaveAttribute(
		'aria-current',
		'page'
	);
	const forms = page.getByRole('form', { name: /^Bloc : / });
	const add = async (name: string, text: string) => {
		await page.getByRole('button', { name: 'Ajouter un bloc' }).click();
		// Empty, whatever was just saved.
		await expect(forms.last().getByLabel('Nom du bloc')).toHaveValue('');
		await expect(forms.last().getByLabel('Texte du bloc')).toHaveValue('');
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
	await expect.poll(() => blocks.map((b) => b.name)).toEqual(['Accroche', 'Fin']);

	await page.getByRole('button', { name: 'Monter : Fin' }).click();
	await expect.poll(() => blocks.map((b) => b.name)).toEqual(['Fin', 'Accroche']);
	await page.getByRole('button', { name: 'Supprimer : Accroche' }).click();
	await page.getByRole('button', { name: 'Oui' }).click();
	await expect(forms).toHaveCount(1);
	expect(blocks.map((b) => b.name)).toEqual(['Fin']);
});
