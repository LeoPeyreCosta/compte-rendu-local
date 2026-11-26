from greffier.compte_rendu import Action, CompteRendu, Element, Rejet
from greffier.redaction import analyser_reponse, decouper
from greffier.transcription import Segment, Transcription, horodatage, lire_transcription


# --------------------------------------------------------- réponse du modèle
def test_reponse_mal_formee_toleree():
    contenu = 'Voici : {"sujets": ["Budget", 3], "decisions": [{"texte": "Oui", "citation": 4}, "x"],' \
              ' "actions": [{"quoi": "", "qui": "A"}, {"quoi": "Écrire", "qui": null}]} Fin.'
    resultat = analyser_reponse(contenu)
    assert resultat["sujets"] == ["Budget"]
    assert resultat["decisions"] == [{"texte": "Oui", "citation": ""}]
    assert resultat["actions"] == [{"quoi": "Écrire", "qui": "", "echeance": "", "citation": ""}]
    assert resultat["points_en_suspens"] == []
    assert analyser_reponse("rien d'exploitable") == {
        "sujets": [], "decisions": [], "actions": [], "points_en_suspens": []
    }


def test_decoupage_avec_recouvrement():
    segments = [Segment(i, i, f"Phrase numéro {i} " + "x" * 40) for i in range(10)]
    blocs = decouper(segments, taille=200)
    assert len(blocs) > 1
    assert all(blocs[i][-1] == blocs[i + 1][0] for i in range(len(blocs) - 1))
    assert {s for bloc in blocs for s in bloc} == set(segments)


# ------------------------------------------------------------- transcription
def test_horodatage():
    assert horodatage(83.6) == "01:23"
    assert horodatage(3725) == "1:02:05"


def test_transcription_relue(tmp_path):
    transcription = Transcription([Segment(5.2, 8.0, "Bonjour."), Segment(65.0, 70.0, "On commence.")])
    fichier = tmp_path / "r.transcription.txt"
    fichier.write_text(transcription.en_texte_horodate(), encoding="utf-8")
    relue = lire_transcription(fichier)
    assert [(s.debut, s.texte) for s in relue.segments] == [(5.0, "Bonjour."), (65.0, "On commence.")]

    brut = tmp_path / "brut.txt"
    brut.write_text("Première ligne.\n\nDeuxième ligne.\n", encoding="utf-8")
    assert [(s.debut, s.texte) for s in lire_transcription(brut).segments] == [
        (-1.0, "Première ligne."), (-1.0, "Deuxième ligne.")
    ]


# ------------------------------------------------------------- mise en forme
def test_compte_rendu_markdown():
    compte_rendu = CompteRendu(
        sujets=["Plan grand froid"],
        decisions=[Element("Accueil jusqu'à 21 h", "l'accueil de jour ferme à 21 heures", 20.0)],
        actions=[Action("Vérifier le chauffage", "", "10 décembre", "tu peux vérifier", 30.0)],
        rejets=[Rejet("Décision", "Location du gymnase", "citation introuvable dans la transcription")],
        titre="CCAS",
        duree_audio=250,
    )
    texte = compte_rendu.en_markdown()
    assert texte.startswith("# Compte rendu : CCAS")
    assert "enregistrement de 4 min 10 s" in texte
    assert "1. Accueil jusqu'à 21 h (00:20)\n   > l'accueil de jour ferme à 21 heures" in texte
    assert "| Vérifier le chauffage | non précisé | 10 décembre | 00:30 |" in texte
    assert "Aucun point en suspens relevé." in texte
    assert "- Décision écartée (citation introuvable dans la transcription) : Location du gymnase" in texte
