import pytest

from greffier.scenario import lire_scenario


def test_lecture_d_un_scenario(tmp_path):
    fichier = tmp_path / "r.scenario.txt"
    fichier.write_text(
        "titre: Réunion test\nvoix: NADIA=Julie, KARIM=Paul-grave\n---\n"
        "NADIA: Bonjour à tous.\n\nKARIM: Bonjour.\n",
        encoding="utf-8",
    )
    scenario = lire_scenario(fichier)
    assert scenario.titre == "Réunion test"
    assert scenario.voix == {"NADIA": "Julie", "KARIM": "Paul-grave"}
    assert [r.locuteur for r in scenario.repliques] == ["NADIA", "KARIM"]
    assert scenario.texte == "Bonjour à tous.\nBonjour."


@pytest.mark.parametrize(
    "contenu, message",
    [
        ("titre: x\nvoix: A=Julie\nA: pas de séparateur\n", "séparateur"),
        ("titre: x\nvoix: A=Julie\n---\nB: locuteur sans voix\n", "pas de voix"),
        ("titre: x\nvoix: A=Julie\n---\nligne sans locuteur\n", "format"),
    ],
)
def test_scenario_mal_forme(tmp_path, contenu, message):
    fichier = tmp_path / "r.scenario.txt"
    fichier.write_text(contenu, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        lire_scenario(fichier)
