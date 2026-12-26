import type { components } from '#lib/api/schema.d.ts';

export type Criterion = components['schemas']['Criterion'];

/** As many criteria as the server accepts. */
export const MAX_CRITERIA = 6;

/** Starting points per profile: the user then renames, reweighs, adds or removes. */
export const PRESETS: { name: string; label: string; criteria: Criterion[] }[] = [
	{
		name: 'tech',
		label: 'Développement et technique',
		criteria: [
			{ label: 'Mission', description: 'ce que le poste fait faire', weight: 1 },
			{ label: 'Stack technique', description: 'les outils et langages', weight: 1 },
			{ label: 'Culture', description: 'l’équipe et ses pratiques', weight: 1 }
		]
	},
	{
		name: 'generaliste',
		label: 'Généraliste',
		criteria: [
			{ label: 'Mission', description: 'ce que le poste fait faire au quotidien', weight: 2 },
			{
				label: 'Compétences',
				description: 'ce que le poste demande de savoir faire, comparé à mon parcours',
				weight: 2
			},
			{
				label: 'Évolution',
				description: 'les responsabilités et perspectives offertes',
				weight: 1
			},
			{ label: 'Culture', description: 'l’équipe, l’ambiance et les valeurs', weight: 1 }
		]
	},
	{
		name: 'commercial',
		label: 'Commercial et relation client',
		criteria: [
			{ label: 'Mission', description: 'le type de vente et de clientèle', weight: 2 },
			{ label: 'Secteur', description: 'les produits ou services vendus', weight: 1.5 },
			{
				label: 'Compétences',
				description: 'ce que le poste demande, comparé à mon parcours',
				weight: 1.5
			},
			{ label: 'Évolution', description: 'les perspectives et le portefeuille confié', weight: 1 }
		]
	},
	{
		name: 'soin',
		label: 'Soin et social',
		criteria: [
			{
				label: 'Mission',
				description: 'le public accompagné et les soins ou l’aide apportés',
				weight: 2
			},
			{
				label: 'Conditions de travail',
				description: 'les horaires, le rythme et la charge',
				weight: 2
			},
			{ label: 'Équipe', description: 'l’encadrement et le travail en équipe', weight: 1 },
			{ label: 'Formation', description: 'les formations et spécialisations possibles', weight: 1 }
		]
	},
	{
		name: 'stage',
		label: 'Stage ou alternance',
		criteria: [
			{ label: 'Apprentissage', description: 'ce que le poste fait apprendre', weight: 2 },
			{ label: 'Encadrement', description: 'le tutorat et l’accompagnement prévus', weight: 2 },
			{ label: 'Mission', description: 'ce que le poste fait faire', weight: 1 },
			{
				label: 'Débouchés',
				description: 'les chances d’embauche ou la valeur sur le CV',
				weight: 1
			}
		]
	}
];
