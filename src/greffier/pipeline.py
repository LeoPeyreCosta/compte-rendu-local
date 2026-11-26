"""Enchaînement : transcription, propositions du modèle, vérification."""

from __future__ import annotations

from .compte_rendu import CompteRendu
from .redaction import ClientLLM, proposer
from .transcription import Transcription
from .verification import verifier


def rediger(
    transcription: Transcription, client: ClientLLM, titre: str = "", taille_bloc: int = 12_000
) -> CompteRendu:
    """Rédige le compte rendu : le modèle propose, la vérification trie."""
    compte_rendu = verifier(proposer(transcription, client, taille_bloc), transcription)
    compte_rendu.titre = titre
    return compte_rendu
