import type { Page } from '@playwright/test';
import type { components } from '#lib/api/schema.d.ts';

type Block = components['schemas']['LetterBlock'];

export const block = (id: number, name: string, text: string): Block => ({
	id,
	name,
	text,
	updated_at: '2026-12-23T10:00:00Z'
});

/** The letter blocks API in memory: `blocks` is changed in place, for the test to read. */
export async function installBlocks(page: Page, blocks: Block[]) {
	await page.route('**/api/letter-blocks', (route) => {
		if (route.request().method() === 'GET') return route.fulfill({ json: blocks });
		const { name, text } = route.request().postDataJSON();
		if (text.includes('@'))
			return route.fulfill({
				status: 409,
				json: { message: 'Ce bloc contient une adresse e-mail. Retirez-la.' }
			});
		const created = block(Math.max(0, ...blocks.map((b) => b.id)) + 1, name, text);
		blocks.push(created);
		return route.fulfill({ status: 201, json: created });
	});
	await page.route('**/api/letter-blocks/order', (route) => {
		const { ids } = route.request().postDataJSON() as { ids: number[] };
		blocks.sort((a, b) => ids.indexOf(a.id) - ids.indexOf(b.id));
		return route.fulfill({ json: blocks });
	});
	await page.route(/\/api\/letter-blocks\/\d+$/, (route) => {
		const index = blocks.findIndex((b) => b.id === Number(route.request().url().split('/').at(-1)));
		if (route.request().method() === 'DELETE') {
			blocks.splice(index, 1);
			return route.fulfill({ status: 204 });
		}
		Object.assign(blocks[index], route.request().postDataJSON());
		return route.fulfill({ json: blocks[index] });
	});
}
