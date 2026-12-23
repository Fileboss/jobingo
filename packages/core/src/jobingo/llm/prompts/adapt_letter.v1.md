<offre>
Intitulé : {{ payload.offer_title }}
Entreprise : {{ payload.offer_company or "(non précisée)" }}

{{ payload.offer_description or "(candidature spontanée : pas d'annonce)" }}
</offre>

<notes>
{{ payload.company_notes or "(aucune)" }}
</notes>

<realisations>
{% for item in payload.achievements %}
- {{ item.text | xml }}
{% else %}
- (aucune)
{% endfor %}
</realisations>

<lettre>
{% for paragraph in payload.paragraphs %}
[{{ "à adapter" if paragraph.adapt else "contexte" }} | id={{ paragraph.id | xml }} | {{ paragraph.max_words }} mots au maximum]
{{ paragraph.text }}

{% endfor %}
</lettre>
