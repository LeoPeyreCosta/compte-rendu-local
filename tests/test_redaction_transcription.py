from greffier.compte_rendu import Action, CompteRendu, Element, Rejet
from greffier.redaction import analyser_reponse, decouper, proposer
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


def test_reponse_coupee_au_milieu():
    """La longueur maximale atteinte, les éléments déjà complets sont gardés."""
    entier = '{"sujets": ["Budget \\"2027\\""], "decisions": [{"texte": "Retenir {Alto}", "citation": "a"}, '
    coupee = entier + '{"texte": "Reporter la réun'
    resultat = analyser_reponse(coupee)
    assert resultat["sujets"] == ['Budget "2027"']
    assert resultat["decisions"] == [{"texte": "Retenir {Alto}", "citation": "a"}]
    assert resultat["actions"] == []
    assert analyser_reponse('{"sujets": ["Bud')["sujets"] == []


def test_decoupage_avec_recouvrement():
    segments = [Segment(i, i, f"Phrase numéro {i} " + "x" * 40) for i in range(10)]
    blocs = decouper(segments, taille=200, recouvrement=0)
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


# ------------------------------------------------------------- blocs
def test_recouvrement_en_caracteres():
    segments = [Segment(i, i, f"Phrase {i} " + "x" * 40) for i in range(12)]
    blocs = decouper(segments, taille=300, recouvrement=120)
    for a, b in zip(blocs, blocs[1:]):
        communs = [s for s in a if s in b]
        assert len(communs) == 2 and b[:2] == communs  # les deux derniers segments, soit environ 100 caractères
    assert {s for bloc in blocs for s in bloc} == set(segments)


def test_recouvrement_plus_grand_que_le_bloc_avance_quand_meme():
    segments = [Segment(i, i, "x" * 90) for i in range(6)]
    blocs = decouper(segments, taille=100, recouvrement=10_000)
    assert len(blocs) <= len(segments)
    assert {s for bloc in blocs for s in bloc} == set(segments)


def test_meme_passage_lu_dans_deux_blocs(transcription):
    """D'un bloc à l'autre, le modèle reformule ; le passage cité dit que c'est la même tâche."""
    textes = iter(["Vérifier le chauffage de la salle", "Vérifier l'état du chauffage de la salle"])

    class Client:
        def proposer(self, transcription: str) -> dict:
            return {"actions": [{"quoi": next(textes, "Vérifier le chauffage"), "qui": "Karim", "echeance": "",
                                 "citation": "Karim, tu peux vérifier le chauffage avant le 10 décembre ?"}]}

    propositions = proposer(transcription, Client(), taille_bloc=300, recouvrement=150)
    assert len(propositions.actions) == 1


def test_deux_taches_dans_la_meme_phrase(client_factice):
    """Dans un même bloc, une phrase peut porter deux tâches : on garde les deux."""
    citation = "Je prépare le planning et j'envoie la convention lundi."
    client = client_factice({"actions": [
        {"quoi": "Préparer le planning", "qui": "", "echeance": "lundi", "citation": citation},
        {"quoi": "Envoyer la convention", "qui": "", "echeance": "lundi", "citation": citation},
    ]})
    assert len(proposer(Transcription([Segment(0, 5, citation)]), client).actions) == 2
