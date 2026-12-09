import { expect, test, type Page } from '@playwright/test';

const password = 'a fictional password';

/** A session API: the right password opens it, and `/api/identity` needs it. */
async function install(page: Page, answer?: { status: number; message: string }) {
	let loggedIn = false;
	const sent: unknown[] = [];
	await page.route('**/api/session', async (route) => {
		if (route.request().method() === 'DELETE') {
			loggedIn = false;
			return route.fulfill({ status: 204 });
		}
		const body = route.request().postDataJSON() as { username: string; password: string };
		sent.push(body);
		if (answer) return route.fulfill({ status: answer.status, json: { message: answer.message } });
		if (body.password !== password)
			return route.fulfill({
				status: 401,
				json: { message: 'Identifiant ou mot de passe incorrect.' }
			});
		loggedIn = true;
		return route.fulfill({ json: { id: 1, username: body.username } });
	});
	await page.route('**/api/identity', (route) =>
		loggedIn
			? route.fulfill({
					json: { name: 'Alex Moreau', email: '', phone: '', website: '', has_photo: false }
				})
			: route.fulfill({ status: 401, json: { detail: 'Not logged in' } })
	);
	return sent;
}

async function logIn(page: Page, secret = password) {
	await page.getByLabel('Identifiant').fill('alex');
	await page.getByLabel('Mot de passe').fill(secret);
	await page.getByRole('button', { name: 'Se connecter' }).click();
}

test('a screen without a session goes to the login, then comes back to it', async ({ page }) => {
	const sent = await install(page);
	await page.goto('/identite');

	await expect(page).toHaveURL(/\/connexion\?suite=%2Fidentite$/);
	await expect(page.getByRole('navigation')).toHaveCount(0);
	await expect(page.getByRole('heading', { level: 1, name: 'Jobingo' })).toBeVisible();
	await expect(page.getByRole('main')).toHaveCount(1);
	await logIn(page);

	await expect(page).toHaveURL(/\/identite$/);
	await expect(page.getByLabel('Nom complet')).toHaveValue('Alex Moreau');
	expect(sent).toEqual([{ username: 'alex', password }]);
});

test('a wrong password says so and empties the password only', async ({ page }) => {
	await install(page);
	await page.goto('/connexion');

	await logIn(page, 'not the password');

	await expect(page.getByRole('alert')).toHaveText('Identifiant ou mot de passe incorrect.');
	await expect(page.getByLabel('Identifiant')).toHaveValue('alex');
	await expect(page.getByLabel('Mot de passe')).toHaveValue('');
});

test('too many attempts show the server’s own words', async ({ page }) => {
	const message = 'Trop d’essais manqués. Patientez un quart d’heure avant de réessayer.';
	await install(page, { status: 429, message });
	await page.goto('/connexion');

	await logIn(page);

	await expect(page.getByRole('alert')).toHaveText(message);
});

test('an unreachable server says what to check', async ({ page }) => {
	await page.route('**/api/session', (route) => route.abort());
	await page.goto('/connexion');

	await logIn(page);

	await expect(page.getByRole('alert')).toContainText('Le serveur ne répond pas');
});

test('a login never returns to another site', async ({ page }) => {
	await install(page);
	await page.goto('/connexion?suite=%2F%2Fevil.example%2F');
	await page.route('**/api/cv/fr', (route) => route.fulfill({ status: 401, json: {} }));

	await logIn(page);

	await expect(page).toHaveURL(/^http:\/\/[^/]+\/(cv|connexion)/);
});

test('a backslash cannot lead the return to another site', async ({ page }) => {
	await install(page);
	await page.goto('/connexion?suite=%2F%5Cevil.example%2F');

	await logIn(page);

	await expect(page).toHaveURL(/^http:\/\/[^/]+\/cv$/);
});

test('logging out returns to the login', async ({ page }) => {
	await install(page);
	await page.goto('/connexion?suite=%2Fidentite');
	await logIn(page);
	await expect(page.getByLabel('Nom complet')).toBeVisible();

	await page.getByRole('button', { name: 'Se déconnecter' }).click();

	await expect(page).toHaveURL(/\/connexion$/);
	await page.goto('/identite');
	await expect(page).toHaveURL(/\/connexion\?suite=%2Fidentite$/);
});
