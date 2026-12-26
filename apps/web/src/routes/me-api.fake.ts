import type { Page } from '@playwright/test';

/** The logged-in account the shell asks for, on a server with mail on or off, and with or
 * without « Suivi de l'IA ». */
export async function installMe(page: Page, mailEnabled = true, observability = true) {
	let cv_preview = true;
	await page.route('**/api/me', (route) =>
		route.fulfill({
			json: { id: 1, username: 'alex', mail_enabled: mailEnabled, observability, cv_preview }
		})
	);
	await page.route('**/api/me/preferences', (route) => {
		cv_preview = route.request().postDataJSON().cv_preview;
		return route.fulfill({ status: 204 });
	});
}
