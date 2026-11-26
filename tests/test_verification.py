from conftest import reponse

from greffier.pipeline import rediger
from greffier.verification import Index, localiser, localiser_citation, normaliser


def test_normaliser():
    assert normaliser("L'Équipe a dit : « Œuvre » !") == ["l", "equipe", "a", "dit", "oeuvre"]


def test_citation_exacte_ou_approchee(transcription):
    index = Index.construire(transcription)
    exacte = localiser("garder l'accueil de jour ouvert jusqu'à 21 heures", index)
    approchee = localiser("garder l'accueil de jour ouvert jusque 21 heures", index)  # un mot changé
    assert exacte is not None and exacte == approchee
    assert index.instants[exacte] == 10.0


def test_citation_inventee_ou_trop_courte(transcription):
    index = Index.construire(transcription)
    assert localiser("on loue un gymnase pour tout l'hiver avec la mairie", index) is None
    assert localiser("c'est décidé", index) is None  # trop court pour prouver quoi que ce soit


def test_citation_assemblant_deux_phrases(transcription):
    index = Index.construire(transcription)
    citation = "Bonjour à tous, on commence par le plan. D'accord, c'est décidé, l'accueil de jour ferme à 21 heures."
    assert localiser(citation, index) is None  # pas d'un seul tenant
    assert localiser_citation(citation, index) is not None  # mais chaque phrase a été dite


def test_proposition_sans_citation_valable_ecartee(transcription, client_factice):
    client = client_factice(reponse(decisions=[
        {"texte": "Accueil de jour jusqu'à 21 heures", "citation": "l'accueil de jour ferme à 21 heures"},
        {"texte": "Location d'un gymnase", "citation": "la mairie loue le gymnase pour tout l'hiver"},
    ]))
    compte_rendu = rediger(transcription, client)
    assert [d.texte for d in compte_rendu.decisions] == ["Accueil de jour jusqu'à 21 heures"]
    assert compte_rendu.decisions[0].instant == 20.0
    assert [(r.texte, r.motif) for r in compte_rendu.rejets] == [
        ("Location d'un gymnase", "citation introuvable dans la transcription")
    ]


def test_responsable_et_echeance_controles(transcription, client_factice):
    citation = "tu peux vérifier le chauffage avant le 10 décembre"
    client = client_factice(reponse(actions=[
        {"quoi": "Vérifier le chauffage", "qui": "Karim", "echeance": "10 décembre", "citation": citation},
        {"quoi": "Vérifier la chaudière", "qui": "Nadia", "echeance": "15 janvier", "citation": citation},
        {"quoi": "Contrôler le chauffage", "qui": "Je", "echeance": "Non spécifié", "citation": citation},
    ]))
    actions = rediger(transcription, client).actions
    assert [(a.qui, a.echeance) for a in actions] == [("Karim", "10 décembre"), ("", ""), ("", "")]
    corrections = rediger(transcription, client).corrections
    assert len(corrections) == 2  # Nadia et le 15 janvier ; le pronom et « Non spécifié » sont vidés sans bruit
    assert "Nadia" in corrections[0] and "15 janvier" in corrections[1]


def test_doublons_entre_blocs_fusionnes(transcription, client_factice):
    client = client_factice(reponse(
        sujets=["Plan grand froid"],
        decisions=[{"texte": "Accueil de jour jusqu'à 21 heures", "citation": "l'accueil de jour ferme à 21 heures"}],
    ))
    compte_rendu = rediger(transcription, client, taille_bloc=120)
    assert len(client.blocs) > 1
    assert compte_rendu.sujets == ["Plan grand froid"]
    assert len(compte_rendu.decisions) == 1


def test_formule_de_celui_qui_parle_n_est_pas_un_responsable(transcription, client_factice):
    citation = "tu peux vérifier le chauffage avant le 10 décembre"
    client = client_factice(reponse(actions=[
        {"quoi": "Vérifier le chauffage", "qui": "de mon côté", "echeance": "", "citation": citation},
        {"quoi": "Vérifier la chaudière", "qui": "Moi-même", "echeance": "", "citation": citation},
    ]))
    assert [a.qui for a in rediger(transcription, client).actions] == ["", ""]
