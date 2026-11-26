"""Outils communs aux tests : de faux modèles, sans GPU ni réseau."""

from __future__ import annotations

import pytest

from greffier.transcription import Segment, Transcription

TEXTE = [
    "Bonjour à tous, on commence par le plan grand froid.",
    "Je propose de garder l'accueil de jour ouvert jusqu'à 21 heures.",
    "D'accord, c'est décidé, l'accueil de jour ferme à 21 heures.",
    "Karim, tu peux vérifier le chauffage avant le 10 décembre ?",
    "Oui, je m'en occupe avant le 10 décembre.",
    "On pourrait ouvrir le gymnase la nuit.",
    "Non, le gymnase on oublie, ce n'est pas réaliste.",
    "Qui paie les heures supplémentaires ? Je n'ai pas la réponse.",
]


@pytest.fixture
def transcription() -> Transcription:
    return Transcription([Segment(10.0 * i, 10.0 * i + 9, t) for i, t in enumerate(TEXTE)], duree_audio=80.0)


class ClientFactice:
    """Renvoie toujours la même réponse, comme le ferait le modèle."""

    def __init__(self, reponse: dict):
        self.reponse = reponse
        self.blocs: list[str] = []

    def proposer(self, transcription: str) -> dict:
        self.blocs.append(transcription)
        return {cle: [dict(e) if isinstance(e, dict) else e for e in v] for cle, v in self.reponse.items()}


@pytest.fixture
def client_factice():
    return ClientFactice


def reponse(**rubriques) -> dict:
    base = {"sujets": [], "decisions": [], "actions": [], "points_en_suspens": []}
    base.update(rubriques)
    return base
