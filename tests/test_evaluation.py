import json
from pathlib import Path

import pytest
from conftest import reponse

from greffier import __main__ as cli
from greffier.compte_rendu import Action, CompteRendu, Element
from greffier.evaluation import (
    correspond,
    erreurs_de_mots,
    evaluer_compte_rendu,
    evaluer_corpus,
    presente_comme_refusee,
)
from greffier.scenario import lire_scenario

CORPUS = Path(__file__).resolve().parents[1] / "corpus"


def test_erreurs_de_mots():
    assert erreurs_de_mots("On ouvre à 21 heures.", "on ouvre à 21 heures") == (0, 5)
    assert erreurs_de_mots("on ouvre à 21 heures", "on ferme 21 heures demain") == (3, 5)
    assert erreurs_de_mots("l'accueil", "l accueil") == (0, 2)


def test_correspondance_par_debut_de_mot():
    groupes = [["maraude"], ["deux", "23"]]
    assert correspond("Deux maraudes par soir", groupes)
    assert not correspond("Une maraude à 22 heures", groupes)
    assert not correspond("Démaraudes deux", groupes)  # « maraude » doit commencer un mot


def test_refus_rapporte_ou_presente_comme_adopte():
    assert presente_comme_refusee("Le gymnase n'est pas retenu")
    assert presente_comme_refusee("Ouverture du gymnase écartée")
    assert not presente_comme_refusee("Ouverture du gymnase la nuit")


def test_evaluation_d_un_compte_rendu():
    attendu = {
        "decisions": [{"id": "D1", "description": "", "mots_cles": [["accueil"], ["21"]]}],
        "idees_ecartees": [{"id": "N1", "description": "", "mots_cles": [["gymnase"]]}],
        "actions": [
            {"id": "A1", "description": "", "mots_cles": [["chauffage"]], "qui": ["karim"], "echeance": [["10"]]},
            {"id": "A2", "description": "", "mots_cles": [["convention"]], "qui": ["nadia"], "echeance": None},
            {"id": "A3", "description": "", "mots_cles": [["liste"]], "qui": ["sophie"], "echeance": [["vendredi"]]},
        ],
        "points_en_suspens": [{"id": "P1", "description": "Heures sup", "mots_cles": [["heures sup"]]}],
    }
    compte_rendu = CompteRendu(
        decisions=[
            Element("Accueil de jour jusqu'à 21 h", ""),
            Element("Le gymnase n'est pas retenu", ""),
            Element("Ouverture du gymnase la nuit", ""),
        ],
        actions=[
            Action("Vérifier le chauffage", "Karim", "10 décembre", ""),
            Action("Envoyer la convention", "", "", ""),
            Action("Mettre à jour la liste", "Paul", "lundi", ""),
        ],
    )
    rapport = evaluer_compte_rendu("test", compte_rendu, attendu)
    assert rapport.decisions == (1, 1)
    assert len(rapport.refus_rapportes) == 1 and len(rapport.fausses_decisions) == 1
    assert rapport.actions == (3, 3)
    assert rapport.responsables == (1, 1, 1)  # juste, non précisé, faux
    assert rapport.echeances == (1, 0, 1)  # A2 n'a pas d'échéance annotée
    assert rapport.points == (0, 1)
    assert rapport.manques == ["P1 : Heures sup"]


@pytest.mark.parametrize("dossier", sorted(p for p in CORPUS.iterdir() if p.is_dir()))
def test_corpus_bien_forme(dossier):
    scenarios = sorted(dossier.glob("*.scenario.txt"))
    assert scenarios
    for chemin in scenarios:
        scenario = lire_scenario(chemin)
        assert scenario.titre and scenario.repliques
        attendu = json.loads(chemin.with_name(chemin.name.replace(".scenario.txt", ".attendu.json")).read_text("utf-8"))
        assert set(attendu) == {"decisions", "idees_ecartees", "actions", "points_en_suspens"}
        identifiants = [e["id"] for rubrique in attendu.values() for e in rubrique]
        assert len(identifiants) == len(set(identifiants))
        for action in attendu["actions"]:
            assert action["qui"] and all(q == q.lower() for q in action["qui"])


def test_evaluation_du_corpus_sur_le_texte_de_reference(client_factice):
    client = client_factice(reponse(decisions=[
        {"texte": "L'accueil de jour reste ouvert jusqu'à 21 heures",
         "citation": "Donc c'est décidé : pendant toute la durée du plan grand froid, l'accueil de jour reste ouvert jusqu'à 21 heures."},
    ]))
    rapport = evaluer_corpus(CORPUS / "developpement", client, source="reference")
    premiere = rapport.reunions[0]
    assert premiere.nom == "1_ccas_grand_froid"
    assert premiere.decisions == (1, 3)
    assert "Total" in rapport.en_markdown()


def test_ligne_de_commande_rediger(tmp_path, monkeypatch, client_factice):
    client = client_factice(reponse(sujets=["Plan grand froid"]))
    monkeypatch.setattr(cli, "ClientOllama", lambda **_: type("C", (), {
        "disponible": lambda self: True, "proposer": lambda self, t: client.proposer(t)
    })())
    transcription = tmp_path / "reunion.transcription.txt"
    transcription.write_text("[00:00] Bonjour, on commence par le plan grand froid.\n", encoding="utf-8")
    cli.main(["rediger", str(transcription), "--titre", "CCAS"])
    compte_rendu = (tmp_path / "reunion.compte-rendu.md").read_text(encoding="utf-8")
    assert compte_rendu.startswith("# Compte rendu : CCAS")
    assert "- Plan grand froid" in compte_rendu


def test_reunions_bout_a_bout(client_factice):
    client = client_factice(reponse(decisions=[
        {"texte": "L'accueil de jour reste ouvert jusqu'à 21 heures",
         "citation": "Donc c'est décidé : pendant toute la durée du plan grand froid, l'accueil de jour reste ouvert jusqu'à 21 heures."},
    ]))
    rapport = evaluer_corpus(
        [CORPUS / "developpement", CORPUS / "controle"], client, source="reference", bout_a_bout=True,
        taille_bloc=12_000,
    )
    assert [r.nom for r in rapport.reunions] == ["5 réunions bout à bout"]
    longue = rapport.reunions[0]
    assert longue.decisions == (1, 15)
    assert "1_ccas_grand_froid/D2 : Deux maraudes par soir, à 19 heures et à 23 heures" in longue.manques
    assert len(client.blocs) >= 2  # la longue réunion est découpée en plusieurs blocs


def test_meme_tache_dans_deux_reunions():
    """Bout à bout, chaque tâche est comparée à ce que sa propre réunion attendait."""
    tache = {"description": "", "mots_cles": [["planning"]], "echeance": None}
    attendu = {"decisions": [], "points_en_suspens": [], "actions": [
        {**tache, "id": "r1/A1", "qui": ["sabrina"], "periode": [0, 200]},
        {**tache, "id": "r2/A1", "qui": ["nicolas"], "periode": [200, 400]},
    ]}
    compte_rendu = CompteRendu(actions=[
        Action("Envoyer le planning révisé", "Nicolas", "", "", 300.0),
        Action("Envoyer le planning", "Sabrina", "", "", 100.0),
    ])
    assert evaluer_compte_rendu("test", compte_rendu, attendu).responsables == (2, 0, 0)


def test_responsables_a_verifier_comptes():
    attendu = {"decisions": [], "points_en_suspens": [], "actions": [
        {"id": "A1", "description": "", "mots_cles": [["chauffage"]], "qui": ["karim"], "echeance": None},
        {"id": "A2", "description": "", "mots_cles": [["planning"]], "qui": ["paul"], "echeance": None},
    ]}
    compte_rendu = CompteRendu(actions=[
        Action("Vérifier le chauffage", "Karim", "", "", None, True),
        Action("Préparer le planning", "Nadia", "", "", None, True),
    ])
    rapport = evaluer_compte_rendu("test", compte_rendu, attendu)
    assert rapport.a_verifier == (1, 1)
    assert rapport.erreurs_actions == ["A2 : responsable « Nadia » (à vérifier), attendu ['paul']"]
