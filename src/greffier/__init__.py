"""Compte rendu de réunion 100 % local.

Exemple ::

    from greffier import ClientOllama, TranscripteurWhisper, rediger

    transcription = TranscripteurWhisper().transcrire("reunion.wav")
    compte_rendu = rediger(transcription, ClientOllama(modele="mistral"))
    print(compte_rendu.en_markdown())
"""

from .compte_rendu import Action, CompteRendu, Element
from .pipeline import rediger
from .redaction import ClientOllama
from .transcription import Segment, TranscripteurWhisper, Transcription, lire_transcription

__all__ = [
    "Action",
    "ClientOllama",
    "CompteRendu",
    "Element",
    "Segment",
    "TranscripteurWhisper",
    "Transcription",
    "lire_transcription",
    "rediger",
]
__version__ = "0.1.0"
