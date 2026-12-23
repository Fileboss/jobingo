<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { api } from '#lib/api/client.ts';
	import {
		eventLabels,
		formatDate,
		today,
		type ApplicationView,
		type EventType
	} from '#lib/applications/format.ts';
	import StatusPill from '#lib/applications/StatusPill.svelte';
	import Composer from '#lib/actions/Composer.svelte';
	import { account } from '#lib/account/account.svelte.ts';
	import { categoryLabels, senderName } from '#lib/mail/format.ts';
	import { formatDateTime } from '#lib/observability/format.ts';
	import OfferLink from '#lib/offers/OfferLink.svelte';
	import BristolCard from '#lib/ui/BristolCard.svelte';
	import Button from '#lib/ui/Button.svelte';
	import TrashIcon from '#lib/ui/TrashIcon.svelte';
	import Stars from '#lib/ui/Stars.svelte';
	import RestoredNotice from '#lib/unsaved/RestoredNotice.svelte';
	import { composerKey, has, Unsaved } from '#lib/unsaved/unsaved.svelte.ts';

	const EVENT_TYPES = Object.keys(eventLabels) as EventType[];

	let id = $derived(Number(page.params.id));
	let application = $state.raw<ApplicationView | null>(null);
	let phase = $state<'loading' | 'ready' | 'missing' | 'unavailable'>('loading');
	let failure = $state<string | null>(null);

	let kind = $state<EventType>('applied');
	let day = $state(today());
	let note = $state('');
	let rating = $state(false);

	/** The user's own stars: saved at once, the page follows the answer. */
	async function rate(value: number | null) {
		if (!application) return;
		rating = true;
		failure = null;
		try {
			const { data } = await api.PUT('/api/applications/{application_id}/rating', {
				params: { path: { application_id: application.id } },
				body: { rating: value }
			});
			if (data) application = data;
			else failure = 'La note n’a pas été enregistrée.';
		} catch {
			failure = 'Le serveur ne répond pas. Réessayez.';
		} finally {
			rating = false;
		}
	}
	let contactName = $state('');
	let contactEmail = $state('');
	let contactPhone = $state('');
	let contactSaved = $state(false);
	let notes = $state('');
	let notesSaved = $state(false);
	let letters = $state.raw<{ id: number; created_at: string }[]>([]);
	let drafts = $state.raw<{ id: number; created_at: string }[]>([]);
	let adapting = $state(false);
	let cvFailure = $state<string | null>(null);
	// A message left unsaved reopens, as the user left it.
	let writing_to = $state(has(composerKey(Number(page.params.id), null)));
	let writing = $state(false);
	let letterFailure = $state<string | null>(null);

	// Three forms, each kept unsaved on its own: saving one never resets another.
	const unsavedEvent = new Unsaved({
		key: `candidature:${page.params.id}:evenement`,
		read: () => ({ kind, day, note }),
		write: (kept) => ({ kind, day, note } = kept)
	});
	unsavedEvent.loaded();
	const unsavedNotes = new Unsaved({
		key: `candidature:${page.params.id}:notes`,
		read: () => notes,
		write: (kept) => (notes = kept)
	});
	const unsavedContact = new Unsaved({
		key: `candidature:${page.params.id}:contact`,
		read: () => ({ contactName, contactEmail, contactPhone }),
		write: (kept) => ({ contactName, contactEmail, contactPhone } = kept)
	});

	function fillContact(data: ApplicationView) {
		contactName = data.contact.name ?? '';
		contactEmail = data.contact.email ?? '';
		contactPhone = data.contact.phone ?? '';
	}

	/** The application as the server returned it. The form fields are filled once, on load. */
	function adopt(data: ApplicationView) {
		application = data;
	}

	async function load() {
		try {
			const { data, response } = await api.GET('/api/applications/{application_id}', {
				params: { path: { application_id: id } }
			});
			if (response.status === 404) {
				phase = 'missing';
				return;
			}
			if (!data) throw new Error('no application');
			adopt(data);
			fillContact(data);
			notes = data.company_notes;
			unsavedContact.loaded();
			unsavedNotes.loaded();
			phase = 'ready';
		} catch {
			phase = 'unavailable';
			return;
		}
		// The documents are side lists: failing to read them leaves the page usable.
		try {
			const { data: listed } = await api.GET('/api/applications/{application_id}/letters', {
				params: { path: { application_id: id } }
			});
			letters = listed ?? [];
		} catch {
			letters = [];
		}
		try {
			const { data: listed } = await api.GET('/api/applications/{application_id}/cv-drafts', {
				params: { path: { application_id: id } }
			});
			drafts = listed ?? [];
		} catch {
			drafts = [];
		}
	}

	async function adaptCv() {
		adapting = true;
		cvFailure = null;
		try {
			const { data, error } = await api.POST('/api/applications/{application_id}/cv-drafts', {
				params: { path: { application_id: id } }
			});
			if (!data) {
				cvFailure = error && 'message' in error ? error.message : 'La proposition a échoué.';
				return;
			}
			await goto(resolve('/adapter/[id]', { id: String(data.id) }));
		} catch {
			cvFailure = 'Le serveur ne répond pas. Réessayez.';
		} finally {
			adapting = false;
		}
	}

	onMount(load);

	async function addEvent(event: SubmitEvent) {
		event.preventDefault();
		failure = null;
		try {
			const { data } = await api.POST('/api/applications/{application_id}/events', {
				params: { path: { application_id: id } },
				body: { type: kind, occurred_at: day, note: note.trim() }
			});
			if (!data) {
				failure = 'Cet événement est refusé.';
				return;
			}
			adopt(data);
			note = '';
			unsavedEvent.saved();
		} catch {
			failure = 'Le serveur ne répond pas. Réessayez.';
		}
	}

	async function removeEvent(eventId: number) {
		const { data } = await api.DELETE('/api/applications/{application_id}/events/{event_id}', {
			params: { path: { application_id: id, event_id: eventId } }
		});
		if (data) adopt(data);
	}

	async function saveContact(event: SubmitEvent) {
		event.preventDefault();
		failure = null;
		contactSaved = false;
		const { data } = await api.PUT('/api/applications/{application_id}/contact', {
			params: { path: { application_id: id } },
			body: { name: contactName, email: contactEmail.trim(), phone: contactPhone }
		});
		if (!data) {
			failure = 'Ce contact est refusé : vérifiez l’adresse e-mail.';
			return;
		}
		adopt(data);
		fillContact(data);
		unsavedContact.saved();
		contactSaved = true;
	}

	async function saveNotes(event: SubmitEvent) {
		event.preventDefault();
		notesSaved = false;
		const sent = notes;
		const { response } = await api.PUT('/api/applications/{application_id}/company-notes', {
			params: { path: { application_id: id } },
			body: { notes: sent }
		});
		if (response.ok) unsavedNotes.saved(sent);
		notesSaved = response.ok;
	}

	async function writeLetter() {
		writing = true;
		letterFailure = null;
		try {
			const { data, error } = await api.POST('/api/applications/{application_id}/letters', {
				params: { path: { application_id: id } }
			});
			if (!data) {
				letterFailure =
					error && 'message' in error ? error.message : 'La lettre n’a pas pu être rédigée.';
				return;
			}
			await goto(resolve('/lettres/[id]', { id: String(data.id) }));
		} catch {
			letterFailure = 'Le serveur ne répond pas. Réessayez.';
		} finally {
			writing = false;
		}
	}

	async function composeLetter() {
		letterFailure = null;
		try {
			const { data } = await api.POST('/api/applications/{application_id}/letters/empty', {
				params: { path: { application_id: id } }
			});
			if (!data) throw new Error('no letter');
			await goto(resolve('/lettres/[id]', { id: String(data.id) }));
		} catch {
			letterFailure = 'La lettre n’a pas pu être créée. Réessayez.';
		}
	}

	async function remove() {
		await api.DELETE('/api/applications/{application_id}', {
			params: { path: { application_id: id } }
		});
		await goto(resolve('/candidatures'));
	}

	let confirming = $state(false);

	/** The document waiting for a second click, as `cv-12` or `letter-3`. */
	let doomed = $state<string | null>(null);
	let documentFailure = $state<string | null>(null);

	async function removeDocument(kind: 'cv' | 'letter', documentId: number) {
		documentFailure = null;
		try {
			const { response } =
				kind === 'cv'
					? await api.DELETE('/api/cv/drafts/{draft_id}', {
							params: { path: { draft_id: documentId } }
						})
					: await api.DELETE('/api/letters/{letter_id}', {
							params: { path: { letter_id: documentId } }
						});
			if (!response.ok && response.status !== 404) {
				documentFailure = 'La suppression a échoué.';
				return;
			}
			if (kind === 'cv') drafts = drafts.filter((draft) => draft.id !== documentId);
			else letters = letters.filter((letter) => letter.id !== documentId);
			doomed = null;
		} catch {
			documentFailure = 'Le serveur ne répond pas. Réessayez.';
		}
	}
	let late = $derived(application?.follow_up_on != null && application.follow_up_on <= today());
</script>

{#snippet documentRow(kind: 'cv' | 'letter', documentId: number, label: string, at: string)}
	{@const key = `${kind}-${documentId}`}
	<li class="flex items-stretch gap-1">
		{#if doomed === key}
			<div
				class="flex flex-1 flex-wrap items-center justify-between gap-2 rounded-sm bg-paper px-3 py-2 shadow-sm"
			>
				<span class="text-sm font-bold">Supprimer ce document ? C’est définitif.</span>
				<span class="flex gap-1">
					<Button variant="quiet" onclick={() => removeDocument(kind, documentId)}>Supprimer</Button
					>
					<Button variant="quiet" onclick={() => (doomed = null)}>Annuler</Button>
				</span>
			</div>
		{:else}
			<a
				href={kind === 'cv'
					? resolve('/adapter/[id]', { id: String(documentId) })
					: resolve('/lettres/[id]', { id: String(documentId) })}
				class="flex min-w-0 flex-1 items-center justify-between gap-3 rounded-sm bg-paper px-3 py-2 text-ink no-underline shadow-sm hover:bg-white"
			>
				<span class="min-w-0">
					<span class="block font-bold">{label}</span>
					<span class="block text-sm text-ink-soft">{formatDateTime(at)}</span>
				</span>
				<span class="shrink-0 text-sm font-bold underline underline-offset-4">Ouvrir</span>
			</a>
			<button
				type="button"
				onclick={() => (doomed = key)}
				aria-label="Supprimer : {label}, {formatDateTime(at)}"
				title="Supprimer"
				class="grid w-9 shrink-0 cursor-pointer place-items-center rounded-sm text-ink-soft hover:bg-paper hover:text-alert"
			>
				<TrashIcon />
			</button>
		{/if}
	</li>
{/snippet}

<svelte:head>
	<title>{application ? `${application.title} | ` : ''}Candidatures | Jobingo</title>
</svelte:head>

<div class="mx-auto w-full max-w-[72rem] flex-1 px-3 pt-2 pb-12 sm:px-6">
	<p class="mb-2">
		<a href={resolve('/candidatures')} class="font-bold text-ink">← Candidatures</a>
	</p>

	{#if phase === 'loading'}
		<p class="text-ink-soft" role="status">Chargement…</p>
	{:else if phase === 'missing'}
		<p class="text-xl font-extrabold text-ink">Cette candidature n’existe pas.</p>
	{:else if phase === 'unavailable'}
		<div role="alert">
			<p class="text-xl font-extrabold text-ink">Le serveur ne répond pas.</p>
			<Button onclick={load}>Réessayer</Button>
		</div>
	{:else if application}
		<div class="flex flex-wrap items-center gap-x-4 gap-y-1">
			<h1 class="text-4xl leading-tight font-extrabold text-ink sm:text-5xl">
				{application.title}
			</h1>
			<StatusPill status={application.status} tone={application.tone} />
			<Stars value={application.rating} label="Votre note" onchange={rate} disabled={rating} />
		</div>
		<p class="text-xl font-bold text-ink-soft">
			{application.company_name || 'Entreprise non nommée'}
			{#if application.offer_id}
				· <a
					href={resolve('/offres/[id]', { id: String(application.offer_id) })}
					class="text-base text-ink">Voir l’offre dans Jobingo</a
				>
				<OfferLink url={application.url} title={application.title} class="ml-2 text-base" />
			{/if}
		</p>
		{#if application.follow_up_on}
			<p class={['mt-3 inline-block px-3 py-1.5', late ? 'bg-postit font-bold' : 'bg-paper']}>
				{late ? 'Relance à faire depuis le' : 'Relance prévue le'}
				{formatDate(application.follow_up_on)} : une semaine après l’envoi, sans réponse.
			</p>
		{/if}

		{#if failure}<p role="alert" class="mt-4 bg-alert px-4 py-2 font-bold text-white">
				{failure}
			</p>{/if}

		<div class="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
			<section aria-labelledby="timeline-title">
				{#if writing_to}
					<div class="mb-8">
						<h2 class="mb-2 text-2xl font-extrabold text-ink">Message au contact</h2>
						<Composer
							applicationId={application.id}
							to={application.contact.email}
							subject={application.title}
							{letters}
							oncancel={() => (writing_to = false)}
						/>
					</div>
				{/if}
				<h2 id="timeline-title" class="mb-3 text-2xl font-extrabold text-ink">Chronologie</h2>
				<form
					class="mb-5 grid gap-3 bg-paper px-4 py-4 sm:grid-cols-[minmax(0,1fr)_10rem]"
					onsubmit={addEvent}
				>
					{#if unsavedEvent.restored && unsavedEvent.dirty}
						<RestoredNotice class="sm:col-span-2" blank ondiscard={() => unsavedEvent.discard()} />
					{/if}
					<label class="grid gap-1">
						<span class="text-sm font-bold">Événement</span>
						<select
							bind:value={kind}
							name="event"
							class="rounded-sm border-ink/40 focus:border-ink focus:ring-ink"
						>
							{#each EVENT_TYPES as value (value)}<option {value}>{eventLabels[value]}</option
								>{/each}
						</select>
					</label>
					<label class="grid gap-1">
						<span class="text-sm font-bold">Date</span>
						<input
							type="date"
							bind:value={day}
							name="date"
							required
							class="rounded-sm border-ink/40 tabular-nums focus:border-ink focus:ring-ink"
						/>
					</label>
					<label class="grid gap-1 sm:col-span-2">
						<span class="text-sm font-bold">Commentaire</span>
						<input
							bind:value={note}
							name="comment"
							autocomplete="off"
							maxlength="2000"
							placeholder="Facultatif"
							class="rounded-sm border-ink/40 focus:border-ink focus:ring-ink"
						/>
					</label>
					<div><Button type="submit" disabled={!day}>Ajouter</Button></div>
				</form>

				{#if application.events.length === 0}
					<p class="text-ink-soft">Rien encore. Le premier événement est souvent l’envoi.</p>
				{:else}
					<ol class="relative grid gap-3 border-l-2 border-ink/30 pl-5">
						{#each application.events as entry (entry.id)}
							<li class="relative">
								<span
									class="absolute top-1.5 -left-[1.6rem] size-2.5 rounded-full bg-ink ring-4 ring-desk"
									aria-hidden="true"
								></span>
								<div class="flex flex-wrap items-baseline gap-x-3">
									<span class="font-extrabold text-ink">{eventLabels[entry.type]}</span>
									<span class="text-sm text-ink-soft tabular-nums"
										>{formatDate(entry.occurred_at)}</span
									>
									<button
										type="button"
										onclick={() => removeEvent(entry.id)}
										aria-label="Retirer : {eventLabels[entry.type]} du {formatDate(
											entry.occurred_at
										)}"
										class="cursor-pointer text-sm text-ink-soft underline underline-offset-4"
									>
										Retirer
									</button>
								</div>
								{#if entry.note}<p class="mt-0.5">{entry.note}</p>{/if}
								{#if entry.message_id}
									<a
										href={resolve('/echanges/recus/[id]', { id: String(entry.message_id) })}
										class="text-sm font-bold text-ink">Voir le message</a
									>
								{/if}
							</li>
						{/each}
					</ol>
				{/if}
			</section>

			<aside class="grid content-start gap-6">
				<BristolCard title="Documents" colour="green">
					{#if documentFailure}
						<p role="alert" class="mb-3 bg-alert px-3 py-2 text-sm font-bold text-white">
							{documentFailure}
						</p>
					{/if}
					<h3 class="mb-2 font-extrabold text-ink">
						CV adaptés{#if drafts.length}<span class="ml-1.5 text-ink-soft">{drafts.length}</span
							>{/if}
					</h3>
					{#if drafts.length}
						<ul class="mb-3 grid gap-2">
							{#each drafts as draft, index (draft.id)}
								{@render documentRow(
									'cv',
									draft.id,
									index === 0 ? 'CV adapté, le plus récent' : 'CV adapté',
									draft.created_at
								)}
							{/each}
						</ul>
					{:else}
						<p class="mb-2 text-sm">Aucun CV adapté pour l’instant.</p>
					{/if}
					<Button onclick={adaptCv} disabled={adapting}>
						{drafts.length ? 'Adapter à nouveau' : 'Adapter mon CV'}
					</Button>
					<p class="mt-2 text-sm">
						{application.offer_id
							? 'Le modèle choisit dans tout votre CV ce qui sert l’offre.'
							: 'Candidature spontanée : le modèle s’appuie sur le poste, l’entreprise et vos notes.'}
					</p>
					{#if adapting}
						<p role="status" class="mt-2 text-sm">
							Le modèle lit votre CV, une dizaine de secondes…
						</p>
					{/if}
					{#if cvFailure}
						<p role="alert" class="mt-2 bg-alert px-3 py-2 text-sm font-bold text-white">
							{cvFailure}
						</p>
					{/if}

					<h3 class="mt-6 mb-2 font-extrabold text-ink">
						Lettres de motivation{#if letters.length}<span class="ml-1.5 text-ink-soft"
								>{letters.length}</span
							>{/if}
					</h3>
					{#if letters.length}
						<ul class="mb-3 grid gap-2">
							{#each letters as letter, index (letter.id)}
								{@render documentRow(
									'letter',
									letter.id,
									index === 0 ? 'Lettre, la plus récente' : 'Lettre',
									letter.created_at
								)}
							{/each}
						</ul>
					{:else}
						<p class="mb-2 text-sm">Aucune lettre pour l’instant.</p>
					{/if}
					<div class="flex flex-wrap items-center gap-x-3 gap-y-2">
						<Button onclick={composeLetter} disabled={writing}>Composer une lettre</Button>
						<Button variant="quiet" onclick={writeLetter} disabled={writing}>
							Rédiger une lettre avec l’IA
						</Button>
					</div>
					{#if writing}
						<p role="status" class="mt-2 text-sm">
							Le modèle rédige les trois passages, une dizaine de secondes…
						</p>
					{/if}
					{#if letterFailure}
						<p role="alert" class="mt-2 bg-alert px-3 py-2 text-sm font-bold text-white">
							{letterFailure}
						</p>
					{/if}
					<p class="mt-3 text-sm">
						Composez-la avec vos blocs, ou partez de trois passages rédigés par l’IA, appuyés sur le
						CV adapté s’il existe, sinon sur tout votre CV, et sur vos notes ci-dessous.
					</p>
				</BristolCard>

				<!-- Without mail, nothing is read or sent: the card would only stay empty. -->
				{#if account.mailEnabled}<BristolCard title="Échanges" colour="yellow">
						<div class="mb-3">
							<Button onclick={() => (writing_to = true)} disabled={writing_to}>
								Écrire au contact
							</Button>
						</div>
						{#if application.messages.length}
							<ul class="grid gap-2">
								{#each application.messages as message (message.id)}
									<li>
										<a
											href={resolve('/echanges/recus/[id]', { id: String(message.id) })}
											class="block font-bold break-words text-ink"
											>{message.subject || '(sans objet)'}</a
										>
										<span class="text-sm"
											>{senderName(message.from_addr)} · {formatDateTime(
												message.received_at
											)}{#if message.category}
												· {categoryLabels[message.category]}{/if}</span
										>
									</li>
								{/each}
							</ul>
						{:else}
							<p class="text-sm">
								Aucun message rattaché. Un message reçu est rattaché par le fil, l’adresse du
								contact ou le nom de l’entreprise.
							</p>
						{/if}
					</BristolCard>{/if}

				<BristolCard title="Notes sur l’entreprise" colour="lilac">
					<form class="grid gap-2" onsubmit={saveNotes}>
						{#if unsavedNotes.restored && unsavedNotes.dirty}
							<RestoredNotice ondiscard={() => unsavedNotes.discard()} />
						{/if}
						<label class="grid gap-1">
							<span class="sr-only">Notes sur l’entreprise</span>
							<textarea
								bind:value={notes}
								name="notes"
								rows="4"
								maxlength="10000"
								placeholder="Ce que vous savez de l’équipe, du produit, d’une rencontre…"
								class="rounded-sm border-ink/40 bg-paper focus:border-ink focus:ring-ink"
							></textarea>
						</label>
						<p class="text-sm">Seule source, avec l’offre, des faits du passage « motivation ».</p>
						<div class="flex items-center gap-3">
							<Button type="submit">Enregistrer les notes</Button>
							{#if notesSaved}<span role="status" class="text-sm font-bold">Enregistrées.</span
								>{/if}
						</div>
					</form>
				</BristolCard>

				<BristolCard title="Contact" colour="blue">
					<form class="grid gap-3" onsubmit={saveContact}>
						{#if unsavedContact.restored && unsavedContact.dirty}
							<RestoredNotice ondiscard={() => unsavedContact.discard()} />
						{/if}
						<label class="grid gap-1">
							<span class="text-sm font-bold">Nom</span>
							<input
								bind:value={contactName}
								name="contact-name"
								autocomplete="off"
								maxlength="200"
								class="rounded-sm border-ink/40 bg-paper focus:border-ink focus:ring-ink"
							/>
						</label>
						<label class="grid gap-1">
							<span class="text-sm font-bold">E-mail</span>
							<input
								bind:value={contactEmail}
								type="email"
								name="contact-email"
								autocomplete="off"
								spellcheck="false"
								maxlength="254"
								class="rounded-sm border-ink/40 bg-paper focus:border-ink focus:ring-ink"
							/>
						</label>
						<label class="grid gap-1">
							<span class="text-sm font-bold">Téléphone</span>
							<input
								bind:value={contactPhone}
								type="tel"
								name="contact-phone"
								autocomplete="off"
								maxlength="50"
								class="rounded-sm border-ink/40 bg-paper focus:border-ink focus:ring-ink"
							/>
						</label>
						<p class="text-sm">Sert à adresser un message ; jamais envoyé seul au modèle.</p>
						<div class="flex items-center gap-3">
							<Button type="submit">Enregistrer le contact</Button>
							{#if contactSaved}<span role="status" class="text-sm font-bold">Enregistré.</span
								>{/if}
						</div>
					</form>
				</BristolCard>

				<div>
					{#if confirming}
						<p class="mb-2">La candidature sera masquée ; son historique est gardé.</p>
						<div class="flex gap-2">
							<Button onclick={remove}>Supprimer</Button>
							<Button variant="quiet" onclick={() => (confirming = false)}>Annuler</Button>
						</div>
					{:else}
						<Button variant="quiet" onclick={() => (confirming = true)}
							>Supprimer la candidature</Button
						>
					{/if}
				</div>
			</aside>
		</div>
	{/if}
</div>
