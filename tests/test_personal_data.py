import pytest

from jobingo.domain.personal_data import find_personal_data, redact


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Contact: prenom.nom@example.org pour plus d'infos.", [("email", 1)]),
        (
            "## Résumé\nTexte. <!-- id=resume -->\n\n- Contact: a@b.fr <!-- id=x -->\n",
            [("email", 4)],
        ),
        ("Tel: 06 12 34 56 78", [("phone", 1)]),
        ("Tel: +33 6 00 00 00 00", [("phone", 1)]),
        ("Voir https://www.linkedin.com/in/pseudo", [("url", 1)]),
        ("Voir www.pseudo.example", [("url", 1)]),
        ("Voir linkedin.com/in/pseudo", [("url", 1)]),
        ("Voir github.com/pseudo", [("url", 1)]),
        ("## Résumé\nTexte libre, réécrit à la demande. <!-- id=resume -->\n", []),
    ],
)
def test_contact_details_are_found_on_their_line(text: str, found: list[tuple[str, int]]):
    assert [(f.kind, f.line_no) for f in find_personal_data(text)] == found


IDENTITY = ["Camille Durand", "camille.durand@example.net", "06 12 34 56 78", "Hélène", "Morel"]


def test_redaction_leaves_words_that_merely_contain_a_value():
    text = "Morelli & Fils recrute à Saint-Morel et chez Morelstoff."
    assert redact(text, IDENTITY) == text


def test_redaction_still_replaces_the_value_as_a_word():
    assert redact("Signé : MOREL.", IDENTITY) == "Signé : [CANDIDAT]."


@pytest.mark.parametrize(
    "written", ["06 12 34 56 78", "0612345678", "06.12.34.56.78", "+33 6 12 34 56 78"]
)
def test_a_phone_matches_whatever_its_format(written: str):
    assert redact(f"Tél : {written}.", IDENTITY) == "Tél : [CANDIDAT]."


def test_a_name_matches_without_its_accents_and_across_a_line_break():
    assert redact("Bonjour Helene,", IDENTITY) == "Bonjour [CANDIDAT],"
    assert redact("Camille\nDurand", IDENTITY) == "[CANDIDAT]"


def test_a_short_number_is_not_treated_as_a_phone():
    assert redact("Référence 2026-10", ["2026-10"]) == "Référence [CANDIDAT]"
    assert redact("x", ["--------"]) == "x"
